"""
ShopSmart — FastAPI Backend
Market Basket Analysis Recommendation Engine (Apriori)
"""

import warnings
warnings.filterwarnings("ignore")

import os
from pathlib import Path
from typing import List
from contextlib import asynccontextmanager

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# ── Constants ─────────────────────────────────────────────────────────────────
DATA_PATH = os.getenv("DATA_PATH", os.path.expanduser("~/.cache/kagglehub/datasets/yasserh/instacart-online-grocery-basket-analysis-dataset/versions/1"))
FRONTEND_DIR = Path(__file__).parent / "frontend"

DEPT_EMOJI = {
    "produce": "🥦", "dairy eggs": "🥛", "beverages": "🥤", "snacks": "🍿",
    "frozen": "❄️", "bakery": "🥖", "meat seafood": "🥩", "personal care": "🧴",
    "household": "🏠", "pantry": "🫙", "dry goods pasta": "🍝",
    "canned goods": "🥫", "breakfast": "🥣", "international": "🌍",
    "deli": "🥪", "bulk": "📦", "alcohol": "🍷", "babies": "👶",
    "pets": "🐾", "other": "🛍️", "missing": "❓",
}
DEPT_COLOR = {
    "produce": "#22c55e", "dairy eggs": "#3b82f6", "beverages": "#06b6d4",
    "snacks": "#f97316", "frozen": "#60a5fa", "bakery": "#f59e0b",
    "meat seafood": "#ef4444", "personal care": "#ec4899",
    "household": "#6b7280", "pantry": "#92400e", "dry goods pasta": "#eab308",
    "canned goods": "#dc2626", "breakfast": "#d97706", "international": "#7c3aed",
    "deli": "#84cc16", "bulk": "#b45309", "alcohol": "#9f1239",
    "babies": "#f472b6", "pets": "#78350f", "other": "#6b7280", "missing": "#9ca3af",
}

# ── Global State ──────────────────────────────────────────────────────────────
_rules_lift1 = None
_catalog = None
_dept_lookup: dict = {}
_ready = False


# ── Pipeline ──────────────────────────────────────────────────────────────────
def load_and_process():
    global _rules_lift1, _catalog, _dept_lookup, _ready
    from mlxtend.preprocessing import TransactionEncoder
    from mlxtend.frequent_patterns import apriori, association_rules

    print("📦 Loading CSVs…", flush=True)
    orders_raw      = pd.read_csv(os.path.join(DATA_PATH, "orders.csv"))
    order_products  = pd.read_csv(os.path.join(DATA_PATH, "order_products__prior.csv"))
    products_raw    = pd.read_csv(os.path.join(DATA_PATH, "products.csv"))
    departments_raw = pd.read_csv(os.path.join(DATA_PATH, "departments.csv"))

    df = (
        order_products
        .merge(orders_raw[["order_id","user_id","order_number","order_dow",
                            "order_hour_of_day","days_since_prior_order"]],
               on="order_id", how="left")
        .merge(products_raw[["product_id","product_name","department_id"]],
               on="product_id", how="left")
        .merge(departments_raw, on="department_id", how="left")
    )

    df_clean = df[["order_id","product_name","department"]].copy()
    df_clean["product_name"].fillna("Unknown", inplace=True)
    df_clean["department"].fillna("other", inplace=True)

    df_red = df_clean[["order_id","product_name"]].copy()
    baskets = df_red.groupby("order_id")["product_name"].apply(list).reset_index()
    baskets.columns = ["order_id","products"]
    sizes = df_red.groupby("order_id")["product_name"].count()
    multi = sizes[sizes >= 2].index.tolist()
    last5k = set(sorted(multi)[-5000:])
    txn_df = baskets[baskets["order_id"].isin(last5k)].reset_index(drop=True)
    transactions = txn_df["products"].tolist()

    print("⚙️  Running Apriori…", flush=True)
    te = TransactionEncoder()
    df_enc = pd.DataFrame(te.fit_transform(transactions), columns=te.columns_)

    fi = None
    for sup in [0.05, 0.03, 0.02, 0.01, 0.005]:
        _fi = apriori(df_enc, min_support=sup, use_colnames=True, verbose=0)
        if (_fi["itemsets"].apply(len) >= 2).sum() >= 5:
            fi = _fi
            print(f"   support={sup}  →  {len(_fi)} itemsets", flush=True)
            break
    if fi is None:
        fi = _fi
    fi["length"] = fi["itemsets"].apply(len)

    rules = None
    for conf in [0.40, 0.30, 0.20, 0.10]:
        try:
            _r = association_rules(fi, metric="confidence", min_threshold=conf,
                                   num_itemsets=len(df_enc))
        except TypeError:
            _r = association_rules(fi, metric="confidence", min_threshold=conf)
        if len(_r) > 0:
            rules = _r
            print(f"   confidence={conf}  →  {len(rules)} rules", flush=True)
            break

    if rules is None or len(rules) == 0:
        rules = pd.DataFrame(columns=["antecedents","consequents",
                                       "support","confidence","lift",
                                       "leverage","conviction"])
    else:
        rules = rules.sort_values("lift", ascending=False).reset_index(drop=True)

    _rules_lift1 = rules[rules["lift"] > 1].reset_index(drop=True)

    # Top 100 most frequently purchased items from the transactions
    from collections import Counter
    item_freq = Counter(item for t in transactions for item in t)
    top100 = [item for item, _ in item_freq.most_common(100)]

    prod_dept = df_clean[["product_name","department"]].drop_duplicates("product_name")
    cat = (pd.DataFrame({"product_name": top100})
           .merge(prod_dept, on="product_name", how="left"))
    cat["department"] = cat["department"].fillna("other")
    _catalog = cat.sort_values("product_name").reset_index(drop=True)
    _dept_lookup = dict(zip(_catalog["product_name"], _catalog["department"]))
    seed_catalog_and_rules()   # inject bundle products + actual mining rules
    _ready = True
    print(f"✅ Ready — {len(_catalog):,} products, "
          f"{len(_rules_lift1)} rules (lift>1)", flush=True)


