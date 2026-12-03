export default function Home() {
  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="zBugs home">zBugs<span>●</span></a>
        <span className="status">DEMO ENVIRONMENT</span>
      </header>
      <section className="hero">
        <p className="eyebrow">PLAYFUL MOVEMENT · INTERACTIVE FUN</p>
        <h1>Make room<br />for play.</h1>
        <p className="intro">
          This is an early storefront foundation for an interactive floor-projector
          product concept. Product claims, rights, price and availability are not verified.
        </p>
        <div className="notice" role="status">
          <strong>Demo only — purchasing is disabled.</strong>
          <span>No checkout, payment capture, customer accounts or personal-data collection.</span>
        </div>
        <a className="link" href="/product">Explore the demo listing <span aria-hidden="true">→</span></a>
      </section>
      <footer>ZEAZDEV · zBugs Commerce Foundation · Not a live store</footer>
    </main>
  );
}
