export function Home() {
  return (
    <section>
      <h2>Products</h2>
      <div className="card">
        <p>Products, uploads and engine runs arrive in the next slices (docs/PLAN.md P2 and P3).</p>
        <p className="muted">Until then the engine runs from the command line: <code>python -m ladder.run_product products/&lt;name&gt;/product.json</code></p>
      </div>
    </section>
  );
}
