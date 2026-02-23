import os
import random
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import InteractionType, Item, User, UserInteraction

INTERACTION_WEIGHTS = {
    InteractionType.VIEW: 1.0,
    InteractionType.CLICK: 2.0,
    InteractionType.LIKE: 4.0,
    InteractionType.PURCHASE: 7.0,
}


class NCFUnavailableError(RuntimeError):
    pass


class NCFRuntime:
    def __init__(self):
        self.model = None
        self.user_to_idx = {}
        self.item_to_idx = {}
        self.idx_to_item = {}
        self.last_loaded_mtime = 0.0

    def _import_torch(self):
        try:
            import torch
            import torch.nn as nn
        except ImportError as exc:
            raise NCFUnavailableError("PyTorch not installed. Install backend requirements first.") from exc
        return torch, nn

    def load_model_if_needed(self):
        model_path = Path(settings.ncf_model_path)
        if not model_path.exists():
            self.model = None
            return False

        mtime = model_path.stat().st_mtime
        # Avoid reloading unless checkpoint changed on disk.
        if self.model is not None and mtime <= self.last_loaded_mtime:
            return True

        torch, nn = self._import_torch()
        ckpt = torch.load(model_path, map_location="cpu")
        model = NCFNet(
            nn,
            num_users=ckpt["num_users"],
            num_items=ckpt["num_items"],
            embedding_dim=ckpt["embedding_dim"],
            hidden_dims=tuple(ckpt["hidden_dims"]),
        )
        model.load_state_dict(ckpt["state_dict"])
        model.eval()

        self.model = model
        self.user_to_idx = ckpt["user_to_idx"]
        self.item_to_idx = ckpt["item_to_idx"]
        self.idx_to_item = {v: k for k, v in self.item_to_idx.items()}
        self.last_loaded_mtime = mtime
        return True

    def predict_for_user(self, user_id: int, item_ids: list[int]) -> dict[int, float]:
        if not self.load_model_if_needed():
            return {}

        torch, _ = self._import_torch()
        if user_id not in self.user_to_idx:
            return {}

        valid_item_ids = [iid for iid in item_ids if iid in self.item_to_idx]
        if not valid_item_ids:
            return {}

        u_idx = self.user_to_idx[user_id]
        users = torch.tensor([u_idx] * len(valid_item_ids), dtype=torch.long)
        items = torch.tensor([self.item_to_idx[iid] for iid in valid_item_ids], dtype=torch.long)

        with torch.no_grad():
            logits = self.model(users, items)
            probs = torch.sigmoid(logits).tolist()

        return {iid: float(score) for iid, score in zip(valid_item_ids, probs)}


class NCFNet:  # type: ignore[misc]
    def __new__(cls, nn, num_users: int, num_items: int, embedding_dim: int, hidden_dims=(128, 64, 32)):
        class _NCFNet(nn.Module):
            def __init__(self):
                super().__init__()
                self.user_emb = nn.Embedding(num_users, embedding_dim)
                self.item_emb = nn.Embedding(num_items, embedding_dim)

                layers = []
                in_dim = embedding_dim * 2
                for dim in hidden_dims:
                    layers.append(nn.Linear(in_dim, dim))
                    layers.append(nn.ReLU())
                    layers.append(nn.Dropout(0.15))
                    in_dim = dim
                layers.append(nn.Linear(in_dim, 1))
                self.mlp = nn.Sequential(*layers)

            def forward(self, user_idx, item_idx):
                u = self.user_emb(user_idx)
                i = self.item_emb(item_idx)
                x = torch.cat([u, i], dim=1)
                return self.mlp(x).squeeze(-1)

        import torch

        return _NCFNet()


ncf_runtime = NCFRuntime()