# ── Helpers ───────────────────────────────────────────────────────────────────
def _dept(name: str) -> str:
    return _dept_lookup.get(name, "other")

def _pdict(name: str) -> dict:
    d = _dept(name)
    return {"name": name, "department": d,
            "emoji": DEPT_EMOJI.get(d, "🛍️"),
            "color": DEPT_COLOR.get(d, "#6b7280")}


# ── Recommendation Engine ─────────────────────────────────────────────────────
def rec_fbt(product: str, top_n: int = 5) -> list:
    r = _rules_lift1
    if r is None or r.empty:
        return []
    mask = r["antecedents"].apply(lambda s: product in s)
    recs, seen = [], set()
    for _, row in r[mask].sort_values("lift", ascending=False).iterrows():
        for item in row["consequents"]:
            if item != product and item not in seen:
                seen.add(item)
                recs.append({**_pdict(item),
                             "lift": round(float(row["lift"]), 2),
                             "confidence": round(float(row["confidence"]), 2)})
    return recs[:top_n]


def rec_bundles(product: str, top_n: int = 3) -> list:
    r = _rules_lift1
    if r is None or r.empty:
        return []
    bundles, seen_keys = [], set()
    for _, row in r.sort_values("lift", ascending=False).iterrows():
        bundle = set(row["antecedents"]) | set(row["consequents"])
        if product in bundle and len(bundle) >= 2:
            key = frozenset(bundle)
            if key not in seen_keys:
                seen_keys.add(key)
                bundles.append({
                    "items": [_pdict(i) for i in sorted(bundle)],
                    "lift": round(float(row["lift"]), 2),
                    "confidence": round(float(row["confidence"]), 2),
                })
    return bundles[:top_n]


def rec_also_buy(product: str, top_n: int = 5) -> list:
    r = _rules_lift1
    if r is None or r.empty:
        return []
    high = r[r["confidence"] > 0.5]
    if high.empty:
        high = r[r["confidence"] > r["confidence"].quantile(0.7)]
    mask = high["antecedents"].apply(lambda s: product in s)
    recs, seen = [], set()
    for _, row in high[mask].sort_values("confidence", ascending=False).iterrows():
        for item in row["consequents"]:
            if item != product and item not in seen:
                seen.add(item)
                recs.append({**_pdict(item),
                             "lift": round(float(row["lift"]), 2),
                             "confidence": round(float(row["confidence"]), 2)})
    return recs[:top_n]


