'use strict';

// ── Price & Rating Utilities ──────────────────────────────────────────────────
function _hash(s, seed = 31) {
  let h = seed;
  for (let i = 0; i < s.length; i++) h = Math.imul(h, seed) + s.charCodeAt(i) | 0;
  return Math.abs(h);
}

const PRICE_LADDER = [
  0.99, 1.29, 1.49, 1.69, 1.99, 2.29, 2.49, 2.69, 2.99, 3.29,
  3.49, 3.69, 3.99, 4.29, 4.49, 4.69, 4.99, 5.29, 5.49, 5.99,
  6.29, 6.49, 6.99, 7.49, 7.99, 8.49, 8.99, 9.49, 9.99, 10.49,
  10.99, 11.49, 11.99, 12.49, 12.99,
];

function getPrice(name) {
  return PRICE_LADDER[_hash(name, 37) % PRICE_LADDER.length];
}

function getRating(name) {
  const ratings = [3.8, 4.0, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 4.8, 4.9, 5.0];
  return ratings[_hash(name, 53) % ratings.length];
}

function isBestSeller(name) {
  return _hash(name, 97) % 4 === 0;   // ~25% of products
}

function starsHTML(name) {
  const r    = getRating(name);
  const full = Math.floor(r);
  const half = r - full >= 0.3 ? 1 : 0;
  const empty = 5 - full - half;
  return `<span class="stars">${'★'.repeat(full)}${'½'.repeat(half)}${'☆'.repeat(empty)}</span>`
       + `<span class="rating-num">${r.toFixed(1)}</span>`;
}

function fmt(n) { return `$${n.toFixed(2)}`; }

function bundleSavings(items) {
  const original  = items.reduce((s, i) => s + getPrice(i.name), 0);
  const discounted = original * 0.85;
  const savings    = original - discounted;
  return { original, discounted, savings, pct: 15 };
}

function cartSubtotal() {
  return Object.entries(State.cart).reduce((s, [n, q]) => s + getPrice(n) * q, 0);
}

// ── State ─────────────────────────────────────────────────────────────────────
const State = {
  cart: JSON.parse(localStorage.getItem('shopsmart_cart') || '{}'),
  page: 'home',
  product: null,
  departments: [],
  deptFilter: 'All',
  search: '',
  offset: 0,
  LIMIT: 100,
  totalProducts: 0,
  productCache: {},
  recCache: {},        // name → { fbt, bundles, alsoBuy }
  specificBundles: [], // populated after home page loads

  saveCart()            { localStorage.setItem('shopsmart_cart', JSON.stringify(this.cart)); },
  addToCart(n, qty = 1) { this.cart[n] = (this.cart[n] || 0) + qty; this.saveCart(); updateBadge(); toast(`✓ ${n.split(' ').slice(0,3).join(' ')} added!`); },
  removeFromCart(n)     { delete this.cart[n]; this.saveCart(); updateBadge(); },
  setQty(n, q)          { if (q < 1) this.removeFromCart(n); else { this.cart[n] = q; this.saveCart(); } updateBadge(); },
  cartItems()           { return Object.keys(this.cart); },
  cartCount()           { return Object.values(this.cart).reduce((a, b) => a + b, 0); },
  clearCart()           { this.cart = {}; this.saveCart(); updateBadge(); },
};

// ── API ───────────────────────────────────────────────────────────────────────
const API = {
  async json(url, opts) { const r = await fetch(url, opts); if (!r.ok) throw new Error(r.status); return r.json(); },
  products(search='', dept='', limit=State.LIMIT, offset=0) {
    return this.json(`/api/products?${new URLSearchParams({search, department: dept==='All'?'':dept, limit, offset})}`);
  },
  departments() { return this.json('/api/departments'); },
  status()      { return this.json('/api/status'); },
  fbt(p)        { return this.json(`/api/recommendations/frequently-bought-together?product=${encodeURIComponent(p)}&top_n=5`); },
  bundles(p)    { return this.json(`/api/recommendations/bundle-deals?product=${encodeURIComponent(p)}&top_n=3`); },
  alsoBuy(p)    { return this.json(`/api/recommendations/customers-also-buy?product=${encodeURIComponent(p)}&top_n=5`); },
  cartRecs(items)     { return this.json('/api/recommendations/cart',     {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({items})}); },
  checkoutRecs(items) { return this.json('/api/recommendations/checkout', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({items,top_n:4})}); },
  smartBundles()      { return this.json('/api/smart-bundles'); },
  specificBundles()   { return this.json('/api/specific-bundles'); },
  popupRecs()         { return this.json('/api/popup-recommendations'); },
  quickRecs(p, n=4)   { return this.json(`/api/quick-recommendations?product=${encodeURIComponent(p)}&top_n=${n}`); },
  analytics()         { return this.json('/api/analytics'); },
  chat(msg)           { return this.json('/api/chat', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:msg})}); },
};

