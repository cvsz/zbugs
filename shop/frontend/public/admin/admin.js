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
  $('connect').addEventListener('click', async () => {
    apiKey = $('admin-key').value.trim();
    try { await refresh(); $('admin-key').value = ''; status('connection', 'Connected. Key retained in page memory only.'); }
    catch (error) { apiKey = ''; status('connection', error.message); }
  });
  $('refresh').addEventListener('click', refresh);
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