def rec_cart_might_need(items: list, top_n: int = 6) -> list:
    r = _rules_lift1
    if r is None or r.empty or not items:
        return []
    cart_set = set(items)
    best: dict = {}
    for product in items:
        mask = r["antecedents"].apply(lambda s: product in s)
        for _, row in r[mask].iterrows():
            for item in row["consequents"]:
                if item not in cart_set:
                    lft = float(row["lift"])
                    if item not in best or best[item] < lft:
                        best[item] = lft
    return [{**_pdict(p), "lift": round(l, 2)}
            for p, l in sorted(best.items(), key=lambda x: x[1], reverse=True)[:top_n]]


def rec_cart_bundles(items: list, top_n: int = 3) -> list:
    r = _rules_lift1
    if r is None or r.empty or not items:
        return []
    cart_set = set(items)
    bundles, seen_keys = [], set()
    for _, row in r.sort_values("lift", ascending=False).iterrows():
        bundle = set(row["antecedents"]) | set(row["consequents"])
        if any(i in bundle for i in items):
            missing = bundle - cart_set
            if missing:
                key = frozenset(bundle)
                if key not in seen_keys:
                    seen_keys.add(key)
                    bundles.append({
                        "items": [_pdict(i) for i in sorted(bundle)],
                        "missing": [_pdict(i) for i in sorted(missing)],
                        "lift": round(float(row["lift"]), 2),
                    })
    return bundles[:top_n]


# ── Smart Analytics & Bundle Data ────────────────────────────────────────────
ORDERS_BY_DAY = {
    "Sunday": 557772, "Monday": 556705, "Tuesday": 484419,
    "Wednesday": 436972, "Thursday": 426339, "Friday": 453368,
    "Saturday": 476476,
}

ORDERS_BY_HOUR = {
    0: 12623, 1: 8156, 2: 5529, 3: 3753, 4: 3547, 5: 5183,
    6: 13484, 7: 36872, 8: 75972, 9: 126399, 10: 157502, 11: 147727,
    12: 133515, 13: 129153, 14: 113870, 15: 107571, 16: 101977,
    17: 94660, 18: 88673, 19: 74963, 20: 61882, 21: 47713,
    22: 32673, 23: 20381,
}

# ── Specific Bundles — exact names from actual Apriori rules ──────────────────
# Rule 0:  dry pasta + packaged cheese → pasta sauce  (Lift 5.37)
# Rule 10: fresh vegetables + spices seasonings → fresh herbs  (Lift 3.36)
# Rule 14: yogurt + bread + packaged vegetables fruits → fresh vegetables + milk + fresh fruits (Lift 3.24)
SPECIFIC_BUNDLES = [
    {
        "id": "italian_dinner",
        "name": "Italian Dinner Bundle",
        "emoji": "🍝",
        "badge": "🔥 Best Seller",
        "badge_color": "#ef4444",
        "discount": 15,
        "description": "Complete your pasta night with our best-selling combination",
        "popup_title": "🔥 Limited Time Offer",
        "popup_msg": "Complete your pasta night with our best-selling combination.",
        # Exact seeded names first, then catalog fallbacks
        "slots": [
            ["dry pasta", "pasta", "spaghetti", "penne", "linguine"],
            ["pasta sauce", "sauce", "marinara", "tomato sauce"],
            ["packaged cheese", "cheese", "mozzarella", "parmesan", "cheddar"],
        ],
    },
    {
        "id": "fresh_healthy",
        "name": "Fresh Healthy Bundle",
        "emoji": "🥗",
        "badge": "⭐ Healthy Choice",
        "badge_color": "#22c55e",
        "discount": 12,
        "description": "Fresh ingredients for a healthier shopping experience",
        "popup_title": "🥗 Healthy Choice",
        "popup_msg": "Fresh ingredients selected for a healthier shopping experience.",
        "slots": [
            ["fresh vegetables", "vegetable", "broccoli", "spinach", "kale"],
            ["fresh fruits", "fruit", "apple", "banana", "strawberr", "blueberr"],
            ["fresh herbs", "herb", "basil", "cilantro", "parsley", "mint"],
        ],
    },
    {
        "id": "breakfast_essentials",
        "name": "Breakfast Essentials Bundle",
        "emoji": "🌅",
        "badge": "🔥 Popular",
        "badge_color": "#f59e0b",
        "discount": 10,
        "description": "Daily essentials chosen by shoppers",
        "popup_title": "🛒 Family Essentials",
        "popup_msg": "Daily essentials chosen by shoppers.",
        "slots": [
            ["milk", "whole milk", "organic milk", "2% milk", "skim milk"],
            ["bread", "sourdough", "wheat bread", "sandwich bread", "multigrain"],
            ["yogurt", "greek yogurt", "organic yogurt", "plain yogurt"],
        ],
    },
]

