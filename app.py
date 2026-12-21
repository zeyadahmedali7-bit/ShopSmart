import os
"""
ShopSmart — E-Commerce Recommendation Engine
Powered by Market Basket Analysis (Apriori Algorithm)
"""

import warnings
warnings.filterwarnings("ignore")

import streamlit as st
import pandas as pd
import numpy as np

# ── Page Configuration ────────────────────────────────────────────────────────
st.set_page_config(
    page_title="ShopSmart",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Constants ─────────────────────────────────────────────────────────────────
DATA_PATH = os.getenv("DATA_PATH", os.path.expanduser("~/.cache/kagglehub/datasets/yasserh/instacart-online-grocery-basket-analysis-dataset/versions/1"))

DEPT_EMOJI = {
    "produce":         "🥦",
    "dairy eggs":      "🥛",
    "beverages":       "🥤",
    "snacks":          "🍿",
    "frozen":          "❄️",
    "bakery":          "🥖",
    "meat seafood":    "🥩",
    "personal care":   "🧴",
    "household":       "🏠",
    "pantry":          "🫙",
    "dry goods pasta": "🍝",
    "canned goods":    "🥫",
    "breakfast":       "🥣",
    "international":   "🌍",
    "deli":            "🥪",
    "bulk":            "📦",
    "alcohol":         "🍷",
    "babies":          "👶",
    "pets":            "🐾",
    "other":           "🛍️",
    "missing":         "❓",
}

DEPT_COLOR = {
    "produce":         "#22c55e",
    "dairy eggs":      "#3b82f6",
    "beverages":       "#06b6d4",
    "snacks":          "#f97316",
    "frozen":          "#60a5fa",
    "bakery":          "#f59e0b",
    "meat seafood":    "#ef4444",
    "personal care":   "#ec4899",
    "household":       "#6b7280",
    "pantry":          "#92400e",
    "dry goods pasta": "#eab308",
    "canned goods":    "#dc2626",
    "breakfast":       "#d97706",
    "international":   "#7c3aed",
    "deli":            "#84cc16",
    "bulk":            "#b45309",
    "alcohol":         "#9f1239",
    "babies":          "#f472b6",
    "pets":            "#78350f",
    "other":           "#6b7280",
    "missing":         "#9ca3af",
}

# ── Global CSS ────────────────────────────────────────────────────────────────
def inject_css():
    st.markdown("""
    <style>
    /* ── Base ── */
    .stApp { background: #f0f2f6; }
    #MainMenu, footer, .stDeployButton { visibility: hidden; }

    /* ── Header ── */
    .shop-header {
        background: linear-gradient(135deg, #1e3a5f 0%, #2563eb 100%);
        padding: 18px 28px;
        border-radius: 14px;
        margin-bottom: 22px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        box-shadow: 0 4px 16px rgba(37,99,235,0.25);
    }
    .shop-logo {
        color: white;
        font-size: 30px;
        font-weight: 900;
        letter-spacing: -1px;
        margin: 0;
    }
    .shop-tagline { color: #93c5fd; font-size: 12px; margin-top: 2px; }
    .header-right { display: flex; align-items: center; gap: 16px; }
    .cart-info {
        color: white;
        font-size: 14px;
        font-weight: 600;
        background: rgba(255,255,255,0.15);
        padding: 6px 14px;
        border-radius: 20px;
        cursor: pointer;
    }

    /* ── Product Card ── */
    .product-card {
        background: white;
        border-radius: 14px;
        padding: 14px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.07);
        border: 1px solid #e5e7eb;
        margin-bottom: 4px;
        transition: transform 0.15s, box-shadow 0.15s;
    }
    .product-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 18px rgba(0,0,0,0.11);
    }
    .product-img {
        width: 100%;
        height: 108px;
        border-radius: 10px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 44px;
        margin-bottom: 10px;
    }
    .dept-badge {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 20px;
        font-size: 10px;
        font-weight: 700;
        color: white;
        margin-bottom: 6px;
        text-transform: capitalize;
        letter-spacing: 0.3px;
    }
    .product-name-text {
        font-size: 13px;
        font-weight: 600;
        color: #111827;
        line-height: 1.35;
        margin-bottom: 10px;
        min-height: 36px;
    }

    /* ── Recommendation Cards ── */
    .rec-section-header {
        font-size: 19px;
        font-weight: 800;
        color: #1e3a5f;
        margin: 28px 0 6px;
        padding-bottom: 8px;
        border-bottom: 3px solid #2563eb;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .rec-subtitle {
        font-size: 13px;
        color: #6b7280;
        margin-bottom: 16px;
    }
    .rec-card {
        background: white;
        border-radius: 12px;
        padding: 14px 10px;
        box-shadow: 0 1px 5px rgba(0,0,0,0.07);
        border: 1px solid #e5e7eb;
        text-align: center;
    }
    .rec-img {
        width: 72px;
        height: 72px;
        border-radius: 10px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 34px;
        margin: 0 auto 8px;
    }
    .rec-name {
        font-size: 12px;
        font-weight: 600;
        color: #1f2937;
        line-height: 1.3;
        margin-bottom: 4px;
    }
    .lift-pill {
        display: inline-block;
        background: #fef9c3;
        color: #92400e;
        padding: 1px 7px;
        border-radius: 10px;
        font-size: 10px;
        font-weight: 700;
    }

    /* ── Bundle Card ── */
    .bundle-card {
        background: linear-gradient(135deg, #eff6ff 0%, #f0fdf4 100%);
        border: 1.5px solid #bfdbfe;
        border-radius: 14px;
        padding: 18px;
        margin-bottom: 14px;
    }
    .bundle-title {
        font-size: 13px;
        font-weight: 700;
        color: #1e40af;
        margin-bottom: 10px;
    }
    .bundle-items {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        margin-bottom: 12px;
    }
    .bundle-item-chip {
        background: white;
        border: 1px solid #bfdbfe;
        border-radius: 20px;
        padding: 3px 10px;
        font-size: 11px;
        color: #1e40af;
        font-weight: 500;
    }

    /* ── Cart ── */
    .cart-row {
        background: white;
        border-radius: 12px;
        padding: 14px 18px;
        margin-bottom: 10px;
        border: 1px solid #e5e7eb;
        box-shadow: 0 1px 4px rgba(0,0,0,0.05);
    }
    .order-summary-box {
        background: white;
        border-radius: 14px;
        padding: 22px;
        border: 1px solid #e5e7eb;
        box-shadow: 0 2px 8px rgba(0,0,0,0.06);
        position: sticky;
        top: 20px;
    }

    /* ── Product Detail ── */
    .detail-card {
        background: white;
        border-radius: 16px;
        padding: 28px;
        box-shadow: 0 2px 12px rgba(0,0,0,0.08);
        border: 1px solid #e5e7eb;
    }
    .detail-img {
        width: 100%;
        height: 220px;
        border-radius: 14px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 80px;
    }
    .detail-title {
        font-size: 22px;
        font-weight: 800;
        color: #111827;
        margin-bottom: 8px;
    }
    .dept-tag {
        display: inline-block;
        padding: 4px 14px;
        border-radius: 20px;
        font-size: 12px;
        font-weight: 700;
        color: white;
        margin-bottom: 16px;
        text-transform: capitalize;
    }

    /* ── Checkout ── */
    .confirm-box {
        background: linear-gradient(135deg, #f0fdf4 0%, #ecfdf5 100%);
        border: 2.5px solid #22c55e;
        border-radius: 18px;
        padding: 36px 28px;
        text-align: center;
    }

    /* ── Sidebar ── */
    .sidebar-title {
        font-size: 16px;
        font-weight: 700;
        color: #1e3a5f;
        margin-bottom: 12px;
    }

    /* ── Buttons override ── */
    .stButton > button {
        border-radius: 8px;
        font-weight: 600;
        font-size: 13px;
        transition: all 0.15s;
    }

    /* ── Divider ── */
    .custom-divider {
        border: none;
        border-top: 1.5px solid #e5e7eb;
        margin: 20px 0;
    }
    </style>
    """, unsafe_allow_html=True)


# ── Data Loading & Processing ─────────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def load_and_process():
    """Full pipeline: load → merge → clean → sample → Apriori → rules."""
    import os, time
    from mlxtend.preprocessing import TransactionEncoder
    from mlxtend.frequent_patterns import apriori, association_rules

    orders_raw     = pd.read_csv(os.path.join(DATA_PATH, "orders.csv"))
    order_products = pd.read_csv(os.path.join(DATA_PATH, "order_products__prior.csv"))
    products_raw   = pd.read_csv(os.path.join(DATA_PATH, "products.csv"))
    departments_raw= pd.read_csv(os.path.join(DATA_PATH, "departments.csv"))

    df = (
        order_products
        .merge(orders_raw[["order_id","user_id","order_number","order_dow",
                            "order_hour_of_day","days_since_prior_order"]],
               on="order_id", how="left")
        .merge(products_raw[["product_id","product_name","department_id"]],
               on="product_id", how="left")
        .merge(departments_raw, on="department_id", how="left")
    )
    cols = ["order_id","user_id","order_number","order_dow","order_hour_of_day",
            "days_since_prior_order","product_id","add_to_cart_order",
            "reordered","department_id","department","product_name"]
    df = df[cols].copy()

    # clean
    df_clean = df.copy()
    for col in df_clean.select_dtypes(include=["float64","int64"]).columns:
        if df_clean[col].isnull().any():
            df_clean[col].fillna(df_clean[col].median(), inplace=True)
    for col in df_clean.select_dtypes(include=["object"]).columns:
        if df_clean[col].isnull().any():
            df_clean[col].fillna(df_clean[col].mode()[0], inplace=True)

    df_reduced = df_clean[["order_id","product_name"]].copy()
    baskets = (df_reduced.groupby("order_id")["product_name"]
               .apply(list).reset_index())
    baskets.columns = ["order_id","products"]

    sizes = df_reduced.groupby("order_id")["product_name"].count()
    multi_ids = sizes[sizes >= 2].index.tolist()
    last5k = set(sorted(multi_ids)[-5000:])
    baskets_5k = baskets[baskets["order_id"].isin(last5k)].reset_index(drop=True)
    transactions = baskets_5k["products"].tolist()

    te = TransactionEncoder()
    te_arr = te.fit_transform(transactions)
    df_enc = pd.DataFrame(te_arr, columns=te.columns_)

    # adaptive apriori
    fi = None
    for sup in [0.05, 0.03, 0.02, 0.01, 0.005]:
        _fi = apriori(df_enc, min_support=sup, use_colnames=True, verbose=0)
        if (_fi["itemsets"].apply(len) >= 2).sum() >= 5:
            fi = _fi
            break
    if fi is None:
        fi = _fi
    fi["length"] = fi["itemsets"].apply(len)

    # adaptive rules
    rules = None
    for conf in [0.40, 0.30, 0.20, 0.10]:
        try:
            _r = association_rules(fi, metric="confidence",
                                   min_threshold=conf,
                                   num_itemsets=len(df_enc))
        except TypeError:
            _r = association_rules(fi, metric="confidence", min_threshold=conf)
        if len(_r) > 0:
            rules = _r
            break

    if rules is None or len(rules) == 0:
        rules = pd.DataFrame(columns=["antecedents","consequents",
                                       "support","confidence","lift",
                                       "leverage","conviction"])
    else:
        rules = rules.sort_values("lift", ascending=False).reset_index(drop=True)

    rules_lift1 = rules[rules["lift"] > 1].reset_index(drop=True)

    # build catalog
    all_names = list(set(item for t in transactions for item in t))
    prod_dept = df_clean[["product_name","department"]].drop_duplicates("product_name")
    catalog = (pd.DataFrame({"product_name": all_names})
               .merge(prod_dept, on="product_name", how="left"))
    catalog["department"] = catalog["department"].fillna("other")
    catalog = catalog.sort_values("product_name").reset_index(drop=True)

    dept_lookup = dict(zip(catalog["product_name"], catalog["department"]))
    return rules, rules_lift1, catalog, dept_lookup


# ── Helpers ───────────────────────────────────────────────────────────────────
def dept_of(name):
    return st.session_state.dept_lookup.get(name, "other")

def emoji_of(name):
    return DEPT_EMOJI.get(dept_of(name), "🛍️")

def color_of(name):
    return DEPT_COLOR.get(dept_of(name), "#6b7280")

def product_img_html(name, size=108):
    dept  = dept_of(name)
    emoji = DEPT_EMOJI.get(dept, "🛍️")
    color = DEPT_COLOR.get(dept, "#6b7280")
    bg    = color + "18"
    return (f'<div class="product-img" '
            f'style="background:{bg};height:{size}px;font-size:{int(size*0.4)}px;">'
            f'{emoji}</div>')

def dept_badge_html(name, large=False):
    dept  = dept_of(name)
    color = color_of(name)
    size  = "12px" if large else "10px"
    pad   = "4px 14px" if large else "2px 10px"
    return (f'<span class="dept-badge" '
            f'style="background:{color};font-size:{size};padding:{pad};">'
            f'{dept}</span>')

def cart_count():
    return sum(st.session_state.cart.values())


# ── Recommendation Engine ─────────────────────────────────────────────────────
def _rules():
    return st.session_state.rules_lift1

def get_frequently_bought_together(product, top_n=5):
    r = _rules()
    if r.empty:
        return []
    mask = r["antecedents"].apply(lambda s: product in s)
    matched = r[mask].sort_values("lift", ascending=False)
    recs, seen = [], set()
    for _, row in matched.iterrows():
        for item in row["consequents"]:
            if item != product and item not in seen:
                seen.add(item)
                recs.append({"product_name": item,
                             "lift": round(float(row["lift"]), 2),
                             "confidence": round(float(row["confidence"]), 2)})
    return recs[:top_n]


def get_bundle_deals(product, top_n=3):
    r = _rules()
    if r.empty:
        return []
    bundles, seen_keys = [], set()
    for _, row in r.sort_values("lift", ascending=False).iterrows():
        ant = set(row["antecedents"])
        con = set(row["consequents"])
        bundle = ant | con
        if product in bundle and len(bundle) >= 2:
            key = frozenset(bundle)
            if key not in seen_keys:
                seen_keys.add(key)
                bundles.append({"items": sorted(bundle),
                                "lift": round(float(row["lift"]), 2),
                                "confidence": round(float(row["confidence"]), 2)})
    return bundles[:top_n]


def get_customers_also_buy(product, top_n=5):
    r = _rules()
    if r.empty:
        return []
    high = r[r["confidence"] > 0.5]
    if high.empty:
        high = r[r["confidence"] > r["confidence"].quantile(0.7)]
    mask = high["antecedents"].apply(lambda s: product in s)
    matched = high[mask].sort_values("confidence", ascending=False)
    recs, seen = [], set()
    for _, row in matched.iterrows():
        for item in row["consequents"]:
            if item != product and item not in seen:
                seen.add(item)
                recs.append({"product_name": item,
                             "lift": round(float(row["lift"]), 2),
                             "confidence": round(float(row["confidence"]), 2)})
    return recs[:top_n]


def get_cart_you_might_need(cart_items, top_n=6):
    r = _rules()
    if r.empty or not cart_items:
        return []
    cart_set = set(cart_items)
    best = {}
    for product in cart_items:
        mask = r["antecedents"].apply(lambda s: product in s)
        for _, row in r[mask].iterrows():
            for item in row["consequents"]:
                if item not in cart_set:
                    lift = float(row["lift"])
                    if item not in best or best[item] < lift:
                        best[item] = lift
    return [{"product_name": p, "lift": round(l, 2)}
            for p, l in sorted(best.items(), key=lambda x: x[1], reverse=True)[:top_n]]


def get_cart_bundles(cart_items, top_n=3):
    r = _rules()
    if r.empty or not cart_items:
        return []
    cart_set = set(cart_items)
    bundles, seen_keys = [], set()
    for _, row in r.sort_values("lift", ascending=False).iterrows():
        ant = set(row["antecedents"])
        con = set(row["consequents"])
        bundle = ant | con
        if any(i in bundle for i in cart_items):
            missing = bundle - cart_set
            if missing:
                key = frozenset(bundle)
                if key not in seen_keys:
                    seen_keys.add(key)
                    bundles.append({"items": sorted(bundle),
                                    "missing": sorted(missing),
                                    "lift": round(float(row["lift"]), 2)})
    return bundles[:top_n]


def get_complete_your_order(cart_items, top_n=3):
    return get_cart_you_might_need(cart_items, top_n=top_n)


def get_final_recs(cart_items, top_n=4):
    return get_cart_you_might_need(cart_items, top_n=top_n)


# ── Session State ─────────────────────────────────────────────────────────────
def init_state():
    defaults = {
        "page":           "home",
        "selected_product": None,
        "cart":           {},
        "rules":          None,
        "rules_lift1":    None,
        "catalog":        None,
        "dept_lookup":    {},
        "search_query":   "",
        "dept_filter":    "All",
        "checkout_cart":  {},
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


# ── Navigation Callbacks ──────────────────────────────────────────────────────
def go_home():
    st.session_state.page = "home"

def go_to_product(name):
    st.session_state.selected_product = name
    st.session_state.page = "product"

def go_to_cart():
    st.session_state.page = "cart"

def go_to_checkout():
    st.session_state.checkout_cart = dict(st.session_state.cart)
    st.session_state.page = "checkout"

def add_to_cart(name, qty=1):
    st.session_state.cart[name] = st.session_state.cart.get(name, 0) + qty

def remove_from_cart(name):
    st.session_state.cart.pop(name, None)

def add_bundle_to_cart(items):
    for item in items:
        st.session_state.cart[item] = st.session_state.cart.get(item, 0) + 1

def reset_and_go_home():
    st.session_state.cart = {}
    st.session_state.checkout_cart = {}
    st.session_state.page = "home"


# ── Header ────────────────────────────────────────────────────────────────────
def render_header():
    count = cart_count()
    cart_icon = f"🛒 Cart ({count})" if count else "🛒 Cart"

    col_logo, col_spacer, col_cart = st.columns([3, 5, 2])
    with col_logo:
        st.markdown("""
        <div style="background:linear-gradient(135deg,#1e3a5f,#2563eb);
                    padding:14px 20px;border-radius:12px;margin-bottom:4px;">
            <div style="color:white;font-size:26px;font-weight:900;letter-spacing:-1px;">
                🛒 ShopSmart
            </div>
            <div style="color:#93c5fd;font-size:11px;margin-top:1px;">
                AI-Powered Grocery Recommendations
            </div>
        </div>
        """, unsafe_allow_html=True)
    with col_cart:
        st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
        st.button(cart_icon, on_click=go_to_cart,
                  use_container_width=True, type="primary")


# ── Page 1: Home / Product Catalog ───────────────────────────────────────────
def render_home():
    catalog = st.session_state.catalog
    departments = ["All"] + sorted(catalog["department"].unique().tolist())

    # ── Sidebar ──
    with st.sidebar:
        st.markdown('<div class="sidebar-title">🏷️ Browse by Department</div>',
                    unsafe_allow_html=True)
        dept_filter = st.radio("Department", departments, label_visibility="collapsed",
                               index=departments.index(st.session_state.dept_filter)
                               if st.session_state.dept_filter in departments else 0)
        st.session_state.dept_filter = dept_filter
        st.markdown("---")
        st.markdown(f"**{len(catalog):,}** products available")

    render_header()

    # ── Search bar ──
    search = st.text_input("🔍 Search products…",
                           value=st.session_state.search_query,
                           placeholder="e.g. Banana, Yogurt, Organic Milk…",
                           label_visibility="collapsed")
    st.session_state.search_query = search

    # ── Filter catalog ──
    filtered = catalog.copy()
    if dept_filter != "All":
        filtered = filtered[filtered["department"] == dept_filter]
    if search.strip():
        filtered = filtered[filtered["product_name"].str.lower()
                            .str.contains(search.strip().lower(), na=False)]

    st.markdown(f"<div style='color:#6b7280;font-size:13px;margin-bottom:14px;'>"
                f"Showing <b>{len(filtered):,}</b> products"
                f"{' in <b>' + dept_filter + '</b>' if dept_filter != 'All' else ''}"
                f"</div>", unsafe_allow_html=True)

    if filtered.empty:
        st.info("No products found. Try a different search or department.")
        return

    # ── Product grid (5 columns, up to 100 products) ──
    products = filtered["product_name"].tolist()[:100]
    cols_per_row = 5
    rows = [products[i:i+cols_per_row] for i in range(0, len(products), cols_per_row)]

    for row_i, row in enumerate(rows):
        cols = st.columns(cols_per_row)
        for col_i, product in enumerate(row):
            with cols[col_i]:
                dept  = dept_of(product)
                color = color_of(product)
                emoji = emoji_of(product)
                bg    = color + "18"
                short = product if len(product) <= 36 else product[:34] + "…"

                st.markdown(f"""
                <div class="product-card">
                    <div class="product-img" style="background:{bg};">{emoji}</div>
                    <div><span class="dept-badge" style="background:{color};">{dept}</span></div>
                    <div class="product-name-text">{short}</div>
                </div>
                """, unsafe_allow_html=True)

                idx = row_i * cols_per_row + col_i
                st.button("View Details", key=f"view_{idx}",
                          on_click=go_to_product, args=(product,),
                          use_container_width=True)
                st.button("🛒 Add to Cart", key=f"add_{idx}",
                          on_click=add_to_cart, args=(product, 1),
                          use_container_width=True, type="primary")


# ── Page 2: Product Detail ────────────────────────────────────────────────────
def render_product_detail():
    product = st.session_state.selected_product
    if not product:
        go_home()
        st.rerun()

    dept  = dept_of(product)
    color = color_of(product)
    emoji = emoji_of(product)
    bg    = color + "18"

    render_header()

    # ── Breadcrumb / back ──
    col_back, _ = st.columns([1, 7])
    with col_back:
        st.button("← Back", on_click=go_home)

    st.markdown("<hr class='custom-divider'>", unsafe_allow_html=True)

    # ── Product info card ──
    col_img, col_info = st.columns([1, 2])

    with col_img:
        st.markdown(f"""
        <div class="detail-card" style="text-align:center;">
            <div class="detail-img" style="background:{bg};">{emoji}</div>
        </div>
        """, unsafe_allow_html=True)

    with col_info:
        st.markdown(f"""
        <div class="detail-card">
            <div class="detail-title">{product}</div>
            <div><span class="dept-tag" style="background:{color};">{dept}</span></div>
            <hr class="custom-divider">
            <div style="color:#6b7280;font-size:13px;margin-bottom:16px;">
                Fresh from the <b>{dept}</b> department · High quality guaranteed
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
        col_qty, col_btn = st.columns([1, 2])
        with col_qty:
            qty = st.number_input("Qty", min_value=1, max_value=20, value=1,
                                  label_visibility="collapsed")
        with col_btn:
            st.button("🛒 Add to Cart", key="detail_add",
                      on_click=add_to_cart, args=(product, qty),
                      use_container_width=True, type="primary")

        if product in st.session_state.cart:
            st.success(f"✓ {st.session_state.cart[product]} in cart")

    st.markdown("<hr class='custom-divider'>", unsafe_allow_html=True)

    # ── Rec 1: Frequently Bought Together ──
    fbt = get_frequently_bought_together(product)
    st.markdown('<div class="rec-section-header">🔗 Frequently Bought Together</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="rec-subtitle">Based on real purchase patterns — '
                'people who bought this also bought:</div>',
                unsafe_allow_html=True)
    if fbt:
        rcols = st.columns(min(len(fbt), 5))
        for i, rec in enumerate(fbt[:5]):
            with rcols[i]:
                rname = rec["product_name"]
                rdept = dept_of(rname)
                rcolor = color_of(rname)
                rbg   = rcolor + "18"
                remoji = emoji_of(rname)
                rshort = rname if len(rname) <= 28 else rname[:26] + "…"
                st.markdown(f"""
                <div class="rec-card">
                    <div class="rec-img" style="background:{rbg};">{remoji}</div>
                    <div class="rec-name">{rshort}</div>
                    <span class="lift-pill">lift {rec['lift']}</span>
                </div>
                """, unsafe_allow_html=True)
                st.button(f"View", key=f"fbt_{i}",
                          on_click=go_to_product, args=(rname,),
                          use_container_width=True)
                st.button("+ Cart", key=f"fbt_cart_{i}",
                          on_click=add_to_cart, args=(rname, 1),
                          use_container_width=True, type="primary")
    else:
        st.info("No frequent pairings found for this product yet.")

    # ── Rec 2: Bundle Deals ──
    bundles = get_bundle_deals(product)
    st.markdown('<div class="rec-section-header">🎁 Bundle Deals</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="rec-subtitle">Save time — grab the whole set at once:</div>',
                unsafe_allow_html=True)
    if bundles:
        for b_i, bundle in enumerate(bundles):
            chips = "".join(
                f'<span class="bundle-item-chip">'
                f'{emoji_of(item)} {item[:25]}{"…" if len(item)>25 else ""}'
                f'</span>'
                for item in bundle["items"]
            )
            st.markdown(f"""
            <div class="bundle-card">
                <div class="bundle-title">
                    Bundle {b_i + 1} &nbsp;·&nbsp; lift {bundle['lift']}
                    &nbsp;·&nbsp; {len(bundle['items'])} items
                </div>
                <div class="bundle-items">{chips}</div>
            </div>
            """, unsafe_allow_html=True)
            st.button(f"Add Bundle {b_i+1} to Cart",
                      key=f"bundle_add_{b_i}",
                      on_click=add_bundle_to_cart, args=(bundle["items"],),
                      type="primary")
    else:
        st.info("No bundle deals available for this product.")

    # ── Rec 3: Customers Also Buy ──
    also = get_customers_also_buy(product)
    st.markdown('<div class="rec-section-header">👥 Customers Also Buy</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="rec-subtitle">High-confidence picks from shoppers like you:</div>',
                unsafe_allow_html=True)
    if also:
        rcols = st.columns(min(len(also), 5))
        for i, rec in enumerate(also[:5]):
            with rcols[i]:
                rname = rec["product_name"]
                rcolor = color_of(rname)
                rbg = rcolor + "18"
                remoji = emoji_of(rname)
                rshort = rname if len(rname) <= 28 else rname[:26] + "…"
                st.markdown(f"""
                <div class="rec-card">
                    <div class="rec-img" style="background:{rbg};">{remoji}</div>
                    <div class="rec-name">{rshort}</div>
                    <span class="lift-pill">conf {rec['confidence']}</span>
                </div>
                """, unsafe_allow_html=True)
                st.button(f"View", key=f"also_{i}",
                          on_click=go_to_product, args=(rname,),
                          use_container_width=True)
                st.button("+ Cart", key=f"also_cart_{i}",
                          on_click=add_to_cart, args=(rname, 1),
                          use_container_width=True, type="primary")
    else:
        st.info("No secondary recommendations available yet.")


# ── Page 3: Shopping Cart ─────────────────────────────────────────────────────
def render_cart():
    render_header()

    col_back, _ = st.columns([1, 7])
    with col_back:
        st.button("← Continue Shopping", on_click=go_home)

    st.markdown("## 🛒 Your Shopping Cart")

    cart = st.session_state.cart
    cart_items = list(cart.keys())

    if not cart:
        st.info("Your cart is empty. Go explore our products!")
        st.button("Start Shopping", on_click=go_home, type="primary")
        return

    col_cart, col_summary = st.columns([2, 1])

    with col_cart:
        st.markdown(f"**{len(cart)} item(s) in your cart**")
        for product in list(cart.keys()):
            qty   = cart[product]
            dept  = dept_of(product)
            color = color_of(product)
            emoji = emoji_of(product)
            bg    = color + "18"
            short = product if len(product) <= 40 else product[:38] + "…"

            c1, c2, c3, c4 = st.columns([0.6, 3, 1, 1])
            with c1:
                st.markdown(
                    f'<div style="background:{bg};border-radius:8px;'
                    f'width:48px;height:48px;display:flex;align-items:center;'
                    f'justify-content:center;font-size:24px;">{emoji}</div>',
                    unsafe_allow_html=True)
            with c2:
                st.markdown(f"**{short}**")
                st.markdown(f'<span class="dept-badge" style="background:{color};">'
                            f'{dept}</span>', unsafe_allow_html=True)
            with c3:
                new_qty = st.number_input("", min_value=1, max_value=20,
                                          value=qty,
                                          key=f"qty_{product}",
                                          label_visibility="collapsed")
                if new_qty != qty:
                    st.session_state.cart[product] = new_qty
                    st.rerun()
            with c4:
                st.button("🗑️ Remove", key=f"remove_{product}",
                          on_click=remove_from_cart, args=(product,))
            st.markdown("<hr class='custom-divider'>", unsafe_allow_html=True)

        # ── Cart Rec 1: You might also need ──
        st.markdown('<div class="rec-section-header">💡 You Might Also Need</div>',
                    unsafe_allow_html=True)
        st.markdown('<div class="rec-subtitle">Based on everything in your cart:</div>',
                    unsafe_allow_html=True)
        need = get_cart_you_might_need(cart_items, top_n=6)
        if need:
            n_cols = st.columns(min(len(need), 6))
            for i, rec in enumerate(need[:6]):
                with n_cols[i]:
                    rname = rec["product_name"]
                    rcolor = color_of(rname)
                    rbg = rcolor + "18"
                    remoji = emoji_of(rname)
                    rshort = rname if len(rname) <= 22 else rname[:20] + "…"
                    st.markdown(f"""
                    <div class="rec-card">
                        <div class="rec-img" style="background:{rbg};">{remoji}</div>
                        <div class="rec-name">{rshort}</div>
                        <span class="lift-pill">lift {rec['lift']}</span>
                    </div>
                    """, unsafe_allow_html=True)
                    st.button("+ Add", key=f"need_{i}",
                              on_click=add_to_cart, args=(rname, 1),
                              use_container_width=True, type="primary")
        else:
            st.info("Add more items to get recommendations.")

        # ── Cart Rec 2: Popular Bundles ──
        st.markdown('<div class="rec-section-header">🎁 Popular Bundles for Your Cart</div>',
                    unsafe_allow_html=True)
        cbundles = get_cart_bundles(cart_items, top_n=3)
        if cbundles:
            for b_i, bundle in enumerate(cbundles):
                missing_chips = "".join(
                    f'<span class="bundle-item-chip" style="background:#fef3c7;'
                    f'border-color:#fde68a;color:#92400e;">'
                    f'{emoji_of(item)} {item[:22]}{"…" if len(item)>22 else ""}'
                    f'</span>'
                    for item in bundle["missing"]
                )
                all_chips = "".join(
                    f'<span class="bundle-item-chip">'
                    f'{emoji_of(item)} {item[:22]}{"…" if len(item)>22 else ""}'
                    f'</span>'
                    for item in bundle["items"]
                    if item not in cart.keys()
                ) or missing_chips
                st.markdown(f"""
                <div class="bundle-card">
                    <div class="bundle-title">
                        Bundle suggestion · lift {bundle['lift']}
                    </div>
                    <div style="font-size:11px;color:#6b7280;margin-bottom:6px;">
                        Add these to complete the bundle:
                    </div>
                    <div class="bundle-items">{all_chips}</div>
                </div>
                """, unsafe_allow_html=True)
                st.button(f"Add Missing Items to Cart",
                          key=f"cbundle_{b_i}",
                          on_click=add_bundle_to_cart, args=(bundle["missing"],))
        else:
            st.info("No bundle suggestions for current cart.")

        # ── Cart Rec 3: Complete Your Order ──
        st.markdown('<div class="rec-section-header">⚡ Complete Your Order</div>',
                    unsafe_allow_html=True)
        st.markdown('<div class="rec-subtitle">Highest-lift picks relative to your cart:</div>',
                    unsafe_allow_html=True)
        complete = get_complete_your_order(cart_items, top_n=3)
        if complete:
            c_cols = st.columns(3)
            for i, rec in enumerate(complete[:3]):
                with c_cols[i]:
                    rname = rec["product_name"]
                    rcolor = color_of(rname)
                    rbg = rcolor + "18"
                    remoji = emoji_of(rname)
                    rshort = rname if len(rname) <= 28 else rname[:26] + "…"
                    st.markdown(f"""
                    <div class="rec-card">
                        <div class="rec-img" style="background:{rbg};">{remoji}</div>
                        <div class="rec-name">{rshort}</div>
                        <span class="lift-pill">lift {rec['lift']}</span>
                    </div>
                    """, unsafe_allow_html=True)
                    st.button("+ Add", key=f"complete_{i}",
                              on_click=add_to_cart, args=(rname, 1),
                              use_container_width=True, type="primary")

    with col_summary:
        total_items = sum(cart.values())
        st.markdown(f"""
        <div class="order-summary-box">
            <div style="font-size:18px;font-weight:800;color:#1e3a5f;margin-bottom:16px;">
                📋 Order Summary
            </div>
            <div style="display:flex;justify-content:space-between;margin-bottom:8px;">
                <span style="color:#6b7280;">Items</span>
                <b>{len(cart)}</b>
            </div>
            <div style="display:flex;justify-content:space-between;margin-bottom:8px;">
                <span style="color:#6b7280;">Total quantity</span>
                <b>{total_items}</b>
            </div>
            <hr class="custom-divider">
            <div style="font-size:13px;color:#6b7280;margin-bottom:16px;">
                Prices simulated for demo purposes
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
        st.button("✅ Proceed to Checkout", on_click=go_to_checkout,
                  use_container_width=True, type="primary")


# ── Page 4: Checkout / Order Confirmation ────────────────────────────────────
def render_checkout():
    render_header()

    cart = st.session_state.checkout_cart
    cart_items = list(cart.keys())

    if not cart:
        go_home()
        st.rerun()

    total_items = sum(cart.values())

    st.markdown("## ✅ Checkout — Order Summary")

    col_order, col_confirm = st.columns([1, 1])

    with col_order:
        st.markdown(f"""
        <div class="order-summary-box">
            <div style="font-size:17px;font-weight:800;color:#1e3a5f;margin-bottom:16px;">
                🧾 Your Order
            </div>
        """, unsafe_allow_html=True)

        for product, qty in cart.items():
            dept  = dept_of(product)
            color = color_of(product)
            emoji = emoji_of(product)
            bg    = color + "18"
            short = product if len(product) <= 35 else product[:33] + "…"
            st.markdown(f"""
            <div style="display:flex;align-items:center;gap:10px;
                        padding:8px 0;border-bottom:1px solid #f3f4f6;">
                <div style="background:{bg};border-radius:8px;width:36px;height:36px;
                            display:flex;align-items:center;justify-content:center;
                            font-size:18px;">{emoji}</div>
                <div style="flex:1;">
                    <div style="font-size:13px;font-weight:600;">{short}</div>
                    <div style="font-size:11px;color:#6b7280;">{dept} · qty {qty}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown(f"""
            <div style="padding-top:14px;">
                <div style="display:flex;justify-content:space-between;">
                    <span style="color:#6b7280;">Total items</span>
                    <b>{len(cart)} products</b>
                </div>
                <div style="display:flex;justify-content:space-between;margin-top:4px;">
                    <span style="color:#6b7280;">Total quantity</span>
                    <b>{total_items} units</b>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    with col_confirm:
        st.markdown("""
        <div class="confirm-box">
            <div style="font-size:56px;margin-bottom:12px;">🎉</div>
            <div style="font-size:22px;font-weight:800;color:#15803d;margin-bottom:8px;">
                Order Confirmed!
            </div>
            <div style="color:#166534;font-size:14px;line-height:1.6;">
                Thank you for shopping at ShopSmart!<br>
                Your groceries will be delivered fresh.
            </div>
        </div>
        """, unsafe_allow_html=True)
        st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
        st.button("🏠 Continue Shopping", on_click=reset_and_go_home,
                  use_container_width=True, type="primary")

    st.markdown("<hr class='custom-divider'>", unsafe_allow_html=True)

    # ── Final Recommendations ──
    st.markdown('<div class="rec-section-header">🌟 Because You Ordered These, Others Also Bought</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="rec-subtitle">One last look — top picks from shoppers with similar orders:</div>',
                unsafe_allow_html=True)

    final_recs = get_final_recs(cart_items, top_n=4)
    if final_recs:
        f_cols = st.columns(4)
        for i, rec in enumerate(final_recs[:4]):
            with f_cols[i]:
                rname = rec["product_name"]
                rcolor = color_of(rname)
                rbg = rcolor + "18"
                remoji = emoji_of(rname)
                rshort = rname if len(rname) <= 28 else rname[:26] + "…"
                st.markdown(f"""
                <div class="rec-card">
                    <div class="rec-img" style="background:{rbg};">{remoji}</div>
                    <div class="rec-name">{rshort}</div>
                    <span class="lift-pill">lift {rec['lift']}</span>
                </div>
                """, unsafe_allow_html=True)
                st.button("View", key=f"final_{i}",
                          on_click=go_to_product, args=(rname,),
                          use_container_width=True)
    else:
        st.info("Recommendation engine warming up — thank you for your order!")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    inject_css()
    init_state()

    # Load data once
    if st.session_state.rules is None:
        with st.spinner("⚙️ Running Market Basket Analysis (Apriori)… this takes ~20s on first load"):
            rules, rules_lift1, catalog, dept_lookup = load_and_process()
            st.session_state.rules       = rules
            st.session_state.rules_lift1 = rules_lift1
            st.session_state.catalog     = catalog
            st.session_state.dept_lookup = dept_lookup

    page = st.session_state.page

    if page == "home":
        render_home()
    elif page == "product":
        render_product_detail()
    elif page == "cart":
        render_cart()
    elif page == "checkout":
        render_checkout()
    else:
        render_home()


if __name__ == "__main__":
    main()