// ── Escaping ──────────────────────────────────────────────────────────────────
function esc(s) {
  return String(s).replace(/&/g,'&amp;').replace(/"/g,'&quot;')
                  .replace(/'/g,'&#39;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

// ── Components ────────────────────────────────────────────────────────────────
function productCardHTML(p) {
  const bg    = p.color + '18';
  const price = getPrice(p.name);
  const short = p.name.length > 36 ? p.name.slice(0, 34) + '…' : p.name;
  const bs    = isBestSeller(p.name);
  return `
  <div class="product-card">
    ${bs ? '<div class="best-seller-tag">🏆 Best Seller</div>' : ''}
    <div class="prod-img" style="background:${bg};">${p.emoji}</div>
    <span class="dept-badge" style="background:${p.color};">${p.department}</span>
    <div class="prod-name">${esc(short)}</div>
    <div class="rating-row">${starsHTML(p.name)}</div>
    <div class="price-tag">${fmt(price)}</div>
    <div class="card-actions">
      <button class="btn btn-outline btn-sm" data-action="view-product" data-name="${esc(p.name)}">Details</button>
      <button class="btn btn-primary btn-sm" data-action="add-to-cart"  data-name="${esc(p.name)}">🛒 Add</button>
    </div>
  </div>`;
}

function recCardHTML(r) {
  const bg    = r.color + '18';
  const price = getPrice(r.name);
  const short = r.name.length > 24 ? r.name.slice(0, 22) + '…' : r.name;
  return `
  <div class="rec-card">
    <div class="rec-img" style="background:${bg};">${r.emoji}</div>
    <div class="rec-name">${esc(short)}</div>
    <div class="rating-row small">${starsHTML(r.name)}</div>
    <div class="rec-price">${fmt(price)}</div>
    <div class="rec-actions">
      <button class="btn btn-outline btn-sm" data-action="view-product" data-name="${esc(r.name)}">View</button>
      <button class="btn btn-primary  btn-sm" data-action="add-to-cart"  data-name="${esc(r.name)}">+ Add</button>
    </div>
  </div>`;
}

function bundleCardHTML(b, idx) {
  const sv     = bundleSavings(b.items);
  const chips  = b.items.map(i =>
    `<span class="chip">${i.emoji} ${esc(i.name.length>22 ? i.name.slice(0,20)+'…' : i.name)}</span>`
  ).join('');
  const names = JSON.stringify(b.items.map(i => i.name));
  return `
  <div class="bundle-card">
    <div class="bundle-header">
      <span class="bundle-badge">💰 Bundle & Save</span>
      <span class="save-badge">SAVE ${sv.pct}%</span>
    </div>
    <div class="bundle-chips">${chips}</div>
    <div class="bundle-pricing">
      <span class="price-original">${fmt(sv.original)}</span>
      <span class="price-sale">${fmt(sv.discounted)}</span>
      <span class="you-save">You save ${fmt(sv.savings)}!</span>
    </div>
    <button class="btn btn-success btn-block" data-action="add-bundle" data-items="${esc(names)}">
      🛒 Buy Bundle — ${fmt(sv.discounted)}
    </button>
  </div>`;
}

function cartBundleCardHTML(b, idx) {
  const missing = b.missing || [];
  if (!missing.length) return '';
  const sv     = bundleSavings(b.items);
  const chips  = missing.map(i =>
    `<span class="chip chip-miss">${i.emoji} ${esc(i.name.length>22 ? i.name.slice(0,20)+'…' : i.name)}</span>`
  ).join('');
  const names = JSON.stringify(missing.map(i => i.name));
  return `
  <div class="bundle-card">
    <div class="bundle-header">
      <span class="bundle-badge">💰 Bundle & Save</span>
      <span class="save-badge">SAVE ${sv.pct}%</span>
    </div>
    <div style="font-size:12px;color:#6b7280;margin-bottom:8px;">Add these to unlock the deal:</div>
    <div class="bundle-chips">${chips}</div>
    <div class="bundle-pricing">
      <span class="price-original">${fmt(sv.original)}</span>
      <span class="price-sale">${fmt(sv.discounted)}</span>
      <span class="you-save">Save ${fmt(sv.savings)}!</span>
    </div>
    <button class="btn btn-success btn-block" data-action="add-bundle" data-items="${esc(names)}">
      + Add Missing Items — Save ${sv.pct}%
    </button>
  </div>`;
}

function emptyState(icon, title, sub, btn='') {
  return `<div class="empty-state"><div class="empty-icon">${icon}</div>
    <div class="empty-title">${title}</div><div class="empty-sub">${sub}</div>${btn}</div>`;
}

function secHTML(icon, title, sub, body) {
  return `<div class="sec-header">${icon} ${esc(title)}</div>
          <div class="sec-sub">${sub}</div>${body}`;
}

// ── Toast ─────────────────────────────────────────────────────────────────────
let _tt;
function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg; el.classList.add('show');
  clearTimeout(_tt); _tt = setTimeout(() => el.classList.remove('show'), 2600);
}

// ── Cart badge ────────────────────────────────────────────────────────────────
function updateBadge() {
  const c = State.cartCount();
  const el = document.getElementById('cart-badge');
  el.textContent = c;
  // Also update header total
  const ht = document.getElementById('header-total');
  if (ht) ht.textContent = c ? fmt(cartSubtotal()) : '';
}

// ── Router ────────────────────────────────────────────────────────────────────
const Router = {
  async go(page, data = null) {
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
    State.page = page;
    const sidebar    = document.getElementById('sidebar');
    const searchWrap = document.getElementById('search-wrap');
    const recSidebar = document.getElementById('rec-sidebar');
    sidebar.classList.toggle('hidden', page !== 'home');
    searchWrap.style.display = page === 'home' ? '' : 'none';
    if (recSidebar) recSidebar.classList.toggle('hidden', page !== 'home' && page !== 'product');
    switch (page) {
      case 'home':      await Pages.home(); break;
      case 'product':   State.product = data; await Pages.product(data); break;
      case 'cart':      await Pages.cart(); break;
      case 'checkout':  await Pages.checkout(); break;
      case 'analytics': await Pages.analytics(); break;
    }
    document.getElementById(`page-${page}`).classList.add('active');
    window.scrollTo({ top: 0, behavior: 'smooth' });
    if (page === 'home' || page === 'product') {
      setTimeout(() => RecSidebar.update(page, page === 'product' ? data : null), 200);
    }
  }
};

// ── Sidebar ───────────────────────────────────────────────────────────────────
function renderDeptList() {
  const list  = document.getElementById('dept-list');
  const depts = ['All', ...State.departments];
  list.innerHTML = depts.map(d =>
    `<button class="dept-item${d === State.deptFilter ? ' active' : ''}"
      data-action="set-dept" data-dept="${esc(d)}">${d}</button>`
  ).join('');
}

// ── Pages ─────────────────────────────────────────────────────────────────────
const Pages = {

  /* ── Home ── */
  async home() {
    const el = document.getElementById('page-home');
    el.innerHTML = '<div class="products-meta">Loading…</div>';
    State.offset = 0;
    try {
      const data = await API.products(State.search, State.deptFilter, State.LIMIT, 0);
      State.totalProducts = data.total;
      State.offset = data.products.length;
      data.products.forEach(p => State.productCache[p.name] = p);

      el.innerHTML = `
        <div class="promo-banner">
          🎉 Free delivery on orders over $25 &nbsp;·&nbsp; 💰 Bundle &amp; Save 15% on selected items
        </div>
        <div class="products-meta">
          Showing <b>${data.products.length}</b> of <b>${data.total.toLocaleString()}</b> products
          ${State.deptFilter !== 'All' ? `in <b>${esc(State.deptFilter)}</b>` : ''}
          ${State.search ? `matching "<b>${esc(State.search)}</b>"` : ''}
        </div>
        <div class="product-grid" id="prod-grid">
          ${data.products.length ? data.products.map(productCardHTML).join('') : '<p style="color:#6b7280">No products found.</p>'}
        </div>
        ${data.products.length < data.total ? `
          <div class="load-more-wrap">
            <button class="btn btn-outline" data-action="load-more">Load More</button>
          </div>` : ''}
        <div id="smart-bundles-section"></div>`;
      this._loadSmartBundles();
    } catch (e) {
      el.innerHTML = '<p style="color:red">Error loading products.</p>';
    }
  },

  async _loadSmartBundles() {
    const sec = document.getElementById('smart-bundles-section');
    if (!sec) return;
    try {
      // Use the specific bundles tied to actual association rules
      const data = await API.specificBundles();
      const bundles = data.bundles || [];
      if (!bundles.length) return;
      // Cache them so cart logic can reference them
      State.specificBundles = bundles;
      sec.innerHTML = `
        <div class="smart-bundles-section">
          <div class="sec-header">📦 Recommended Bundles</div>
          <div class="sec-sub">Combinations discovered from real shopping patterns — save more when you buy together</div>
          <div class="smart-bundles-grid">
            ${bundles.map(smartBundleCardHTML).join('')}
          </div>
        </div>`;
    } catch (e) { /* ignore */ }
  },

  async loadMore() {
    try {
      const data = await API.products(State.search, State.deptFilter, State.LIMIT, State.offset);
      State.offset += data.products.length;
      State.totalProducts = data.total;
      data.products.forEach(p => State.productCache[p.name] = p);
      const grid = document.getElementById('prod-grid');
      if (grid) grid.insertAdjacentHTML('beforeend', data.products.map(productCardHTML).join(''));
      const meta = document.querySelector('.products-meta');
      if (meta) meta.innerHTML = `Showing <b>${State.offset}</b> of <b>${State.totalProducts.toLocaleString()}</b> products`;
      const lm = document.querySelector('.load-more-wrap');
      if (lm && State.offset >= data.total) lm.remove();
    } catch (e) { /* ignore */ }
  },

  /* ── Product Detail ── */
  async product(name) {
    const el = document.getElementById('page-product');

    // Instant render from cache — zero loading delay
    let p = State.productCache[name];
    if (!p) {
      try { p = await API.json(`/api/products/${encodeURIComponent(name)}`); State.productCache[p.name] = p; }
      catch (e) { el.innerHTML = '<p style="color:red;padding:20px;">Product not found.</p>'; return; }
    }

    const bg      = p.color + '18';
    const price   = getPrice(p.name);
    const rating  = getRating(p.name);
    const bs      = isBestSeller(p.name);
    const inCart  = State.cart[p.name] || 0;

    el.innerHTML = `
      <button class="back-btn" data-action="go-home">← Back to Shop</button>
      <div class="detail-wrap">
        <div class="detail-img-card">
          ${bs ? '<div class="best-seller-tag" style="margin-bottom:10px;">🏆 Best Seller</div>' : ''}
          <div class="detail-img-box" style="background:${bg};">${p.emoji}</div>
        </div>
        <div class="detail-info-card">
          <div class="detail-title">${esc(p.name)}</div>
          <span class="dept-tag" style="background:${p.color};">${p.department}</span>
          <div class="rating-row" style="margin:10px 0;">
            ${starsHTML(p.name)}
            <span style="font-size:12px;color:#6b7280;margin-left:6px;">(${Math.floor(getRating(p.name)*100 + _hash(p.name,7)%200)} reviews)</span>
          </div>
          <div class="divider"></div>
          <div class="detail-price">${fmt(price)}</div>
          <p style="font-size:13px;color:#6b7280;margin-bottom:20px;">
            Fresh from the <b>${p.department}</b> section · quality guaranteed
          </p>
          <div class="qty-row">
            <div class="qty-ctrl">
              <button class="qty-step" id="qty-dec">−</button>
              <span class="qty-val" id="qty-display">1</span>
              <button class="qty-step" id="qty-inc">+</button>
            </div>
            <button class="btn btn-primary btn-lg" id="detail-add-btn" data-name="${esc(p.name)}">
              🛒 Add to Cart — <span id="add-price">${fmt(price)}</span>
            </button>
          </div>
          <div class="in-cart-notice${inCart ? ' show' : ''}" id="in-cart-notice">
            ✓ ${inCart} already in your cart — <a href="#" data-action="go-cart" style="color:#15803d;">View Cart</a>
          </div>
        </div>
      </div>

      <div id="rec-fbt"
           style="color:#9ca3af;font-size:13px;padding:20px 0;">
        <div class="skeleton-header"></div>
        <div class="skeleton-grid">${'<div class="skeleton-card"></div>'.repeat(5)}</div>
      </div>
      <div id="rec-bundles"></div>
      <div id="rec-also"></div>
    `;

    let qty = 1;
    document.getElementById('qty-dec').onclick = () => {
      if (qty > 1) { qty--; document.getElementById('qty-display').textContent = qty; document.getElementById('add-price').textContent = fmt(price * qty); }
    };
    document.getElementById('qty-inc').onclick = () => {
      qty++; document.getElementById('qty-display').textContent = qty; document.getElementById('add-price').textContent = fmt(price * qty);
    };
    document.getElementById('detail-add-btn').onclick = () => {
      State.addToCart(p.name, qty);
      const n = document.getElementById('in-cart-notice');
      if (n) { n.innerHTML = `✓ ${State.cart[p.name]} in your cart — <a href="#" data-action="go-cart" style="color:#15803d;">View Cart</a>`; n.classList.add('show'); }
    };

    this._loadProductRecs(p.name);
  },

  async _loadProductRecs(name) {
    let cached = State.recCache[name];
    if (!cached) {
      // quickRecs uses Apriori first, falls back to rule map for specific products
      const [quickR, bR, alsoR] = await Promise.allSettled([
        API.quickRecs(name, 5), API.bundles(name), API.alsoBuy(name)
      ]);
      cached = {
        fbt:     quickR.status === 'fulfilled' ? quickR.value.recommendations : [],
        bundles: bR.status     === 'fulfilled' ? bR.value.bundles              : [],
        alsoBuy: alsoR.status  === 'fulfilled' ? alsoR.value.recommendations   : [],
      };
      State.recCache[name] = cached;
    }

    const currentProd = State.productCache[name] || { name, emoji: '🛍️', color: '#6b7280', department: 'other' };

    const fbtEl = document.getElementById('rec-fbt');
    if (fbtEl) {
      fbtEl.innerHTML = cached.fbt.length
        ? fbtSectionHTML(currentProd, cached.fbt)
        : `<div class="sec-header">🛒 Frequently Bought Together</div>
           <p style="color:#9ca3af;font-size:13px;margin-top:8px;">No data yet for this item.</p>`;
    }

    const bEl = document.getElementById('rec-bundles');
    if (bEl && cached.bundles.length) {
      bEl.innerHTML = secHTML('💰', 'Bundle & Save',
        'Buy these together and save — limited time offer:',
        cached.bundles.map(bundleCardHTML).join(''));
    } else if (bEl) {
      bEl.innerHTML = '';
    }

    const aEl = document.getElementById('rec-also');
    if (aEl) {
      const extra = cached.fbt.slice(3);
      const alsoItems = [...extra, ...cached.alsoBuy].filter(
        (r, i, arr) => arr.findIndex(x => x.name === r.name) === i
      ).slice(0, 5);
      aEl.innerHTML = alsoItems.length
        ? secHTML('✨', 'You Might Also Like',
            'Great choices based on similar shopping carts:',
            `<div class="rec-grid">${alsoItems.map(recCardHTML).join('')}</div>`)
        : '';
    }
  },

  /* ── Cart ── */
  async cart() {
    const el    = document.getElementById('page-cart');
    const items = State.cartItems();

    if (!items.length) {
      el.innerHTML = `
        <h2 class="page-title">🛒 Your Shopping Cart</h2>
        ${emptyState('🛒', 'Your cart is empty', 'Start shopping to add items!',
          '<button class="btn btn-primary btn-lg" data-action="go-home">Start Shopping</button>')}`;
      return;
    }

    const subtotal = cartSubtotal();

    const cartRowsHTML = items.map(name => {
      const qty   = State.cart[name];
      const price = getPrice(name);
      const line  = price * qty;
      const short = name.length > 40 ? name.slice(0, 38) + '…' : name;
      const key   = esc(name.replace(/\s/g, '_'));
      return `
      <div class="cart-item-row">
        <div class="ci-img" id="ci-img-${key}">🛍️</div>
        <div class="ci-info">
          <div class="ci-name">${esc(short)}</div>
          <div class="ci-dept" id="ci-dept-${key}">—</div>
          <div class="ci-unit-price">${fmt(price)} each</div>
        </div>
        <div class="ci-qty">
          <div class="qty-ctrl sm">
            <button class="qty-step" data-action="decrease-qty" data-name="${esc(name)}">−</button>
            <span class="qty-val" id="cqty-${key}">${qty}</span>
            <button class="qty-step" data-action="increase-qty" data-name="${esc(name)}">+</button>
          </div>
        </div>
        <div class="ci-line-total">${fmt(line)}</div>
        <button class="btn btn-danger btn-sm" data-action="remove-from-cart" data-name="${esc(name)}">✕</button>
      </div>`;
    }).join('');

    el.innerHTML = `
      <h2 class="page-title">🛒 Your Shopping Cart <span style="font-size:16px;font-weight:500;color:#6b7280;">(${items.length} item${items.length>1?'s':''})</span></h2>
      <div class="cart-layout">
        <div id="cart-items-col">
          ${cartRowsHTML}
          <div class="divider"></div>
          <div id="cart-recs-section" style="color:#9ca3af;font-size:13px;">Loading personalised suggestions…</div>
        </div>
        <div>
          <div class="order-box" id="order-box">
            <div class="ob-title">📋 Order Summary</div>
            ${items.map(n => {
              const p = getPrice(n); const q = State.cart[n];
              const short = n.length>28 ? n.slice(0,26)+'…' : n;
              return `<div class="ob-item"><span>${esc(short)} ×${q}</span><span>${fmt(p*q)}</span></div>`;
            }).join('')}
            <hr class="divider">
            <div class="ob-row"><span>Subtotal</span><b>${fmt(subtotal)}</b></div>
            <div class="ob-row" style="color:#22c55e;font-size:12px;"><span>🚚 Free delivery over $25</span><span>${subtotal >= 25 ? '✓ Qualifies' : `$${(25-subtotal).toFixed(2)} away`}</span></div>
            <hr class="divider">
            <div class="ob-row total-row"><span>Total</span><b style="font-size:18px;color:#1e3a5f;">${fmt(subtotal)}</b></div>
            <button class="btn btn-success btn-lg btn-block" style="margin-top:16px;" data-action="go-checkout">
              Checkout — ${fmt(subtotal)} →
            </button>
          </div>
        </div>
      </div>`;

    this._enrichCartItems(items);
    this._loadCartRecs(items);
  },

  _enrichCartItems(items) {
    items.forEach(name => {
      const p   = State.productCache[name]; if (!p) return;
      const key = esc(name.replace(/\s/g,'_'));
      const img = document.getElementById(`ci-img-${key}`);
      const dep = document.getElementById(`ci-dept-${key}`);
      if (img) { img.textContent = p.emoji; img.style.background = p.color+'18'; img.style.borderRadius='10px'; }
      if (dep) dep.textContent = p.department;
    });
  },

  async _loadCartRecs(items) {
    const sec = document.getElementById('cart-recs-section');
    if (!sec) return;
    try {
      const data = await API.cartRecs(items);
      const { might_need=[], bundles=[], complete_order=[] } = data;

      sec.innerHTML = `
        ${secHTML('💡', "Don't Forget These",
          'Shoppers with similar carts also grabbed these:',
          might_need.length
            ? `<div class="rec-grid">${might_need.map(recCardHTML).join('')}</div>`
            : '<p style="color:#9ca3af;font-size:13px;">Add more items for personalised suggestions.</p>')}

        ${secHTML('💰', 'Bundle & Save More',
          'Unlock savings by adding a few more items:',
          bundles.length
            ? bundles.map(cartBundleCardHTML).join('')
            : '<p style="color:#9ca3af;font-size:13px;">No bundle deals for your current cart.</p>')}

        ${secHTML('⭐', 'Complete Your Shop',
          'Top picks to round out your order:',
          complete_order.length
            ? `<div class="rec-grid">${complete_order.map(recCardHTML).join('')}</div>`
            : '<p style="color:#9ca3af;font-size:13px;">Keep shopping to unlock more ideas.</p>')}`;
    } catch (e) {
      if (sec) sec.innerHTML = '';
    }
  },

  /* ── Checkout ── */
  async checkout() {
    const el    = document.getElementById('page-checkout');
    const items = State.cartItems();
    if (!items.length) { Router.go('home'); return; }

    const subtotal  = cartSubtotal();
    const savedCart = { ...State.cart };

    const itemListHTML = items.map(name => {
      const qty   = savedCart[name];
      const price = getPrice(name);
      const short = name.length > 34 ? name.slice(0, 32) + '…' : name;
      const key   = esc(name.replace(/\s/g,'_'));
      return `
      <div class="ck-item">
        <div class="ck-img" id="ck-img-${key}">🛍️</div>
        <div style="flex:1;">
          <div class="ck-name">${esc(short)}</div>
          <div class="ck-dept" id="ck-dept-${key}">— · qty ${qty}</div>
        </div>
        <div style="font-weight:700;color:#1e3a5f;">${fmt(price*qty)}</div>
      </div>`;
    }).join('');

    el.innerHTML = `
      <h2 class="page-title">✅ Order Confirmed!</h2>
      <div class="checkout-layout">
        <div class="checkout-card">
          <div class="checkout-card-title">🧾 Your Order</div>
          ${itemListHTML}
          <hr class="divider">
          <div class="ob-row"><span style="color:#6b7280;">Subtotal</span><b>${fmt(subtotal)}</b></div>
          <div class="ob-row" style="color:#22c55e;font-size:13px;"><span>🚚 Delivery</span><span>${subtotal>=25?'Free!':'$4.99'}</span></div>
          <hr class="divider">
          <div class="ob-row total-row">
            <span style="font-size:16px;">Total</span>
            <b style="font-size:20px;color:#1e3a5f;">${fmt(subtotal >= 25 ? subtotal : subtotal + 4.99)}</b>
          </div>
        </div>
        <div class="confirm-box">
          <div class="confirm-icon">🎉</div>
          <div class="confirm-title">Thank You!</div>
          <div class="confirm-sub">
            Your order of <b>${fmt(subtotal >= 25 ? subtotal : subtotal + 4.99)}</b> is confirmed.<br>
            Estimated delivery: <b>Tomorrow, 8am–12pm</b>
          </div>
          <button class="btn btn-success btn-lg" style="margin-top:22px;" data-action="continue-shopping">
            🏠 Continue Shopping
          </button>
        </div>
      </div>

      <div id="final-recs">
        <div class="skeleton-header"></div>
        <div class="skeleton-grid">${'<div class="skeleton-card"></div>'.repeat(4)}</div>
      </div>`;

    this._enrichCheckoutItems(items);
    this._loadCheckoutRecs(items);
  },

  _enrichCheckoutItems(items) {
    items.forEach(name => {
      const p   = State.productCache[name]; if (!p) return;
      const key = esc(name.replace(/\s/g,'_'));
      const img = document.getElementById(`ck-img-${key}`);
      const dep = document.getElementById(`ck-dept-${key}`);
      if (img) { img.textContent = p.emoji; img.style.background = p.color+'18'; img.style.borderRadius='8px'; }
      if (dep) dep.textContent = `${p.department} · qty ${State.cart[name]||'—'}`;
    });
  },

  async _loadCheckoutRecs(items) {
    const el = document.getElementById('final-recs');
    if (!el) return;
    try {
      const data = await API.checkoutRecs(items);
      const recs  = data.final || [];
      el.innerHTML = secHTML('💝', 'Shoppers Also Loved',
        'Customers who ordered the same things also bought these:',
        recs.length
          ? `<div class="rec-grid">${recs.map(recCardHTML).join('')}</div>`
          : '<p style="color:#9ca3af;font-size:13px;">Thanks for your order!</p>');
    } catch (e) {
      if (el) el.innerHTML = '';
    }
  },
};

// ── Event Delegation ──────────────────────────────────────────────────────────
let _searchTimer;
document.getElementById('global-search').addEventListener('input', e => {
  State.search = e.target.value;
  clearTimeout(_searchTimer);
  _searchTimer = setTimeout(() => { State.offset = 0; Pages.home(); }, 320);
});

document.addEventListener('click', async e => {
  const btn = e.target.closest('[data-action]');
  if (!btn) return;
  const action = btn.dataset.action;
  const name   = btn.dataset.name  || null;
  const dept   = btn.dataset.dept  || null;
  const items  = btn.dataset.items ? JSON.parse(btn.dataset.items) : null;

  switch (action) {
    case 'go-home':           await Router.go('home');     break;
    case 'go-cart':           await Router.go('cart');     break;
    case 'go-checkout':       await Router.go('checkout'); break;
    case 'continue-shopping': State.clearCart(); await Router.go('home'); break;
    case 'view-product':      if (name) await Router.go('product', name); break;

    case 'add-to-cart':
      if (name) State.addToCart(name);
      break;

    case 'remove-from-cart':
      if (name) { State.removeFromCart(name); await Pages.cart(); }
      break;

    case 'increase-qty': {
      if (!name) break;
      const cur = State.cart[name] || 0;
      State.setQty(name, cur + 1);
      const qEl = document.getElementById(`cqty-${name.replace(/\s/g,'_')}`);
      if (qEl) qEl.textContent = State.cart[name];
      // update line total
      const row = btn.closest('.cart-item-row');
      if (row) {
        const lt = row.querySelector('.ci-line-total');
        if (lt) lt.textContent = fmt(getPrice(name) * State.cart[name]);
      }
      // refresh summary
      const ob = document.getElementById('order-box');
      if (ob) await Pages.cart();
      break;
    }
    case 'decrease-qty': {
      if (!name) break;
      const cur = State.cart[name] || 0;
      if (cur <= 1) { State.removeFromCart(name); await Pages.cart(); }
      else {
        State.setQty(name, cur - 1);
        const qEl = document.getElementById(`cqty-${name.replace(/\s/g,'_')}`);
        if (qEl) qEl.textContent = State.cart[name];
        const row = btn.closest('.cart-item-row');
        if (row) {
          const lt = row.querySelector('.ci-line-total');
          if (lt) lt.textContent = fmt(getPrice(name) * State.cart[name]);
        }
        const ob = document.getElementById('order-box');
        if (ob) await Pages.cart();
      }
      break;
    }

    case 'add-bundle':
      if (items) { items.forEach(i => State.addToCart(i)); toast(`✓ Bundle added — great deal!`); }
      break;

    case 'set-dept':
      if (dept) { State.deptFilter = dept; State.offset = 0; renderDeptList(); await Pages.home(); }
      break;

    case 'load-more':
      await Pages.loadMore();
      break;

    case 'go-analytics':
      await Router.go('analytics');
      break;

    case 'popup-add-bundle':
      if (items) { items.forEach(i => State.addToCart(i)); toast('✓ Bundle added to cart!'); }
      SmartPopup.dismiss();
      break;

    case 'popup-dismiss':
      SmartPopup.dismiss();
      break;

    case 'view-offers': {
      SmartPopup.dismiss();
      if (State.page !== 'home') await Router.go('home');
      setTimeout(() => {
        const sec = document.getElementById('smart-bundles-section');
        if (sec) sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 400);
      break;
    }

    case 'chat-suggest': {
      const msg = btn.dataset.msg || '';
      const input = document.getElementById('chat-input');
      if (input) { input.value = msg; }
      Chatbot.send();
      break;
    }
  }
});

// ── Init ──────────────────────────────────────────────────────────────────────
async function init() {
  updateBadge();
  const loadEl = document.getElementById('loading-screen');
  const appEl  = document.getElementById('app');

  const poll = setInterval(async () => {
    try {
      const s = await API.status();
      if (s.ready) {
        clearInterval(poll);
        const [deptData, prodData] = await Promise.all([
          API.departments(),
          API.products('', '', 100, 0),
        ]);
        State.departments = deptData.departments;
        prodData.products.forEach(p => State.productCache[p.name] = p);
        renderDeptList();
        loadEl.classList.add('fade-out');
        setTimeout(() => { loadEl.style.display = 'none'; appEl.classList.remove('hidden'); }, 500);
        await Router.go('home');
        initBanners();
        setTimeout(() => SmartPopup.show(), 1200);
        initChatbot();
      }
    } catch (e) { /* still starting up */ }
  }, 1500);
}

// ── Frequently Bought Together section (product page) ─────────────────────────
function fbtSectionHTML(currentProduct, recs) {
  if (!recs || !recs.length) return '';
  const topRecs  = recs.slice(0, 2);
  const allItems = [currentProduct, ...topRecs];

  const totalOrig = allItems.reduce((s, item) => s + getPrice(item.name), 0);
  const discount   = 15;
  const totalDisc  = totalOrig * (1 - discount / 100);
  const recNames   = JSON.stringify(topRecs.map(r => r.name));

  const itemsHTML = allItems.map((item, i) => {
    const bg = (item.color || '#6b7280') + '18';
    return `
      ${i > 0 ? '<div class="fbt-plus">+</div>' : ''}
      <div class="fbt-item${i === 0 ? ' fbt-item-current' : ''}">
        <div class="fbt-img" style="background:${bg};">${item.emoji || '🛍️'}</div>
        <div class="fbt-name">${esc(item.name.length > 18 ? item.name.slice(0, 16) + '…' : item.name)}</div>
        <div class="fbt-price">${fmt(getPrice(item.name))}</div>
        ${i === 0 ? '<div class="fbt-this-badge">This item</div>' : ''}
      </div>`;
  }).join('');

  return `
  <div class="fbt-section">
    <div class="sec-header">🛒 Frequently Bought Together</div>
    <div class="sec-sub">Customers who bought this item also purchased these together:</div>
    <div class="fbt-products">${itemsHTML}</div>
    <div class="fbt-pricing">
      <span style="font-size:13px;color:#6b7280;margin-right:4px;">Bundle total:</span>
      <span class="price-original">${fmt(totalOrig)}</span>
      <span class="price-sale" style="font-size:20px;">${fmt(totalDisc)}</span>
      <span class="you-save">Save ${discount}%</span>
    </div>
    <div class="fbt-actions">
      <button class="btn btn-success" data-action="add-bundle" data-items="${esc(recNames)}">
        🛒 Add ${topRecs.length === 1 ? '1 Recommended Item' : topRecs.length + ' Recommended Items'}
      </button>
      <div class="fbt-why">
        <details>
          <summary>❓ Why am I seeing this?</summary>
          <div class="why-content">
            Based on shopping behavior analysis of real customer orders<br>
            Products frequently purchased together in the same basket<br>
            Powered by Apriori association rule mining
          </div>
        </details>
      </div>
    </div>
  </div>`;
}

// ── Cart bundle-completion helper ─────────────────────────────────────────────
// Returns items from specific bundles that are missing from the cart
function getBundleCompletions(cartItems) {
  const bundles = State.specificBundles;
  if (!bundles.length) return [];
  const cartLower = cartItems.map(n => n.toLowerCase());
  const completions = [];
  const seen = new Set();

  for (const bundle of bundles) {
    const bundleProductNames = (bundle.items || []).map(i => i.name.toLowerCase());
    // Does cart contain at least one item that matches this bundle?
    const cartHitsBundle = bundleProductNames.some(bpName =>
      cartLower.some(cn =>
        cn.split(' ')[0] === bpName.split(' ')[0] ||
        bpName.includes(cn.split(' ')[0]) ||
        cn.includes(bpName.split(' ')[0])
      )
    );
    if (!cartHitsBundle) continue;
    // Suggest missing bundle items
    for (const item of (bundle.items || [])) {
      const inCart = cartLower.some(cn =>
        cn.split(' ')[0] === item.name.toLowerCase().split(' ')[0] ||
        item.name.toLowerCase().includes(cn.split(' ')[0])
      );
      if (!inCart && !seen.has(item.name)) {
        seen.add(item.name);
        completions.push({ ...item, bundleName: bundle.name, discount: bundle.discount });
      }
    }
  }
  return completions.slice(0, 3);
}

// ═══════════════════════════════════════════════════════════════════════════════
// ── Smart Popup ───────────────────────────────────────────────────────────────
const SmartPopup = {
  HISTORY_KEY: 'shopsmart_popup_history',
  getHistory() {
    try { return JSON.parse(sessionStorage.getItem(this.HISTORY_KEY) || '[]'); } catch { return []; }
  },
  addToHistory(id) {
    const h = this.getHistory(); h.push(id);
    sessionStorage.setItem(this.HISTORY_KEY, JSON.stringify(h));
  },
  async show() {
    try {
      // Use specific bundles — each has its own title/message from the rule results
      const data = await API.specificBundles();
      const bundles = data.bundles || [];
      if (!bundles.length) return;
      const history = this.getHistory();
      const unseen = bundles.filter(b => !history.includes(b.id));
      const pool = unseen.length ? unseen : bundles;
      const bundle = pool[Math.floor(Math.random() * pool.length)];
      this._render(bundle);
    } catch (e) { /* ignore */ }
  },
  _render(bundle) {
    const el = document.getElementById('smart-popup');
    if (!el) return;
    const items = (bundle.items || []).slice(0, 3);
    const itemsHTML = items.map(item => {
      const bg = (item.color || '#6b7280') + '18';
      return `
        <div class="popup-item">
          <div class="popup-item-img" style="background:${bg};">${item.emoji || '🛍️'}</div>
          <div class="popup-item-info">
            <div class="popup-item-name">${esc(item.name)}</div>
            <div class="popup-item-price">${fmt(getPrice(item.name))}</div>
          </div>
        </div>`;
    }).join('');
    const itemNames = JSON.stringify(items.map(i => i.name));
    const purchasedToday = Math.floor(Math.random() * 40) + 20;
    const totalOrig = items.reduce((s, i) => s + getPrice(i.name), 0);
    const totalDisc = totalOrig * (1 - (bundle.discount || 15) / 100);
    el.innerHTML = `
      <div class="popup-overlay" id="popup-overlay">
        <div class="popup-card popup-animate-in">
          <button class="popup-close" id="popup-close">✕</button>
          <div class="popup-badge-row">
            <span class="popup-bundle-badge" style="background:${bundle.badge_color || '#ef4444'}22;color:${bundle.badge_color || '#ef4444'};">${bundle.badge || '🔥 Best Seller'}</span>
          </div>
          <div class="popup-title">${bundle.popup_title || bundle.name}</div>
          <div class="popup-msg">${esc(bundle.popup_msg || bundle.description || '')}</div>
          <div class="popup-items">${itemsHTML}</div>
          <div class="popup-price-row">
            <span class="popup-orig-price">${fmt(totalOrig)}</span>
            <span class="popup-sale-price">${fmt(totalDisc)}</span>
            <span class="popup-discount-badge">${bundle.discount}% OFF</span>
          </div>
          <div class="popup-urgency">🔥 ${purchasedToday} customers purchased this bundle today</div>
          <div class="popup-actions">
            <button class="btn btn-success btn-block popup-btn-add"
              data-action="popup-add-bundle" data-items="${esc(itemNames)}">
              🛒 Add Bundle to Cart — ${fmt(totalDisc)}
            </button>
            <button class="btn btn-outline btn-block" data-action="view-offers">
              View Details
            </button>
          </div>
        </div>
      </div>`;
    el.classList.remove('hidden');
    this.addToHistory(bundle.id);
    document.getElementById('popup-close').addEventListener('click', () => this.dismiss());
    document.getElementById('popup-overlay').addEventListener('click', e => {
      if (e.target.id === 'popup-overlay') this.dismiss();
    });
  },
  dismiss() {
    const el = document.getElementById('smart-popup');
    if (!el) return;
    const card = el.querySelector('.popup-card');
    if (card) card.classList.add('popup-animate-out');
    setTimeout(() => el.classList.add('hidden'), 280);
  },
};

// ── Banners ───────────────────────────────────────────────────────────────────
function initBanners() {
  const now  = new Date();
  const day  = now.getDay();   // 0 = Sunday
  const hour = now.getHours();

  const sundayBanner = document.getElementById('sunday-banner');
  if (sundayBanner) {
    if (day === 0) {
      sundayBanner.className = 'sunday-banner sunday-banner-active';
      sundayBanner.innerHTML = `
        <div class="sunday-banner-content">
          <span>🔥 Don't Miss Sunday Special Offers — Best Deals Available Today!</span>
          <span class="sunday-timer" id="sunday-timer"></span>
          <button class="btn btn-sm sunday-banner-btn" data-action="view-offers">View Offers</button>
        </div>`;
      updateSundayTimer();
      setInterval(updateSundayTimer, 1000);
    } else {
      const daysUntil = 7 - day;
      sundayBanner.className = 'sunday-banner';
      sundayBanner.innerHTML = `
        <div class="sunday-banner-content">
          <span>🛒 Sunday Special Deals coming in ${daysUntil} day${daysUntil > 1 ? 's' : ''}! Get ready for the best offers of the week.</span>
          <button class="btn btn-sm sunday-banner-btn" data-action="view-offers">Browse Deals</button>
        </div>`;
    }
    sundayBanner.classList.remove('hidden');
  }

  const peakBar = document.getElementById('peak-hour-bar');
  if (peakBar) {
    const isPeak = hour >= 9 && hour < 11;
    if (isPeak) {
      peakBar.className = 'peak-bar peak-bar-active';
      peakBar.innerHTML = `⚡ <b>Live Peak Hour Deals Active</b> — You're shopping at our busiest time! Exclusive deals unlocked now.`;
    } else {
      const nextPeakMsg = hour < 9 ? 'today at 9 AM' : 'tomorrow at 9 AM';
      peakBar.className = 'peak-bar';
      peakBar.innerHTML = `⏰ <b>Peak Shopping Hours:</b> Shop between 9 AM–11 AM for exclusive deals. Next peak: ${nextPeakMsg}.`;
    }
    peakBar.classList.remove('hidden');
  }
}

function updateSundayTimer() {
  const el = document.getElementById('sunday-timer');
  if (!el) return;
  const now = new Date();
  const end = new Date(now); end.setHours(23, 59, 59, 0);
  const diff = end - now;
  const h = Math.floor(diff / 3600000);
  const m = Math.floor((diff % 3600000) / 60000);
  const s = Math.floor((diff % 60000) / 1000);
  el.textContent = `⏰ Ends in ${String(h).padStart(2,'0')}:${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`;
}

// ── Smart Bundle Card ─────────────────────────────────────────────────────────
function smartBundleCardHTML(bundle) {
  const items = bundle.items || [];
  const chips = items.map(i =>
    `<span class="chip" style="font-size:12px;padding:5px 12px;">
      ${i.emoji} ${esc(i.name.length > 22 ? i.name.slice(0, 20) + '…' : i.name)}
    </span>`).join('');
  const names = JSON.stringify(items.map(i => i.name));
  const purchased = Math.floor(Math.random() * 50) + 15;
  const minutesLeft = Math.floor(Math.random() * 120) + 30;
  const hLeft = Math.floor(minutesLeft / 60);
  const mLeft = minutesLeft % 60;
  return `
  <div class="smart-bundle-card">
    <div class="sb-header">
      <span class="sb-emoji">${bundle.emoji}</span>
      <div class="sb-info">
        <div class="sb-name">${esc(bundle.name)}</div>
        <div class="sb-desc">${esc(bundle.description)}</div>
      </div>
      <span class="sb-badge" style="background:${bundle.badge_color}22;color:${bundle.badge_color};border:1px solid ${bundle.badge_color}44;">
        ${esc(bundle.badge)}
      </span>
    </div>
    <div class="bundle-chips sb-chips">${chips}</div>
    <div class="sb-footer">
      <div class="sb-urgency">🔥 ${purchased} customers purchased today · ⏰ Ends in ${hLeft}h ${mLeft}m</div>
      <div class="sb-actions">
        <span class="sb-discount">${bundle.discount}% OFF</span>
        <button class="btn btn-success btn-sm" data-action="add-bundle" data-items="${esc(names)}">
          Add Bundle
        </button>
      </div>
    </div>
  </div>`;
}

// ── Recommendation Sidebar ────────────────────────────────────────────────────
const RecSidebar = {
  async update(page, productName = null) {
    const sidebar = document.getElementById('rec-sidebar');
    if (!sidebar || sidebar.classList.contains('hidden')) return;
    const items = State.cartItems();
    sidebar.innerHTML = `
      <div class="rec-sidebar-title">✨ Recommended For You</div>
      <div class="rec-sidebar-loading">Loading…</div>`;
    try {
      let recs = [];
      let subLabel = 'Popular picks';

      // Priority 1: bundle completions (specific rules-based)
      if (items.length > 0) {
        const completions = getBundleCompletions(items);
        if (completions.length) {
          recs = completions;
          subLabel = 'Complete your bundle';
        }
      }

      // Priority 2: Apriori cart recs
      if (!recs.length && items.length > 0) {
        const data = await API.cartRecs(items);
        recs = (data.might_need || []).slice(0, 5);
        subLabel = 'Based on your cart';
      }

      // Priority 3: quick recs for current product
      if (!recs.length && productName) {
        const data = await API.quickRecs(productName, 5);
        recs = (data.recommendations || []).slice(0, 5);
        subLabel = 'Goes great with this';
      }

      const cartSet = new Set(State.cartItems());
      const filtered = recs.filter(r => !cartSet.has(r.name)).slice(0, 5);

      // Build bundle completion notice if applicable
      const completions = items.length ? getBundleCompletions(items) : [];
      const completionNotice = completions.length && State.specificBundles.length
        ? `<div class="sidebar-bundle-tip">💡 Add <b>${completions[0].name.split(' ').slice(0,3).join(' ')}</b> to complete a bundle and save ${completions[0].discount}%!</div>`
        : '';

      sidebar.innerHTML = `
        <div class="rec-sidebar-title">✨ Recommended For You</div>
        <div class="rec-sidebar-sub">${subLabel}</div>
        ${completionNotice}
        ${filtered.length
          ? filtered.map(recSidebarItemHTML).join('')
          : '<div class="rec-sidebar-empty">Add items to your cart for personalized recommendations.</div>'}
        ${items.length > 0 ? `
        <div class="rec-sidebar-why">
          <details>
            <summary>❓ Why am I seeing this?</summary>
            <div class="why-content">
              Based on real shopping behavior analysis<br>
              Products frequently purchased together<br>
              Powered by Apriori association rules
            </div>
          </details>
        </div>` : ''}`;
    } catch (e) {
      sidebar.innerHTML = `<div class="rec-sidebar-title">✨ Recommended For You</div>
        <div class="rec-sidebar-empty">Unable to load recommendations.</div>`;
    }
  },
};

function recSidebarItemHTML(r) {
  const bg = r.color + '18';
  const price = getPrice(r.name);
  return `
  <div class="rec-sidebar-item">
    <div class="rsi-img" style="background:${bg};">${r.emoji}</div>
    <div class="rsi-info">
      <div class="rsi-name">${esc(r.name.length > 26 ? r.name.slice(0, 24) + '…' : r.name)}</div>
      <div class="rsi-price">${fmt(price)}</div>
    </div>
    <button class="btn btn-primary btn-sm rsi-btn" data-action="add-to-cart" data-name="${esc(r.name)}">+</button>
  </div>`;
}

// Refresh sidebar when items are added
const _origAddToCart = State.addToCart.bind(State);
State.addToCart = function(n, qty = 1) {
  _origAddToCart(n, qty);
  const page = State.page;
  if (page === 'home' || page === 'product') {
    setTimeout(() => RecSidebar.update(page, State.product), 150);
  }
};

// ── Analytics Dashboard ───────────────────────────────────────────────────────
Pages.analytics = async function() {
  const el = document.getElementById('page-analytics');
  if (!el) return;
  el.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:24px;">
      <h2 class="page-title" style="margin:0;">📊 Analytics Dashboard</h2>
      <button class="back-btn" data-action="go-home">← Back to Shop</button>
    </div>
    <div class="analytics-loading">Loading analytics data…</div>`;
  try {
    const data = await API.analytics();
    _renderAnalytics(el, data);
  } catch (e) {
    el.innerHTML = `<button class="back-btn" data-action="go-home">← Back</button>
      <p style="color:red;padding:20px;">Failed to load analytics.</p>`;
  }
};

function _renderAnalytics(el, data) {
  const maxDay  = Math.max(...Object.values(data.orders_by_day));
  const maxHour = Math.max(...Object.values(data.orders_by_hour));

  const dayBarsHTML = Object.entries(data.orders_by_day).map(([day, count]) => {
    const pct = Math.round((count / maxDay) * 100);
    const isPeak = count === maxDay;
    return `
      <div class="chart-bar-row">
        <div class="chart-bar-label">${day.slice(0, 3)}</div>
        <div class="chart-bar-track">
          <div class="chart-bar-fill${isPeak ? ' chart-bar-peak' : ''}" style="width:${pct}%"></div>
        </div>
        <div class="chart-bar-val">${(count / 1000).toFixed(0)}K</div>
      </div>`;
  }).join('');

  const hourBarsHTML = Object.entries(data.orders_by_hour).map(([hour, count]) => {
    const pct = Math.round((count / maxHour) * 100);
    const isPeak = parseInt(hour) === data.peak_hour;
    return `
      <div class="chart-bar-row">
        <div class="chart-bar-label">${hour}h</div>
        <div class="chart-bar-track">
          <div class="chart-bar-fill${isPeak ? ' chart-bar-peak' : ''}" style="width:${pct}%"></div>
        </div>
        <div class="chart-bar-val">${(count / 1000).toFixed(0)}K</div>
      </div>`;
  }).join('');

  const topRulesHTML = (data.top_rules || []).slice(0, 8).map((rule, i) => `
    <tr class="analytics-rule-row">
      <td style="color:#9ca3af;">${i + 1}</td>
      <td><span class="rule-items">${rule.antecedents.join(', ')}</span></td>
      <td style="color:#9ca3af;">→</td>
      <td><span class="rule-items">${rule.consequents.join(', ')}</span></td>
      <td><span class="lift-badge">${rule.lift}×</span></td>
      <td><span class="conf-badge">${Math.round(rule.confidence * 100)}%</span></td>
    </tr>`).join('');

  el.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:24px;">
      <h2 class="page-title" style="margin:0;">📊 Analytics Dashboard</h2>
      <button class="back-btn" data-action="go-home">← Back to Shop</button>
    </div>

    <div class="analytics-kpi-grid">
      <div class="kpi-card">
        <div class="kpi-icon">📋</div>
        <div class="kpi-value">${data.total_rules.toLocaleString()}</div>
        <div class="kpi-label">Total Rules Generated</div>
      </div>
      <div class="kpi-card kpi-highlight">
        <div class="kpi-icon">⚡</div>
        <div class="kpi-value">${data.strongest_lift}×</div>
        <div class="kpi-label">Strongest Lift Score</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-icon">🕙</div>
        <div class="kpi-value">${data.peak_hour}:00 AM</div>
        <div class="kpi-label">Peak Shopping Hour</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-icon">📅</div>
        <div class="kpi-value">${data.peak_day}</div>
        <div class="kpi-label">Highest Order Day</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-icon">🛍️</div>
        <div class="kpi-value">${data.total_products}</div>
        <div class="kpi-label">Products in Catalog</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-icon">🔬</div>
        <div class="kpi-value">${data.computed_rules}</div>
        <div class="kpi-label">Rules (lift &gt; 1)</div>
      </div>
    </div>

    <div class="analytics-charts-grid">
      <div class="analytics-chart-card">
        <div class="chart-title">📅 Orders by Day of Week</div>
        <div class="chart-bars">${dayBarsHTML}</div>
      </div>
      <div class="analytics-chart-card">
        <div class="chart-title">🕐 Orders by Hour of Day</div>
        <div class="chart-bars" style="max-height:280px;overflow-y:auto;">${hourBarsHTML}</div>
      </div>
    </div>

    <div class="analytics-table-card">
      <div class="chart-title">🔗 Top Association Rules</div>
      <div style="font-size:12px;color:#6b7280;margin-bottom:12px;">Top rules by lift score — internal analysis</div>
      <div style="overflow-x:auto;">
        <table class="analytics-table">
          <thead>
            <tr>
              <th>#</th><th>If customer buys</th><th></th>
              <th>They also buy</th><th>Lift</th><th>Confidence</th>
            </tr>
          </thead>
          <tbody>${topRulesHTML || '<tr><td colspan="6" style="color:#9ca3af;padding:16px;">No rules data available.</td></tr>'}</tbody>
        </table>
      </div>
    </div>

    <div class="analytics-chart-card" style="margin-top:22px;">
      <div class="chart-title">📦 Bundle Popularity</div>
      <div class="chart-bars">
        <div class="chart-bar-row">
          <div class="chart-bar-label" style="width:150px;text-align:left;">Italian Dinner Pack</div>
          <div class="chart-bar-track"><div class="chart-bar-fill chart-bar-peak" style="width:87%"></div></div>
          <div class="chart-bar-val">87%</div>
        </div>
        <div class="chart-bar-row">
          <div class="chart-bar-label" style="width:150px;text-align:left;">Breakfast Essentials</div>
          <div class="chart-bar-track"><div class="chart-bar-fill" style="width:71%;background:#f59e0b;"></div></div>
          <div class="chart-bar-val">71%</div>
        </div>
        <div class="chart-bar-row">
          <div class="chart-bar-label" style="width:150px;text-align:left;">Fresh Healthy Pack</div>
          <div class="chart-bar-track"><div class="chart-bar-fill" style="width:64%;background:#22c55e;"></div></div>
          <div class="chart-bar-val">64%</div>
        </div>
      </div>
    </div>`;
}

// ── AI Chatbot ────────────────────────────────────────────────────────────────
const Chatbot = {
  open() {
    const win = document.getElementById('chat-window');
    if (win) win.classList.remove('hidden');
    const input = document.getElementById('chat-input');
    if (input) input.focus();
  },
  close() {
    const win = document.getElementById('chat-window');
    if (win) win.classList.add('hidden');
  },
  async send() {
    const input = document.getElementById('chat-input');
    const msgs  = document.getElementById('chat-messages');
    if (!input || !msgs) return;
    const msg = input.value.trim();
    if (!msg) return;
    input.value = '';

    msgs.insertAdjacentHTML('beforeend',
      `<div class="chat-msg chat-msg-user">${esc(msg)}</div>`);
    msgs.insertAdjacentHTML('beforeend',
      `<div class="chat-msg chat-msg-typing" id="chat-typing">
        <span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span>
      </div>`);
    msgs.scrollTop = msgs.scrollHeight;

    try {
      const data = await API.chat(msg);
      const typing = document.getElementById('chat-typing');
      if (typing) typing.remove();

      let botHTML = `<div class="chat-msg chat-msg-bot"><div class="chat-msg-text">${esc(data.response)}</div>`;

      if (data.products && data.products.length) {
        botHTML += `<div class="chat-products">`;
        data.products.forEach(p => {
          const price = getPrice(p.name);
          botHTML += `
            <div class="chat-product-item">
              <span class="chat-product-emoji">${p.emoji || '🛍️'}</span>
              <div class="chat-product-info">
                <div class="chat-product-name">${esc(p.name)}</div>
                <div class="chat-product-price">${fmt(price)}</div>
              </div>
              <button class="btn btn-primary btn-sm" data-action="add-to-cart" data-name="${esc(p.name)}" style="flex-shrink:0;">+</button>
            </div>`;
        });
        botHTML += `</div>`;
        if (data.note) botHTML += `<div class="chat-note">${esc(data.note)}</div>`;
      }

      if (data.suggestions && data.suggestions.length) {
        botHTML += `<div class="chat-suggestions">`;
        data.suggestions.forEach(s => {
          botHTML += `<button class="chat-suggestion-btn" data-action="chat-suggest" data-msg="${esc(s)}">${esc(s)}</button>`;
        });
        botHTML += `</div>`;
      }

      botHTML += `</div>`;
      msgs.insertAdjacentHTML('beforeend', botHTML);
      msgs.scrollTop = msgs.scrollHeight;
    } catch (e) {
      const typing = document.getElementById('chat-typing');
      if (typing) typing.remove();
      msgs.insertAdjacentHTML('beforeend',
        `<div class="chat-msg chat-msg-bot">Sorry, I couldn't process that. Please try again!</div>`);
      msgs.scrollTop = msgs.scrollHeight;
    }
  },
};

function initChatbot() {
  const fab   = document.getElementById('chat-fab');
  const close = document.getElementById('chat-close');
  const send  = document.getElementById('chat-send');
  const input = document.getElementById('chat-input');
  if (fab)   fab.addEventListener('click',   () => Chatbot.open());
  if (close) close.addEventListener('click', () => Chatbot.close());
  if (send)  send.addEventListener('click',  () => Chatbot.send());
  if (input) input.addEventListener('keydown', e => { if (e.key === 'Enter') Chatbot.send(); });
}

init();