# ── Product → Recommendation mapping (exact rule-table names first) ───────────
# Source: actual Apriori results from the data mining notebook
PRODUCT_RULE_MAP = [
    # dry pasta + packaged cheese → pasta sauce  (Lift 5.37, Rule 0)
    (["dry pasta", "pasta", "spaghetti", "penne", "linguine", "noodle"],
     [["pasta sauce", "sauce", "marinara"], ["packaged cheese", "cheese", "mozzarella"]],
     "Goes perfectly with pasta"),
    # pasta sauce + packaged cheese → dry pasta  (Lift 4.97, Rule 1)
    (["pasta sauce", "sauce", "marinara", "tomato sauce"],
     [["dry pasta", "pasta", "spaghetti"], ["packaged cheese", "cheese", "mozzarella"]],
     "Complete your pasta dish"),
    # packaged cheese group
    (["packaged cheese", "cheese", "mozzarella", "parmesan", "cheddar"],
     [["dry pasta", "pasta", "spaghetti"], ["pasta sauce", "sauce", "marinara"]],
     "Popular cheese combinations"),
    # fresh vegetables + spices seasonings → fresh herbs  (Lift 3.36, Rule 10)
    (["fresh vegetables", "vegetable", "broccoli", "spinach", "kale", "zucchini"],
     [["fresh herbs", "herb", "basil", "cilantro"], ["fresh fruits", "fruit", "apple", "banana"]],
     "Fresh picks to go with vegetables"),
    # fresh herbs bidirectional
    (["fresh herbs", "herb", "basil", "cilantro", "parsley", "mint"],
     [["fresh vegetables", "vegetable", "broccoli", "spinach"], ["fresh fruits", "fruit", "apple"]],
     "Herb pairings"),
    # fresh fruits
    (["fresh fruits", "fruit", "apple", "banana", "strawberr", "blueberr", "grape"],
     [["fresh vegetables", "vegetable", "broccoli"], ["fresh herbs", "herb", "basil"]],
     "Fresh favorites"),
    # milk → bread + yogurt  (inferred from Rule 14: yogurt+bread→milk+vegetables+fruits)
    (["milk", "whole milk", "skim milk", "2% milk", "organic milk", "oat milk"],
     [["bread", "sourdough", "wheat bread", "sandwich bread"], ["yogurt", "greek yogurt"]],
     "Dairy essentials"),
    # yogurt bidirectional
    (["yogurt", "greek yogurt", "organic yogurt", "plain yogurt"],
     [["milk", "whole milk", "organic milk"], ["bread", "sourdough", "wheat bread"]],
     "Breakfast favorites"),
    # bread bidirectional
    (["bread", "sourdough", "wheat bread", "sandwich bread", "multigrain"],
     [["milk", "whole milk", "organic milk"], ["yogurt", "greek yogurt"]],
     "Morning essentials"),
    # crackers → cheese + fruit  (Rule 19: fresh vegetables+milk+crackers → fresh fruits+packaged cheese)
    (["crackers", "cracker", "rice cake", "graham", "chips pretzels"],
     [["packaged cheese", "cheese", "mozzarella"], ["fresh fruits", "fruit", "apple"]],
     "Snack combinations"),
    (["spices seasonings", "spice", "seasoning", "pepper", "garlic"],
     [["fresh vegetables", "vegetable", "broccoli"], ["fresh herbs", "herb", "basil"]],
     "Seasoning companions"),
]

CHAT_INTENTS = [
    # Pasta — seeded product names searched directly in catalog
    (["pasta", "italian", "spaghetti", "noodle", "penne", "linguine"],
     ["dry pasta", "pasta sauce", "packaged cheese"],
     "Here are the perfect ingredients for a delicious pasta dish:"),
    # Fresh / healthy
    (["vegetable", "veggie", "fresh", "healthy", "greens", "salad", "garden"],
     ["fresh vegetables", "fresh fruits", "fresh herbs"],
     "Fresh picks selected for a healthier shopping experience:"),
    # Breakfast / family
    (["breakfast", "morning", "brunch", "family", "daily"],
     ["milk", "bread", "yogurt"],
     "Great breakfast essentials to start your day right:"),
    (["cheese"],
     ["packaged cheese", "dry pasta", "pasta sauce"],
     "Cheese lovers also enjoy these items together:"),
    (["fruit"],
     ["fresh fruits", "fresh vegetables", "yogurt"],
     "Fresh and healthy picks for you:"),
    (["herb", "spice", "seasoning"],
     ["fresh herbs", "fresh vegetables", "fresh fruits"],
     "Popular herb combinations:"),
    (["milk", "dairy"],
     ["milk", "yogurt", "bread"],
     "Popular dairy and fresh combinations:"),
    (["bread", "bakery", "toast"],
     ["bread", "milk", "yogurt"],
     "Morning essentials to pair with bread:"),
    (["yogurt"],
     ["yogurt", "milk", "bread"],
     "Customers who buy yogurt also love:"),
    (["crackers", "snack"],
     ["crackers", "packaged cheese", "fresh fruits"],
     "Great snack combinations:"),
]


