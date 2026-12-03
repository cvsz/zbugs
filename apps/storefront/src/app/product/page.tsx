export default function ProductPage() {
  return (
    <main className="shell">
      <a className="back" href="/">← Back</a>
      <section className="product">
        <p className="eyebrow">DEMO CATALOG ENTRY</p>
        <h1>Interactive Floor Projector</h1>
        <p>
          Placeholder listing only. The referenced product identity, specifications,
          commercial authorization, product imagery and safety claims require verification.
        </p>
        <dl>
          <div><dt>Price</dt><dd>Not configured</dd></div>
          <div><dt>Availability</dt><dd>Not configured</dd></div>
          <div><dt>Purchasable</dt><dd>No — demo mode</dd></div>
        </dl>
        <p className="notice"><strong>Checkout is intentionally unavailable.</strong></p>
      </section>
    </main>
  );
}
