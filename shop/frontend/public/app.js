(() => {
  const state = { language: 'th', items: new Map(), products: [] };
  const $ = (selector) => document.querySelector(selector);
  const backdrop = $('#drawer-backdrop');
  const cartContent = $('#cart-content');
  const checkoutButton = $('.checkout-disabled');

  function tr(th, en) { return state.language === 'th' ? th : en; }

  function translate() {
    document.documentElement.lang = state.language;
    document.querySelectorAll('[data-th][data-en]').forEach((element) => {
      element.textContent = element.dataset[state.language];
    });
    $('#language').textContent = state.language === 'th' ? 'TH / EN' : 'EN / TH';
    renderProducts();
    renderCart();
  }

  function formatPrice(product) {
    if (product.price_minor == null || !product.currency) return tr('สอบถามราคา', 'Price to be confirmed');
    return new Intl.NumberFormat(state.language === 'th' ? 'th-TH' : 'en-US', {
      style: 'currency', currency: product.currency
    }).format(product.price_minor / 100);
  }

  function renderProducts() {
    const root = $('#product-list');
    root.replaceChildren();
    if (!state.products.length) {
      const empty = document.createElement('p');
      empty.className = 'empty-state';
      empty.textContent = tr('ขณะนี้ยังไม่มีสินค้าที่เปิดจำหน่าย กรุณากลับมาตรวจสอบอีกครั้ง', 'No products are currently available. Please check back later.');
      root.append(empty);
      return;
    }
    state.products.forEach((product) => {
      const card = document.createElement('article');
      card.className = 'product-card';
      const art = document.createElement('div');
      art.className = 'product-art';
      const sun = document.createElement('div'); sun.className = 'product-sun';
      const bug = document.createElement('div'); bug.className = 'product-bug'; bug.textContent = '●　●';
      const titleArt = document.createElement('strong'); titleArt.textContent = product.name.toUpperCase();
      art.append(sun, bug, titleArt);
      const info = document.createElement('div'); info.className = 'product-info';
      const sku = document.createElement('p'); sku.className = 'sku'; sku.textContent = product.sku;
      const name = document.createElement('h3'); name.textContent = product.name;
      const description = document.createElement('p'); description.textContent = product.description;
      const price = document.createElement('p'); price.className = 'product-price'; price.textContent = formatPrice(product);
      const stock = document.createElement('p'); stock.className = 'product-stock';
      stock.textContent = tr('สินค้าพร้อมจำหน่าย: ', 'Available stock: ') + Math.max(0, product.stock_on_hand);
      const button = document.createElement('button'); button.className = 'add-button'; button.dataset.productId = product.id;
      button.textContent = tr('＋ เพิ่มลงรายการสนใจ', '＋ ADD TO INTEREST LIST');
      info.append(sku, name, description, price, stock, button);
      card.append(art, info);
      root.append(card);
    });
  }

  function renderCart() {
    $('#cart-count').textContent = String([...state.items.values()].reduce((sum, item) => sum + item.quantity, 0));
    cartContent.replaceChildren();
    checkoutButton.disabled = !state.checkoutEnabled || state.items.size === 0;
    if (state.items.size === 0) {
      const empty = document.createElement('p');
      empty.textContent = tr('ยังไม่มีสินค้าในรายการ', 'Your list is empty.');
      cartContent.append(empty);
      return;
    }
    state.items.forEach((item, productId) => {
      const row = document.createElement('div'); row.className = 'cart-row';
      const info = document.createElement('div');
      const title = document.createElement('strong'); title.textContent = item.product.name;
      const subtitle = document.createElement('small'); subtitle.textContent = tr('รายการสนใจ • ไม่ใช่คำสั่งซื้อ', 'Interest only • Not an order');
      info.append(title, document.createElement('br'), subtitle);
      const controls = document.createElement('div');
      const minus = document.createElement('button'); minus.textContent = '−'; minus.setAttribute('aria-label', 'Decrease quantity');
      minus.addEventListener('click', () => changeQuantity(productId, -1));
      const quantity = document.createElement('b'); quantity.textContent = String(item.quantity);
      const plus = document.createElement('button'); plus.textContent = '＋'; plus.setAttribute('aria-label', 'Increase quantity');
      plus.addEventListener('click', () => changeQuantity(productId, 1));
      controls.append(minus, quantity, plus);
      const remove = document.createElement('button'); remove.textContent = '×'; remove.setAttribute('aria-label', 'Remove item');
      remove.addEventListener('click', () => { state.items.delete(productId); renderCart(); });
      row.append(info, controls, remove); cartContent.append(row);
    });
  }

  function changeQuantity(productId, delta) {
    const item = state.items.get(productId);
    if (!item) return;
    const quantity = item.quantity + delta;
    if (quantity <= 0) state.items.delete(productId);
    else if (quantity <= item.product.stock_on_hand) item.quantity = quantity;
    renderCart();
  }

  $('#year').textContent = String(new Date().getFullYear());
  $('#language').addEventListener('click', () => {
    state.language = state.language === 'th' ? 'en' : 'th';
    translate();
  });
  $('#product-list').addEventListener('click', (event) => {
    const button = event.target.closest('button[data-product-id]');
    if (!button) return;
    const product = state.products.find((item) => item.id === button.dataset.productId);
    if (!product) return;
    const current = state.items.get(product.id)?.quantity || 0;
    if (current < product.stock_on_hand) {
      state.items.set(product.id, { product, quantity: current + 1 });
      renderCart();
      button.textContent = tr('✓ เพิ่มแล้วในรายการสนใจ', '✓ ADDED TO INTEREST LIST');
    }
  });
  checkoutButton.addEventListener('click', async () => {
    if (checkoutButton.disabled || state.items.size === 0) return;
    checkoutButton.disabled = true;
    checkoutButton.textContent = tr('กำลังเชื่อมต่อระบบชำระเงิน…', 'Connecting to secure checkout…');
    try {
      const response = await fetch('/api/checkout/session', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Idempotency-Key': crypto.randomUUID()
        },
        body: JSON.stringify({
          items: [...state.items.entries()].map(([product_id, item]) => ({
            product_id,
            quantity: item.quantity
          }))
        })
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail?.reason || result.detail || 'Checkout is unavailable');
      if (!result.checkout_url || !result.checkout_url.startsWith('https://checkout.stripe.com/')) {
        throw new Error('Invalid secure checkout URL');
      }
      window.location.assign(result.checkout_url);
    } catch (error) {
      $('.drawer-warning').textContent = tr('ไม่สามารถเริ่มชำระเงินได้: ', 'Unable to start checkout: ') + String(error.message || error);
      checkoutButton.disabled = false;
      checkoutButton.textContent = tr('ลองเริ่มชำระเงินอีกครั้ง', 'TRY CHECKOUT AGAIN');
    }
  });

  $('#open-cart').addEventListener('click', () => { backdrop.hidden = false; });
  $('#close-cart').addEventListener('click', () => { backdrop.hidden = true; });
  backdrop.addEventListener('click', (event) => { if (event.target === backdrop) backdrop.hidden = true; });
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') backdrop.hidden = true; });

  fetch('/api/catalog', { headers: { Accept: 'application/json' } })
    .then((response) => { if (!response.ok) throw new Error('Catalog unavailable'); return response.json(); })
    .then((products) => {
      if (!Array.isArray(products)) throw new Error('Invalid catalog response');
      state.products = products;
      renderProducts();
      $('#catalog-status').textContent = tr('ข้อมูลสินค้าอัปเดตจากระบบ Catalog', 'Product information loaded from the live catalog.');
    })
    .catch(() => {
      $('#catalog-status').textContent = tr('ไม่สามารถโหลดแคตตาล็อกได้ กรุณาลองใหม่ภายหลัง', 'Catalog is temporarily unavailable. Please try again later.');
      $('#product-list').textContent = tr('ระบบสินค้าไม่พร้อมใช้งานชั่วคราว', 'Product catalog is temporarily unavailable.');
    });

  fetch('/api/commerce/status')
    .then((response) => response.json())
    .then((status) => {
      state.checkoutEnabled = status.checkout_enabled === true && status.order_creation_enabled === true;
      checkoutButton.disabled = !state.checkoutEnabled || state.items.size === 0;
      checkoutButton.querySelector('span').textContent = checkoutButton.disabled
        ? tr('ยังไม่เปิดรับคำสั่งซื้อ', 'CHECKOUT NOT AVAILABLE')
        : tr('ไปชำระเงินอย่างปลอดภัย', 'PROCEED TO SECURE CHECKOUT');
    })
    .catch(() => {});
})();