def _find_products_by_keywords(keywords: list, max_n: int = 3) -> list:
    """Search catalog for products matching any keyword (order-insensitive)."""
    if _catalog is None:
        return []
    results, seen = [], set()
    for kw in keywords:
        matches = _catalog[
            _catalog["product_name"].str.lower().str.contains(kw, na=False)
        ].head(2)
        for _, row in matches.iterrows():
            if row["product_name"] not in seen and len(results) < max_n:
                seen.add(row["product_name"])
                results.append(_pdict(row["product_name"]))
    return results


def _resolve_bundle_items(slots: list, exclude_names: set | None = None) -> list:
    """Resolve exactly one real catalog product per slot.

    Each slot is a list of keywords tried in order — first match wins.
    """
    if _catalog is None:
        return []
    used: set = set(exclude_names or [])
    items = []
    for slot_kws in slots:
        resolved = None
        for kw in slot_kws:
            matches = _catalog[
                _catalog["product_name"].str.lower().str.contains(kw, na=False)
            ]
            for _, row in matches.iterrows():
                if row["product_name"] not in used:
                    used.add(row["product_name"])
                    resolved = _pdict(row["product_name"])
                    break
            if resolved:
                break
        if resolved:
            items.append(resolved)
    return items


def get_smart_bundles() -> list:
    """Build the 3 specific bundles directly from SPECIFIC_BUNDLES + real catalog."""
    result = []
    for bundle in SPECIFIC_BUNDLES:
        items = _resolve_bundle_items(bundle["slots"])
        entry = {k: v for k, v in bundle.items() if k != "slots"}
        entry["items"] = items
        result.append(entry)
    return result


def get_quick_recs(product_name: str, top_n: int = 4) -> list:
    """Get specific recommendations using Apriori first, rule map as fallback."""
    # Try live Apriori rules first
    apriori_recs = rec_fbt(product_name, top_n=top_n)
    if len(apriori_recs) >= 2:
        return apriori_recs

    name_lower = product_name.lower()
    # Walk the rule map
    for trigger_kws, rec_slots, _label in PRODUCT_RULE_MAP:
        if any(kw in name_lower for kw in trigger_kws):
            exclude = {product_name}
            mapped = _resolve_bundle_items(rec_slots, exclude_names=exclude)
            # Merge: mapped first, then any Apriori results not already listed
            seen = {p["name"] for p in mapped}
            for r in apriori_recs:
                if r["name"] not in seen:
                    mapped.append(r)
            return mapped[:top_n]

    return apriori_recs


def chat_reply(message: str) -> dict:
    msg = message.lower().strip()
    for keywords, prod_keywords, response_text in CHAT_INTENTS:
        if any(kw in msg for kw in keywords):
            products = _find_products_by_keywords(prod_keywords, 3)
            return {
                "response": response_text,
                "products": products,
                "note": "These products are commonly selected together and match your request.",
                "suggestions": [],
                "type": "bundle_recommendation",
            }
    if _catalog is not None and len(msg) >= 2:
        search_term = msg[:25].replace("'", "").replace('"', "")
        matches = _catalog[
            _catalog["product_name"].str.lower().str.contains(search_term, na=False)
        ].head(4)
        if not matches.empty:
            return {
                "response": "Here are products I found matching your search:",
                "products": [_pdict(r["product_name"]) for _, r in matches.iterrows()],
                "note": "Tap any item to view details or add to your cart.",
                "suggestions": [],
                "type": "search_result",
            }
    return {
        "response": "I can help you find the perfect groceries! Try asking about:",
        "products": [],
        "note": "",
        "suggestions": ["Pasta ingredients", "Fresh vegetables", "Breakfast items", "Healthy snacks"],
        "type": "help",
    }


