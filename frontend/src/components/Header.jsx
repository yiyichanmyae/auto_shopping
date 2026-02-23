export default function Header({ query, setQuery, onSearch, categories, category, setCategory }) {
  return (
    <header className="hero">
      <div>
        <p className="eyebrow">AI Fashion Concierge</p>
        <h1>Style That Learns You</h1>
        <p className="sub">Search by vibe, fabric, category, fit and more. Recommendations improve from every click.</p>
      </div>
      <div className="search-box">
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Try: ivory silk midi skirt for evening" />
        <select value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {categories.map(c => <option key={c.id} value={c.name}>{c.name}</option>)}
        </select>
        <button className="solid" onClick={onSearch}>AI Search</button>
      </div>
    </header>
  )
}
