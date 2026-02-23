import { useEffect, useMemo, useState } from 'react'
import Header from '../components/Header'
import ItemCard from '../components/ItemCard'

const API = import.meta.env.VITE_API_BASE || 'http://localhost:8000/api'
// Demo-mode identity. In production this should come from authenticated session state.
const DEMO_USER_ID = 1

export default function App() {
  const [categories, setCategories] = useState([])
  const [items, setItems] = useState([])
  const [recs, setRecs] = useState([])
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState('')
  const [cart, setCart] = useState([])
  const [order, setOrder] = useState(null)
  const [message, setMessage] = useState('')

  useEffect(() => {
    loadCategories()
    loadItems()
    refreshRecs()
  }, [])

  async function loadCategories() {
    const data = await fetch(`${API}/categories`).then(r => r.json())
    setCategories(data)
  }

  async function loadItems() {
    const data = await fetch(`${API}/items`).then(r => r.json())
    setItems(data)
  }

  async function onSearch() {
    const url = new URL(`${API}/search`)
    url.searchParams.set('query', query || 'dress')
    if (category) url.searchParams.set('category', category)
    const data = await fetch(url).then(r => r.json())
    setItems(data)
  }

  async function track(interaction_type, item_id, duration_seconds = 0, metadata_json = '{}') {
    // Centralized interaction logging keeps behavior signals consistent across UI actions.
    await fetch(`${API}/interactions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        user_id: DEMO_USER_ID,
        item_id,
        interaction_type,
        duration_seconds,
        metadata_json
      })
    })
  }

  async function refreshRecs() {
    const data = await fetch(`${API}/recommendations/${DEMO_USER_ID}/refresh`, { method: 'POST' }).then(r => r.json())
    setRecs(data)
  }

  function addToCart(item) {
    setCart(prev => [...prev, item])
    track('click', item.id, 12, JSON.stringify({ source: 'add_to_cart' }))
  }

  async function likeItem(item) {
    await track('like', item.id, 15)
    await refreshRecs()
    setMessage(`Saved ${item.name}; recommendations updated.`)
  }

  const total = useMemo(() => cart.reduce((a, c) => a + c.price, 0), [cart])

  async function checkout(paymentMethod) {
    if (!cart.length) return
    // Checkout is a two-step flow: create order first, then confirm payment method.
    const created = await fetch(`${API}/orders`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        user_id: DEMO_USER_ID,
        shipping_address: '123 Sunset Blvd, Los Angeles, CA',
        lines: cart.map(c => ({ item_id: c.id, quantity: 1, unit_price: c.price }))
      })
    }).then(r => r.json())

    const paid = await fetch(`${API}/orders/${created.order_id}/pay`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ payment_method: paymentMethod })
    }).then(r => r.json())

    setOrder(paid)
    setCart([])
    setMessage(`Order ${paid.order_id} confirmed using ${paymentMethod.toUpperCase()}.`)
    await fetch(`${API}/notifications/flush`, { method: 'POST' })
  }

  async function shipOrder() {
    if (!order) return
    await fetch(`${API}/orders/${order.order_id}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: 'shipped', note: 'Package handed to carrier' })
    })
    setMessage(`Order ${order.order_id} is now shipped. Customer email queued.`)
    await fetch(`${API}/notifications/flush`, { method: 'POST' })
  }

  return (
    <main>
      <Header
        query={query}
        setQuery={setQuery}
        onSearch={onSearch}
        categories={categories}
        category={category}
        setCategory={setCategory}
      />

      {message && <p className="banner">{message}</p>}

      <section className="split">
        <div>
          <h2>Latest Collection</h2>
          <div className="grid">
            {items.map(item => (
              <ItemCard
                key={item.id}
                item={item}
                onLike={() => likeItem(item)}
                onAdd={() => addToCart(item)}
              />
            ))}
          </div>
        </div>

        <aside className="rail">
          <div className="panel">
            <h3>Personalized Picks</h3>
            <button onClick={refreshRecs}>Refresh AI Recs</button>
            {recs.slice(0, 6).map(rec => (
              <div key={rec.item_id} className="rec-row">
                <img src={`${rec.picture_url}?auto=format&fit=crop&w=240&q=80`} alt={rec.item_name} />
                <div>
                  <p>{rec.item_name}</p>
                  <small>Score {rec.score.toFixed(2)}</small>
                </div>
              </div>
            ))}
          </div>

          <div className="panel">
            <h3>Cart ({cart.length})</h3>
            {cart.map((c, i) => <p key={`${c.id}-${i}`}>{c.name} - ${c.price.toFixed(2)}</p>)}
            <p className="total">Total: ${total.toFixed(2)}</p>
            <div className="pay-buttons">
              <button className="solid" onClick={() => checkout('visa')}>Pay Visa</button>
              <button className="solid" onClick={() => checkout('mastercard')}>Pay Mastercard</button>
              <button className="solid" onClick={() => checkout('qr')}>Pay QR</button>
            </div>
            {order && (
              <>
                <p>Order #{order.order_id}: {order.status}</p>
                <button onClick={shipOrder}>Mark Shipped</button>
              </>
            )}
          </div>
        </aside>
      </section>
    </main>
  )
}