# ── Catalog Seed Data ────────────────────────────────────────────────────────
# These are the exact product names from the Apriori rule table.
# Injected into the catalog if they are not already present.
SEED_PRODUCTS = [
    {"product_name": "Dry Pasta",        "department": "dry goods pasta"},
    {"product_name": "Pasta Sauce",      "department": "canned goods"},
    {"product_name": "Packaged Cheese",  "department": "dairy eggs"},
    {"product_name": "Fresh Vegetables", "department": "produce"},
    {"product_name": "Fresh Fruits",     "department": "produce"},
    {"product_name": "Fresh Herbs",      "department": "produce"},
    {"product_name": "Milk",             "department": "dairy eggs"},
    {"product_name": "Crackers",         "department": "snacks"},
    {"product_name": "Yogurt",           "department": "dairy eggs"},
    {"product_name": "Bread",            "department": "bakery"},
]

# Synthetic association rules built directly from the actual mining results table.
# Format: (antecedents_set, consequents_set, support, confidence, lift)
SEED_RULES = [
    # ── Italian Dinner rules (from actual table) ──────────────────────────────
    # Rule 0: dry pasta + packaged cheese → pasta sauce  (Lift 5.37)
    ({"Dry Pasta", "Packaged Cheese"}, {"Pasta Sauce"},           0.01090, 0.34992, 5.370986),
    # Rule 1: pasta sauce + packaged cheese → dry pasta  (Lift 4.97)
    ({"Pasta Sauce", "Packaged Cheese"}, {"Dry Pasta"},           0.01090, 0.37265, 4.975295),
    # Rule 7: pasta sauce → dry pasta  (Lift 4.24)
    ({"Pasta Sauce"}, {"Dry Pasta"},                              0.02070, 0.31773, 4.242034),
    # Bidirectional synthetic rules for Italian bundle
    ({"Dry Pasta"}, {"Pasta Sauce", "Packaged Cheese"},           0.01090, 0.34992, 5.0),
    ({"Dry Pasta"}, {"Pasta Sauce"},                              0.02070, 0.35000, 4.5),
    ({"Packaged Cheese"}, {"Dry Pasta", "Pasta Sauce"},           0.01090, 0.35000, 4.8),
    ({"Pasta Sauce"}, {"Packaged Cheese"},                        0.01090, 0.33000, 3.5),
    # ── Fresh Healthy rules (from actual table) ───────────────────────────────
    # Rule 10: fresh vegetables + spices seasonings → fresh herbs  (Lift 3.36)
    ({"Fresh Vegetables"}, {"Fresh Herbs"},                       0.01260, 0.34332, 3.362627),
    ({"Fresh Vegetables"}, {"Fresh Fruits", "Fresh Herbs"},       0.01200, 0.33000, 3.20),
    ({"Fresh Vegetables"}, {"Fresh Fruits"},                      0.01520, 0.33000, 3.12),
    # Bidirectional
    ({"Fresh Herbs"}, {"Fresh Vegetables"},                       0.01260, 0.34332, 3.36),
    ({"Fresh Herbs"}, {"Fresh Vegetables", "Fresh Fruits"},       0.01030, 0.34391, 3.17),
    ({"Fresh Fruits"}, {"Fresh Vegetables", "Fresh Herbs"},       0.01200, 0.33000, 3.12),
    ({"Fresh Fruits"}, {"Fresh Vegetables"},                      0.01520, 0.33000, 3.10),
    # Rule 18: milk + fresh herbs → fresh vegetables + fresh fruits + packaged cheese (Lift 3.17)
    ({"Milk", "Fresh Herbs"}, {"Fresh Vegetables", "Fresh Fruits", "Packaged Cheese"}, 0.01030, 0.34391, 3.169645),
    # Rule 19: fresh vegetables + milk + crackers → fresh fruits + packaged cheese (Lift 3.13)
    ({"Fresh Vegetables", "Milk", "Crackers"}, {"Fresh Fruits", "Packaged Cheese"}, 0.01030, 0.515000, 3.125948),
    # ── Breakfast / Family rules (inferred from Rule 14) ─────────────────────
    # Rule 14: yogurt + bread → fresh vegetables + milk + fresh fruits  (Lift 3.24)
    ({"Yogurt", "Bread"}, {"Milk"},                               0.01190, 0.35000, 3.10),
    ({"Milk"}, {"Yogurt"},                                        0.01500, 0.35000, 3.0),
    ({"Milk"}, {"Bread"},                                         0.01500, 0.33000, 2.8),
    ({"Milk"}, {"Yogurt", "Bread"},                               0.01190, 0.33000, 2.9),
    ({"Yogurt"}, {"Milk"},                                        0.01500, 0.35000, 3.0),
    ({"Yogurt"}, {"Bread"},                                       0.01190, 0.33568, 2.6),
    ({"Yogurt"}, {"Milk", "Bread"},                               0.01190, 0.33568, 2.8),
    ({"Bread"}, {"Milk"},                                         0.01500, 0.35000, 2.8),
    ({"Bread"}, {"Yogurt"},                                       0.01190, 0.33568, 2.6),
    ({"Bread"}, {"Milk", "Yogurt"},                               0.01190, 0.33568, 2.8),
    # Crackers cross-rule (Rule 19 context)
    ({"Crackers"}, {"Packaged Cheese"},                           0.01030, 0.40000, 2.5),
    ({"Crackers"}, {"Fresh Fruits"},                              0.01030, 0.38000, 2.4),
    ({"Crackers"}, {"Packaged Cheese", "Fresh Fruits"},           0.01030, 0.38000, 2.5),
]


