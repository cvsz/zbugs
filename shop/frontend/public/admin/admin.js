(() => {
  let apiKey = '';
  const $ = (id) => document.getElementById(id);
  const status = (id, message) => { $(id).textContent = message; };
  const request = async (path, options = {}) => {
    if (!apiKey) throw new Error('Enter the Admin API key first.');
    const response = await fetch(path, { ...options, headers: { 'Content-Type': 'application/json', 'X-Shop-Admin-Key': apiKey, ...(options.headers || {}) } });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || 'Request failed');
    return data;
  };
  function clearForm() { $('product-form').reset(); $('product-id').value = ''; $('stock').value = '0'; }
  function fillForm(product) {
    $('product-id').value = product.id; $('sku').value = product.sku; $('slug').value = product.slug;
    $('name').value = product.name; $('description').value = product.description;
    $('price').value = product.price_minor ?? ''; $('currency').value = product.currency ?? '';
    $('stock').value = product.stock_on_hand; $('published').value = String(product.published);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }
  async function refresh() {
    try {
      const products = await request('/api/admin/products');
      const root = $('products'); root.replaceChildren();
      if (!products.length) { root.textContent = 'No products yet. Create a draft above.'; return; }
      products.forEach((product) => {
        const row = document.createElement('div'); row.className = 'product';
        const info = document.createElement('div');
        const name = document.createElement('strong'); name.textContent = product.name;
        const meta = document.createElement('small');
        meta.textContent = [product.sku, product.published ? 'Published' : 'Draft', product.currency ? (product.price_minor + ' ' + product.currency + ' minor units') : 'Price unset', 'Stock ' + product.stock_on_hand].join(' • ');
        info.append(name, meta);
        const edit = document.createElement('button'); edit.textContent = 'Edit'; edit.addEventListener('click', () => fillForm(product));
        row.append(info, edit); root.append(row);
      });
      status('connection', 'Connected • ' + products.length + ' product(s)');
    } catch (error) { status('connection', error.message); }
  }

  function renderOrders(orders) {
    const root = $('orders'); root.replaceChildren();
    if (!orders.length) { root.textContent = 'No orders found.'; return; }
    orders.forEach((order) => {
      const card = document.createElement('article'); card.className = 'product';
      const info = document.createElement('div');
      const title = document.createElement('strong'); title.textContent = order.order_number + ' • ' + order.status.toUpperCase();
      const meta = document.createElement('small');
      meta.textContent = [order.customer_email || 'No customer email', (order.total_minor / 100).toFixed(2) + ' ' + order.currency, 'Refunded ' + (order.refunded_minor / 100).toFixed(2), order.manual_review_required ? 'MANUAL REVIEW REQUIRED' : ''].filter(Boolean).join(' • ');
      const items = document.createElement('small');
      items.textContent = order.items.map((item) => item.quantity + ' × ' + item.name + ' [' + item.sku + ']').join(', ');
      info.append(title, meta, items);
      const controls = document.createElement('div'); controls.className = 'order-controls';
      const carrier = document.createElement('input'); carrier.placeholder = 'Carrier'; carrier.maxLength = 80; carrier.value = order.shipping_carrier || '';
      const tracking = document.createElement('input'); tracking.placeholder = 'Tracking number'; tracking.maxLength = 120; tracking.value = order.tracking_number || '';
      const processing = document.createElement('button'); processing.textContent = 'Mark processing'; processing.disabled = order.status !== 'paid' || order.manual_review_required;
      processing.addEventListener('click', () => updateOrder(order.id, { status: 'processing' }));
      const fulfilled = document.createElement('button'); fulfilled.textContent = 'Mark fulfilled'; fulfilled.disabled = !['paid', 'processing'].includes(order.status) || order.manual_review_required;
      fulfilled.addEventListener('click', () => updateOrder(order.id, { status: 'fulfilled', shipping_carrier: carrier.value, tracking_number: tracking.value }));
      const save = document.createElement('button'); save.className = 'secondary'; save.textContent = 'Save shipping details';
      save.addEventListener('click', () => updateOrder(order.id, { shipping_carrier: carrier.value, tracking_number: tracking.value }));
      const refund = document.createElement('button'); refund.className = 'secondary'; refund.textContent = 'Refund remaining balance';
      refund.disabled = !['paid', 'processing', 'fulfilled'].includes(order.status) || order.total_minor <= order.refunded_minor;
      refund.addEventListener('click', async () => {
        if (!window.confirm('Issue a Stripe refund for the remaining refundable balance? This action sends a real request to the configured Stripe environment.')) return;
        try {
          const result = await request('/api/admin/orders/' + encodeURIComponent(order.id) + '/refund', {
            method: 'POST',
            headers: { 'Idempotency-Key': 'admin-refund-' + crypto.randomUUID() },
            body: JSON.stringify({ reason: 'requested_by_customer' })
          });
          status('orders', 'Refund ' + result.status + ' • ' + result.amount_minor + ' minor units');
          await refreshOrders();
        } catch (error) { status('orders', error.message); }
      });
      controls.append(carrier, tracking, processing, fulfilled, save, refund);
      if (order.manual_review_required) {
        const warning = document.createElement('small'); warning.textContent = 'Blocked from fulfillment until payment/inventory reconciliation is completed.'; warning.setAttribute('role', 'alert'); info.append(warning);
      }
      if (order.tracking_number) {
        const shipped = document.createElement('small'); shipped.textContent = 'Tracking: ' + order.shipping_carrier + ' / ' + order.tracking_number; info.append(shipped);
      }
      card.append(info, controls); root.append(card);
    });
  }
  async function refreshOrders() {
    try { renderOrders(await request('/api/admin/orders?limit=100')); }
    catch (error) { $('orders').textContent = error.message; }
  }
  async function updateOrder(id, payload) {
    try {
      await request('/api/admin/orders/' + encodeURIComponent(id), { method: 'PATCH', body: JSON.stringify(payload) });
      await refreshOrders();
    } catch (error) { status('orders', error.message); }
  }

  $('connect').addEventListener('click', async () => {
    apiKey = $('admin-key').value.trim();
    try { await refresh(); await refreshOrders(); $('admin-key').value = ''; status('connection', 'Connected. Key retained in page memory only.'); }
    catch (error) { apiKey = ''; status('connection', error.message); }
  });
  $('refresh').addEventListener('click', refresh);
  $('refresh-orders').addEventListener('click', refreshOrders);
  $('reset').addEventListener('click', clearForm);
  $('product-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const payload = {
      sku: $('sku').value.trim(), slug: $('slug').value.trim(), name: $('name').value.trim(),
      description: $('description').value, price_minor: $('price').value ? Number($('price').value) : null,
      currency: $('currency').value.trim() || null, stock_on_hand: Number($('stock').value),
      published: $('published').value === 'true'
    };
    try {
      const id = $('product-id').value;
      await request(id ? '/api/admin/products/' + encodeURIComponent(id) : '/api/admin/products', { method: id ? 'PUT' : 'POST', body: JSON.stringify(payload) });
      status('form-status', 'Product saved.'); clearForm(); await refresh();
    } catch (error) { status('form-status', error.message); }
  });
})();