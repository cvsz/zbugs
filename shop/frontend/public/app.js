(() => {
  const state = { language: 'th', quantity: 0 };
  const $ = (selector) => document.querySelector(selector);
  const backdrop = $('#drawer-backdrop');
  const cartContent = $('#cart-content');

  function translate() {
    document.documentElement.lang = state.language;
    document.querySelectorAll('[data-th][data-en]').forEach((element) => {
      element.textContent = element.dataset[state.language];
    });
    $('#language').textContent = state.language === 'th' ? 'TH / EN' : 'EN / TH';
    $('#cart-count').textContent = String(state.quantity);
    renderCart();
  }

  function renderCart() {
    if (state.quantity === 0) {
      cartContent.innerHTML = `<p>${state.language === 'th' ? 'ยังไม่มีสินค้าในรายการ' : 'Your list is empty.'}</p>`;
      return;
    }
    const label = state.language === 'th' ? 'รายการสนใจ • ไม่ใช่คำสั่งซื้อ' : 'Interest only • Not an order';
    cartContent.innerHTML = `<div class="cart-row"><div><strong>Stompy Bugs</strong><br><small>${label}</small></div><div><button type="button" id="decrease" aria-label="Decrease quantity">−</button> <b>${state.quantity}</b> <button type="button" id="increase" aria-label="Increase quantity">＋</button></div><button type="button" id="remove" aria-label="Remove item">×</button></div>`;
    $('#decrease').addEventListener('click', () => { state.quantity = Math.max(0, state.quantity - 1); translate(); });
    $('#increase').addEventListener('click', () => { state.quantity += 1; translate(); });
    $('#remove').addEventListener('click', () => { state.quantity = 0; translate(); });
  }

  $('#year').textContent = String(new Date().getFullYear());
  $('#language').addEventListener('click', () => {
    state.language = state.language === 'th' ? 'en' : 'th';
    translate();
  });
  $('#add-item').addEventListener('click', () => {
    state.quantity += 1;
    translate();
    $('#add-item').textContent = state.language === 'th' ? '✓ เพิ่มแล้วในรายการสนใจ' : '✓ ADDED TO INTEREST LIST';
  });
  $('#open-cart').addEventListener('click', () => { backdrop.hidden = false; });
  $('#close-cart').addEventListener('click', () => { backdrop.hidden = true; });
  backdrop.addEventListener('click', (event) => { if (event.target === backdrop) backdrop.hidden = true; });
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') backdrop.hidden = true; });

  fetch('/api/catalog', { headers: { Accept: 'application/json' } })
    .then((response) => {
      if (!response.ok) throw new Error('Catalog unavailable');
      return response.json();
    })
    .then((catalog) => {
      if (catalog.mode !== 'demo_catalog' || catalog.checkout_enabled !== false) throw new Error('Unexpected catalog mode');
      $('#catalog-status').textContent = state.language === 'th' ? 'แสดงข้อมูลตัวอย่างจาก Catalog API • ยังไม่เปิด Checkout' : 'Showing safe catalog API preview • Checkout disabled';
    })
    .catch(() => {
      $('#catalog-status').textContent = state.language === 'th' ? 'โหมด Preview • แสดงข้อมูลสำรองที่ปลอดภัย' : 'Preview mode • Showing safe fallback information';
    });
})();