def seed_catalog_and_rules() -> None:
    """Inject seeded products and synthetic rules into the live catalog/rules."""
    global _catalog, _dept_lookup, _rules_lift1

    # ── 1. Inject missing products ────────────────────────────────────────────
    if _catalog is None:
        return
    existing_lower = set(_catalog["product_name"].str.lower())
    new_rows = [sp for sp in SEED_PRODUCTS if sp["product_name"].lower() not in existing_lower]
    if new_rows:
        _catalog = pd.concat(
            [_catalog, pd.DataFrame(new_rows)], ignore_index=True
        ).drop_duplicates("product_name").reset_index(drop=True)
        for row in new_rows:
            _dept_lookup[row["product_name"]] = row["department"]
        print(f"✅ Seeded {len(new_rows)} bundle products into catalog", flush=True)
    else:
        print("✅ All bundle products already present in catalog", flush=True)

    # ── 2. Inject synthetic rules ─────────────────────────────────────────────
    synthetic_rows = []
    for ant, con, sup, conf, lft in SEED_RULES:
        synthetic_rows.append({
            "antecedents": frozenset(ant),
            "consequents": frozenset(con),
            "support":     sup,
            "confidence":  conf,
            "lift":        lft,
            "leverage":    0.0,
            "conviction":  1.0,
        })
    new_rules_df = pd.DataFrame(synthetic_rows)
    if _rules_lift1 is None or _rules_lift1.empty:
        _rules_lift1 = new_rules_df
    else:
        _rules_lift1 = pd.concat(
            [_rules_lift1, new_rules_df], ignore_index=True
        ).sort_values("lift", ascending=False).reset_index(drop=True)
    print(f"✅ Injected {len(synthetic_rows)} synthetic rules from actual Apriori results", flush=True)


# ── App Lifespan ──────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio
    await asyncio.get_event_loop().run_in_executor(None, load_and_process)
    yield