def _build_training_samples(db: Session, negative_ratio: int):
    all_users = db.scalars(select(User.id)).all()
    all_items = db.scalars(select(Item.id)).all()
    interactions = db.scalars(select(UserInteraction).where(UserInteraction.item_id.is_not(None))).all()

    if len(all_users) < 1 or len(all_items) < 2 or len(interactions) < 2:
        return None

    user_to_idx = {uid: idx for idx, uid in enumerate(sorted(set(all_users)))}
    item_to_idx = {iid: idx for idx, iid in enumerate(sorted(set(all_items)))}

    positives = []
    user_seen = {uid: set() for uid in user_to_idx.keys()}
    for row in interactions:
        if row.item_id is None:
            continue
        weight = INTERACTION_WEIGHTS.get(row.interaction_type, 1.0)
        weight += min(2.0, row.duration_seconds / 120)
        positives.append((row.user_id, row.item_id, 1.0, weight))
        user_seen[row.user_id].add(row.item_id)

    negatives = []
    for uid, iid, _, weight in positives:
        # Implicit-feedback training needs negatives from items the user has not touched.
        unseen = [x for x in all_items if x not in user_seen.get(uid, set())]
        if not unseen:
            continue
        for _ in range(negative_ratio):
            neg_iid = random.choice(unseen)
            negatives.append((uid, neg_iid, 0.0, max(0.8, weight * 0.25)))

    samples = positives + negatives
    random.shuffle(samples)

    return {
        "samples": samples,
        "user_to_idx": user_to_idx,
        "item_to_idx": item_to_idx,
        "num_users": len(user_to_idx),
        "num_items": len(item_to_idx),
    }


def train_ncf_model(
    db: Session,
    epochs: Optional[int] = None,
    batch_size: Optional[int] = None,
    negative_ratio: Optional[int] = None,
):
    torch, nn = ncf_runtime._import_torch()

    epochs = epochs or settings.ncf_epochs
    batch_size = batch_size or settings.ncf_batch_size
    negative_ratio = negative_ratio or settings.ncf_negative_ratio

    payload = _build_training_samples(db, negative_ratio=negative_ratio)
    if not payload:
        return {"trained": False, "reason": "Not enough interaction data"}

    samples = payload["samples"]
    user_to_idx = payload["user_to_idx"]
    item_to_idx = payload["item_to_idx"]

    model = NCFNet(
        nn,
        num_users=payload["num_users"],
        num_items=payload["num_items"],
        embedding_dim=64,
        hidden_dims=(128, 64, 32),
    )
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    bce = nn.BCEWithLogitsLoss(reduction="none")

    users = torch.tensor([user_to_idx[s[0]] for s in samples], dtype=torch.long)
    items = torch.tensor([item_to_idx[s[1]] for s in samples], dtype=torch.long)
    labels = torch.tensor([s[2] for s in samples], dtype=torch.float32)
    weights = torch.tensor([s[3] for s in samples], dtype=torch.float32)

    model.train()
    sample_count = len(samples)
    for _ in range(epochs):
        order = torch.randperm(sample_count)
        for start in range(0, sample_count, batch_size):
            idx = order[start : start + batch_size]
            batch_u = users[idx]
            batch_i = items[idx]
            batch_y = labels[idx]
            batch_w = weights[idx]

            optimizer.zero_grad()
            logits = model(batch_u, batch_i)
            loss_vec = bce(logits, batch_y)
            # Weight interactions so strong signals (like/purchase/long dwell) matter more.
            loss = (loss_vec * batch_w).mean()
            loss.backward()
            optimizer.step()

    model_dir = Path(settings.ncf_model_path).parent
    os.makedirs(model_dir, exist_ok=True)

    ckpt = {
        "state_dict": model.state_dict(),
        "num_users": payload["num_users"],
        "num_items": payload["num_items"],
        "embedding_dim": 64,
        "hidden_dims": [128, 64, 32],
        "user_to_idx": user_to_idx,
        "item_to_idx": item_to_idx,
        "trained_at": datetime.utcnow().isoformat(),
        "sample_count": sample_count,
    }
    torch.save(ckpt, settings.ncf_model_path)

    # Force runtime to pick up the freshly trained checkpoint immediately.
    ncf_runtime.model = None
    ncf_runtime.load_model_if_needed()

    return {
        "trained": True,
        "samples": sample_count,
        "users": payload["num_users"],
        "items": payload["num_items"],
        "epochs": epochs,
        "saved_to": settings.ncf_model_path,
    }


def ncf_model_info():
    model_path = Path(settings.ncf_model_path)
    if not model_path.exists():
        return {"exists": False, "path": settings.ncf_model_path}

    try:
        torch, _ = ncf_runtime._import_torch()
        ckpt = torch.load(model_path, map_location="cpu")
        return {
            "exists": True,
            "path": settings.ncf_model_path,
            "trained_at": ckpt.get("trained_at"),
            "sample_count": ckpt.get("sample_count"),
            "users": ckpt.get("num_users"),
            "items": ckpt.get("num_items"),
        }
    except Exception as exc:
        return {"exists": True, "path": settings.ncf_model_path, "error": str(exc)}
