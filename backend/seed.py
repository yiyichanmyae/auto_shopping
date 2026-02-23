from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.models.entities import Base, Category, Item, User

CATEGORIES = [
    ("Skirts", "Mini, midi, and maxi skirts"),
    ("Blouses", "Elegant tops and blouses"),
    ("Dresses", "Day and evening dresses"),
    ("Lingerie", "Comfortable and stylish lingerie"),
    ("Jackets", "Layering essentials and outerwear"),
]

ITEMS = [
    {
        "name": "Silk Midi Skirt",
        "description": "Flowy silk midi skirt with satin shine.",
        "sizes_csv": "XS,S,M,L",
        "lengths_csv": "midi",
        "price": 89.0,
        "color": "ivory",
        "material": "silk",
        "picture_url": "https://images.unsplash.com/photo-1529139574466-a303027c1d8b",
        "model_name": "Ari",
        "model_height_cm": 173,
        "model_size_worn": "S",
        "category": "Skirts",
    },
    {
        "name": "Lace Trim Blouse",
        "description": "Soft chiffon blouse with lace neckline.",
        "sizes_csv": "S,M,L,XL",
        "lengths_csv": "regular",
        "price": 65.0,
        "color": "blush",
        "material": "chiffon",
        "picture_url": "https://images.unsplash.com/photo-1483985988355-763728e1935b",
        "model_name": "Noa",
        "model_height_cm": 170,
        "model_size_worn": "M",
        "category": "Blouses",
    },
    {
        "name": "Pleated Cocktail Dress",
        "description": "Elegant pleated dress for parties.",
        "sizes_csv": "XS,S,M,L",
        "lengths_csv": "knee",
        "price": 129.0,
        "color": "ruby",
        "material": "poly blend",
        "picture_url": "https://images.unsplash.com/photo-1490481651871-ab68de25d43d",
        "model_name": "Mia",
        "model_height_cm": 176,
        "model_size_worn": "S",
        "category": "Dresses",
    },
    {
        "name": "Comfort Lace Set",
        "description": "Breathable lace lingerie set.",
        "sizes_csv": "S,M,L",
        "lengths_csv": "n/a",
        "price": 49.0,
        "color": "sand",
        "material": "modal",
        "picture_url": "https://images.unsplash.com/photo-1503341455253-b2e723bb3dbb",
        "model_name": "Elle",
        "model_height_cm": 168,
        "model_size_worn": "M",
        "category": "Lingerie",
    },
    {
        "name": "Cropped Denim Jacket",
        "description": "Vintage-wash cropped jacket.",
        "sizes_csv": "XS,S,M,L,XL",
        "lengths_csv": "cropped",
        "price": 99.0,
        "color": "indigo",
        "material": "denim",
        "picture_url": "https://images.unsplash.com/photo-1556905055-8f358a7a47b2",
        "model_name": "Zara",
        "model_height_cm": 175,
        "model_size_worn": "M",
        "category": "Jackets",
    },
]


def run_seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    for name, desc in CATEGORIES:
        if not db.scalar(select(Category).where(Category.name == name)):
            db.add(Category(name=name, description=desc))
    db.commit()

    category_map = {c.name: c.id for c in db.scalars(select(Category)).all()}
    for i in ITEMS:
        exists = db.scalar(select(Item).where(Item.name == i["name"]))
        if exists:
            continue
        db.add(
            Item(
                name=i["name"],
                description=i["description"],
                sizes_csv=i["sizes_csv"],
                lengths_csv=i["lengths_csv"],
                price=i["price"],
                color=i["color"],
                material=i["material"],
                picture_url=i["picture_url"],
                model_name=i["model_name"],
                model_height_cm=i["model_height_cm"],
                model_size_worn=i["model_size_worn"],
                category_id=category_map[i["category"]],
            )
        )

    if not db.scalar(select(User).where(User.email == "demo@auto.shopping")):
        db.add(User(email="demo@auto.shopping", password_hash=hash_password("demo12345"), full_name="Demo Shopper"))

    db.commit()
    db.close()


if __name__ == "__main__":
    run_seed()