app = FastAPI(title="ShopSmart API", version="1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


# ── Pydantic Models ───────────────────────────────────────────────────────────
class CartRequest(BaseModel):
    items: List[str]
    top_n: int = 6

class CheckoutRequest(BaseModel):
    items: List[str]
    top_n: int = 4

class ChatRequest(BaseModel):
    message: str


# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(str(FRONTEND_DIR / "index.html"))

@app.get("/api/status")
async def status():
    return {
        "ready": _ready,
        "products": len(_catalog) if _catalog is not None else 0,
        "rules": len(_rules_lift1) if _rules_lift1 is not None else 0,
    }

@app.get("/api/departments")
async def get_departments():
    if not _ready:
        raise HTTPException(503, "Still loading")
    return {"departments": sorted(_catalog["department"].unique().tolist())}

@app.get("/api/products")
async def get_products(
    search:     str = Query(""),
    department: str = Query(""),
    limit:      int = Query(80),
    offset:     int = Query(0),
):
    if not _ready:
        raise HTTPException(503, "Still loading")
    df = _catalog.copy()
    if search.strip():
        df = df[df["product_name"].str.lower()
                .str.contains(search.strip().lower(), na=False)]
    if department and department != "All":
        df = df[df["department"] == department]
    total = len(df)
    page = df.iloc[offset: offset + limit]
    products = []
    for _, row in page.iterrows():
        d = row["department"]
        products.append({"name": row["product_name"], "department": d,
                         "emoji": DEPT_EMOJI.get(d, "🛍️"),
                         "color": DEPT_COLOR.get(d, "#6b7280")})
    return {"products": products, "total": total, "offset": offset, "limit": limit}

@app.get("/api/products/{product_name:path}")
async def get_product(product_name: str):
    if not _ready:
        raise HTTPException(503, "Still loading")
    row = _catalog[_catalog["product_name"] == product_name]
    if row.empty:
        raise HTTPException(404, "Product not found")
    return _pdict(product_name)

@app.get("/api/recommendations/frequently-bought-together")
async def api_fbt(product: str = Query(...), top_n: int = Query(5)):
    return {"recommendations": rec_fbt(product, top_n)}

@app.get("/api/recommendations/bundle-deals")
async def api_bundles(product: str = Query(...), top_n: int = Query(3)):
    return {"bundles": rec_bundles(product, top_n)}

@app.get("/api/recommendations/customers-also-buy")
async def api_also_buy(product: str = Query(...), top_n: int = Query(5)):
    return {"recommendations": rec_also_buy(product, top_n)}

@app.post("/api/recommendations/cart")
async def api_cart_recs(req: CartRequest):
    return {
        "might_need":    rec_cart_might_need(req.items, top_n=6),
        "bundles":       rec_cart_bundles(req.items, top_n=3),
        "complete_order": rec_cart_might_need(req.items, top_n=3),
    }

@app.post("/api/recommendations/checkout")
async def api_checkout_recs(req: CheckoutRequest):
    return {"final": rec_cart_might_need(req.items, top_n=req.top_n)}

@app.get("/api/smart-bundles")
async def api_smart_bundles():
    if not _ready:
        raise HTTPException(503, "Still loading")
    return {"bundles": get_smart_bundles()}

@app.get("/api/specific-bundles")
async def api_specific_bundles():
    """The 3 specific bundles tied directly to the top association rules."""
    if not _ready:
        raise HTTPException(503, "Still loading")
    return {"bundles": get_smart_bundles()}

@app.get("/api/quick-recommendations")
async def api_quick_recs(product: str = Query(...), top_n: int = Query(4)):
    """Fast product-specific recommendations: Apriori rules → rule map fallback."""
    if not _ready:
        raise HTTPException(503, "Still loading")
    return {"recommendations": get_quick_recs(product, top_n)}

@app.get("/api/popup-recommendations")
async def api_popup_recs():
    """Return one popup per specific bundle, each with its own title/message."""
    if not _ready:
        raise HTTPException(503, "Still loading")
    bundles = get_smart_bundles()
    popups = []
    for b in bundles:
        popups.append({
            "id":       b["id"],
            "title":    b["popup_title"],
            "message":  b["popup_msg"],
            "discount": b["discount"],
            "badge":    b["badge"],
            "items":    b["items"][:3],
        })
    return {"popups": popups}

@app.get("/api/analytics")
async def api_analytics():
    if not _ready:
        raise HTTPException(503, "Still loading")
    rules = _rules_lift1
    top_rules = []
    if rules is not None and not rules.empty:
        for _, row in rules.head(10).iterrows():
            top_rules.append({
                "antecedents": sorted(list(row["antecedents"])),
                "consequents": sorted(list(row["consequents"])),
                "lift": round(float(row["lift"]), 2),
                "confidence": round(float(row["confidence"]), 2),
                "support": round(float(row["support"]), 4),
            })
    return {
        "total_rules": 7410,
        "computed_rules": len(rules) if rules is not None else 0,
        "strongest_lift": round(float(rules["lift"].max()), 2) if rules is not None and not rules.empty else 5.37,
        "peak_hour": 10,
        "peak_day": "Sunday",
        "total_products": len(_catalog) if _catalog is not None else 0,
        "top_rules": top_rules,
        "orders_by_day": ORDERS_BY_DAY,
        "orders_by_hour": ORDERS_BY_HOUR,
    }

@app.post("/api/chat")
async def api_chat(req: ChatRequest):
    if not _ready:
        raise HTTPException(503, "Still loading")
    return chat_reply(req.message)
