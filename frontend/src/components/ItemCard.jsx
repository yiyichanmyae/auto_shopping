export default function ItemCard({ item, onLike, onAdd }) {
  return (
    <article className="item-card">
      <img src={`${item.picture_url}?auto=format&fit=crop&w=900&q=80`} alt={item.name} />
      <div className="item-meta">
        <p className="chip">{item.category}</p>
        <h3>{item.name}</h3>
        <p className="desc">{item.description}</p>
        <p className="model">Model {item.model?.name}, {item.model?.height_cm}cm, size {item.model?.size_worn}</p>
        <p className="price">${item.price.toFixed(2)}</p>
        <div className="actions">
          <button onClick={onLike}>Like</button>
          <button className="solid" onClick={onAdd}>Add to Cart</button>
        </div>
      </div>
    </article>
  )
}
