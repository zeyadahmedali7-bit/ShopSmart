# ShopSmart — Complete Project Guide
### For Presentation & Coworker Onboarding

---

## Table of Contents
1. [Project Summary](#1-project-summary)
2. [Dataset](#2-dataset)
3. [File Map](#3-file-map)
4. [Notebook Walkthrough — final.ipynb](#4-notebook-walkthrough--finalipy)
   - [Phase 1 — Business Understanding](#phase-1--business-understanding)
   - [Phase 2 — Data Understanding](#phase-2--data-understanding)
   - [Phase 3 — Data Preparation](#phase-3--data-preparation)
   - [Phase 4 — Modeling](#phase-4--modeling)
   - [Phase 5 — Evaluation](#phase-5--evaluation)
   - [Phase 6 — Deployment](#phase-6--deployment)
   - [Bonus Extensions](#bonus-extensions)
5. [Backend — main.py (FastAPI)](#5-backend--mainpy-fastapi)
6. [Frontend — HTML/CSS/JS](#6-frontend--htmlcssjs)
7. [Streamlit Alternative — app.py](#7-streamlit-alternative--apppy)
8. [Key Numbers to Know for the Presentation](#8-key-numbers-to-know-for-the-presentation)

---

## 1. Project Summary

**ShopSmart** is an e-commerce grocery recommendation engine built as a Data Mining final project. It reimplements the methodology from the paper:

> *Hendra et al. (2023). "Smart Product Recommendations in the E-Commerce Website: Utilizing the Apriori Algorithm for Market Basket Analysis."*

The system answers the question: **"What should we recommend to a customer based on what they're already buying?"**

**Core technique:** Market Basket Analysis (MBA) using the **Apriori algorithm**. This finds association rules like:
> *"Customers who buy dry pasta + packaged cheese → also buy pasta sauce (5.37× more likely than chance)"*

These rules are then served through a live web app where users can add groceries to a cart and receive real-time recommendations.

**Framework used throughout:** [CRISP-DM](https://en.wikipedia.org/wiki/Cross-industry_standard_process_for_data_mining) (Cross-Industry Standard Process for Data Mining), a standard 6-phase methodology for data science projects.

---

## 2. Dataset

**Source:** [Instacart Market Basket Analysis](https://www.kaggle.com/datasets/yasserh/instacart-online-grocery-basket-analysis-dataset) — a real-world anonymised grocery dataset from Instacart.

| File | Rows | What it contains |
|------|------|------------------|
| `orders.csv` | ~3.4 million | One row per order: user ID, day of week, hour, days since prior order |
| `order_products__prior.csv` | ~32 million | One row per product per order: which product was in which order |
| `products.csv` | ~50,000 | Product names and their department/aisle IDs |
| `departments.csv` | 21 | Maps department_id → department name |
| `aisles.csv` | 134 | Maps aisle_id → aisle name (used in Phase 4) |

After merging all four files the combined dataset has **32,434,489 rows × 12 columns**.

---

## 3. File Map

```
dataminingfinalproject/
├── final.ipynb      ← Main notebook: all 6 CRISP-DM phases + 5 bonuses (88 cells)
├── trial.ipynb      ← Earlier exploratory work (ignore for presentation)
├── main.py          ← FastAPI backend + Apriori pipeline (production app)
├── app.py           ← Streamlit alternative UI (standalone)
├── frontend/
│   ├── index.html   ← Web UI shell
│   ├── app.js       ← All frontend logic (cart, recommendations, chat)
│   └── style.css    ← Styling
└── venv/            ← Python virtual environment
```

---

## 4. Notebook Walkthrough — final.ipynb

The notebook has **88 cells** organised into 6 CRISP-DM phases + 5 bonus sections.

---

### Phase 1 — Business Understanding
**Cells 0–1 (2 markdown cells)**

**Problem:** E-commerce platforms struggle to surface complementary products at the moment of purchase. Traditional methods (collaborative filtering, content-based) require either extensive user history or rich product metadata and suffer from the cold-start problem.

**Solution proposed:** Market Basket Analysis — mine co-purchase patterns from historical transaction data. No user profiles needed, just raw purchase logs.

**Business value framing:**
- Increased average order value (cross-selling)
- Improved user experience (relevant suggestions)
- Inventory co-location (put high-lift pairs near each other in the warehouse)
- Email personalisation (bundle promotions from a customer's last basket)

**Goal:** Discover rules of the form **{A} → {B}** with measurable support, confidence, and lift, then rank them to power a recommendation widget.

---

### Phase 2 — Data Understanding
**Cells 2–23**

#### Cell 4 — Install & Import Libraries
Programmatically installs all dependencies so the notebook is self-contained:
```
mlxtend, networkx, wordcloud, ipywidgets, kagglehub
```
Then imports everything: `pandas`, `numpy`, `matplotlib`, `seaborn`, `networkx`, `wordcloud`, `ipywidgets`, and all `mlxtend` functions.

#### Cell 6 — Load Raw CSVs
Tries `kagglehub.dataset_download(...)` first (auto-downloads and caches the dataset). Falls back to the current directory if kagglehub is unavailable.

**Output printed:**
```
Dataset found via kagglehub: ~/.cache/kagglehub/...
orders.csv        : 3,421,083 rows
order_products    : 32,434,489 rows
products.csv      :    49,688 rows
departments.csv   :        21 rows
```

#### Cell 8 — Merge to Reproduce Table 1
Performs three left joins to build the 12-column merged dataset that the paper calls **"Table 1"**:
1. `order_products__prior` + `orders` (on `order_id`)
2. result + `products` (on `product_id`)
3. result + `departments` (on `department_id`)

**Final columns:** order_id, user_id, order_number, order_dow, order_hour_of_day, days_since_prior_order, product_id, add_to_cart_order, reordered, department_id, department, product_name

**Output:** Shape 32,434,489 × 12

#### Cell 10 — Dataset Overview
Prints shape, data types, and null value counts.

**Key output:**
- Shape: **32,434,489 rows × 12 columns**
- Only `days_since_prior_order` has nulls (first orders have no prior)
- All other columns are complete

#### Cells 12–23 — EDA (6 Visualisations)

**Cell 13 — 2.5a Top 20 Most Ordered Products (horizontal bar chart)**
- Shows which items dominate by volume
- Top products: Banana, Bag of Organic Bananas, Organic Strawberries, Organic Baby Spinach
- These high-frequency items will naturally appear in many rules — important context for interpreting lift

**Cell 15 — 2.5b Orders by Day of Week (bar chart)**
- **Peak day: Sunday** (557,772 orders), Monday close behind (556,705)
- Wednesday–Thursday are the slowest days (~430k each)
- Business insight: schedule recommendation campaigns on Sunday/Monday

**Cell 17 — 2.5c Orders by Hour of Day (area line chart)**
- **Peak hour: 10:00** (157,502 orders)
- Activity ramps from 6am, peaks at 10am, gradually declines through the evening
- Near-zero orders between midnight and 5am
- Business insight: real-time push notifications most effective 9am–11am

**Cell 19 — 2.5d Reorder Rate (horizontal bar chart)**
- **Overall reorder rate: ~59%** — the majority of items are repurchases
- Highest reorder items: bananas, organic milk, organic yogurt (near 80–90%)
- High-reorder staples should be deprioritised in surprise-discovery recommendations

**Cell 21 — 2.5e Top Departments (pie + bar chart)**
- **Produce dominates** (25%+ of all items), followed by Dairy Eggs, Beverages, Snacks, Frozen
- Confirms that produce will feature heavily in association rules
- Bar chart shows all 21 departments for completeness

**Cell 23 — 2.5f Basket Size Distribution (histogram + box plot)**
- Mean basket: ~10 items per order; Median: 8 items
- Distribution is right-skewed — most orders are small but a tail of large orders exists
- This informs `min_support` selection: with ~10 items/basket, the same product pair can only co-occur if both are quite popular

---

### Phase 3 — Data Preparation
**Cells 24–42**

This phase transforms the raw 32M-row merged dataset into the specific format Apriori requires: a **list of lists**, where each inner list is one transaction.

#### Cell 26 — 3.1 Fill Missing Values
Strategy: numeric columns → replace nulls with **column median** (robust to outliers); categorical columns → replace with **column mode**.

**Output:** Only `days_since_prior_order` needed filling (first-time orders have no "days since prior"). All other columns were already complete.

#### Cell 28 — 3.2 Duplicate Removal
Checks for rows where the same product appears twice in the same order (data artefacts).

**Output:** No duplicates found in the merged dataset — dataset is already clean. This cell validates data integrity rather than cleaning.

#### Cell 30 — 3.3 Column Reduction
Drops all columns except `order_id` and `product_name` — the only two needed for Market Basket Analysis.

**Output:** Reduced from 12 columns → 2 columns. Shape becomes 32,434,489 × 2.

#### Cell 32 — 3.4 Aggregate Products per Order
Groups `df_reduced` by `order_id` and collects all `product_name` values into a Python list per order.

**Output example:**
```
order_id=2539329 → ['Bulgarian Yogurt', 'Organic 4% Milk Fat Whole Milk Cottage Cheese', ...]
Total unique baskets: 3,214,874
Average products per basket: 10.09
```

#### Cell 34 — 3.5 Sampling — Last 20,000 Multi-Item Transactions
The full ~3.2M orders are far too many to run Apriori on. We select the **last 20,000 unique order IDs** that contain at least 2 items.

*Why the last 20,000?* The paper used 5,000 (the last orders in the dataset). This project expands to 20,000 for better rule coverage while keeping compute time manageable.

**Output:**
```
Transactions        : 20,000
Total items         : 211,460
Average basket size : 10.57
```

#### Cell 36 — 3.6 Confirm List-of-Lists Format
Verifies the format is correct for `mlxtend`.

**Output:**
```
Unique products: 21,757
Sample: ['Organic European Style Sweet Unsalted Butter', 'Half & Half', ...]
```

#### Cell 38 — 3.7 Noise / Rare Product Analysis
Identifies products appearing in fewer than 2 transactions. These can't form reliable rules.

**Output:** Reports count and percentage of rare products. They are flagged but NOT removed — Apriori's `min_support` threshold handles this implicitly.

#### Cell 40 — 3.8 Feature Engineering — Basket Size
Derives `basket_size` (items per order) as an engineered feature. Not directly fed into Apriori, but used to calibrate the `min_support` threshold.

**Output:**
```
Mean basket size   : 10.57 products/order
Median basket size : 9 products/order
Max basket size    : varies (~100+)
```

#### Cell 42 — 3.9 One-Hot Transaction Encoding (Product-Level)
Converts the list-of-lists into a **binary matrix** using `mlxtend.TransactionEncoder`.

**Output:**
```
Encoded matrix shape   : (20,000, 21,757)
Transactions (rows)    : 20,000
Unique products (cols) : 21,757
Matrix density         : 0.0486%  ← VERY sparse
```

> **Important:** This product-level matrix is so sparse (0.05% dense) that no product pairs occur frequently enough to meet any reasonable `min_support`. This motivates the aisle-level aggregation in Phase 4.

---

### Phase 4 — Modeling
**Cells 43–55**

#### Cell 44–45 — 4.1 Category-Based Transaction Preparation
**The key insight of this phase.** Instead of working with 21,757 individual product names, we map each product to one of **134 aisle categories** using `aisles.csv`.

For example:
- "Organic Baby Spinach" → `fresh vegetables`
- "Mozzarella Cheese" → `packaged cheese`
- "Penne Pasta" → `dry pasta`

A transaction now records **which aisles were visited**, not which exact products. This dramatically increases co-occurrence density.

**Fallback:** If `aisles.csv` is not found, falls back to the 21 department categories.

**Output:**
```
Aisles loaded  : 134 unique categories
Category-level transactions: 20,000
```

#### Cell 47 — 4.2 One-Hot Encoding (Aisle-Level)
Re-encodes the aisle-level transactions.

**Output:**
```
Encoded matrix shape    : (20,000, 134)   ← 134 columns vs 21,757 before
Matrix density          : 5.6989%         ← 117× denser than product-level
```
This density makes Apriori viable.

#### Cell 48–49 — 4.3 Frequent Itemset Mining — Apriori
Applies the Apriori algorithm with **adaptive min_support**: tries `[0.01, 0.007, 0.005, 0.003, 0.002]` in descending order, stopping at the first threshold that yields ≥ 10 multi-item itemsets.

**How Apriori works:**
1. Count all single-item frequencies
2. Keep only items meeting `min_support`
3. Generate candidate 2-item pairs from surviving items
4. Count pairs, keep only those meeting `min_support`
5. Repeat for 3-items, 4-items, etc.
6. The "anti-monotonicity" property prunes the search: if {A} is infrequent, no superset {A, B} can be frequent

**Output:**
```
min_support = 0.010  →  3,249 itemsets  (3,153 multi-item)  ← STOP here
```
The first threshold (0.01) already yields > 10 multi-item itemsets, so it is used.

**Final: 3,249 frequent itemsets found** (min support = 1% = at least 200 of 20,000 orders)

#### Cell 50–51 — 4.4 Association Rule Generation
Generates rules from the frequent itemsets with **adaptive min_confidence**: tries `[0.30, 0.25, 0.20, 0.15]`.

An association rule **A → B** has:
- **Support:** P(A ∪ B) — how often A and B appear together in all transactions
- **Confidence:** P(B | A) — given A is in the basket, how likely is B?
- **Lift:** P(B | A) / P(B) — how much more likely is B given A vs. by chance?

**Output:**
```
min_confidence = 0.30  →  7,746 rules  ← STOP here
```

**7,746 rules generated** at confidence ≥ 30%.

#### Cell 52–53 — 4.5 Rule Quality Filtering
Removes rules that are statistically trivial. Two conditions must both be true:
- `lift > 1.2` — association is at least 20% stronger than chance
- `confidence > 0.20` — at least 20% predictive strength

**Output:**
```
Rules before filter : 7,746
Rules after filter  : 7,410  (96% pass — rules are already strong)
```

**Top rules after filtering (sorted by lift descending):**
| # | Antecedent | Consequent | Lift | Confidence |
|---|-----------|------------|------|------------|
| 0 | dry pasta + packaged cheese | pasta sauce | **5.37** | 0.35 |
| 1 | pasta sauce + packaged cheese | dry pasta | **4.97** | 0.37 |
| 2 | packaged vegetables fruits + dry pasta | pasta sauce | ~4.5 | ~0.34 |
| 10 | fresh vegetables + spices | fresh herbs | **3.36** | ~0.32 |
| 14 | yogurt + bread + packaged veg | fresh veg + milk + fruits | **3.24** | ~0.31 |

#### Cell 55 — 4.6 Modeling Results Summary
Complete summary table of the modeling phase:

| Metric | Value |
|--------|-------|
| Transactions analysed | 20,000 |
| Item space (aisle columns) | 134 |
| Matrix density | 5.6989% |
| Frequent itemsets — total | 3,249 |
| Frequent itemsets — multi-item | 3,153 |
| Association rules (post-filter) | **7,410** |
| min_support used | 0.01 |
| min_confidence used | 0.30 |
| Support range | 0.0100 – 0.3316 |
| Confidence range | 0.30 – 0.945 |
| Lift range | 1.2 – **5.37** |

---

### Phase 5 — Evaluation
**Cells 56–69**

#### Cell 58 — 5.1 Full Rules Table
Displays all 7,410 rules sorted by lift with all metrics: support, confidence, lift, leverage, conviction.

#### Cell 60 — 5.2 Filter Lift > 1
Confirms that **100% of the 7,410 rules have lift > 1** (all rules are statistically meaningful). This is because the quality filter in 4.5 already applied `lift > 1.2`.

#### Cell 62 — 5.3 Comparison with Paper's Table 9
The notebook compares results with Hendra et al. (2023):
- Paper used 5,000 transactions; this project used 20,000 — 4× more data
- Paper found fewer rules; this project found 7,410
- Top rules are consistent: pasta products dominate the highest-lift rules in both

#### Cells 63–69 — 5.4 Visualisations (4 plots)

**5.4a — Scatter: Support vs Confidence, coloured by Lift**
- Each point is one rule
- Shows the trade-off: high-confidence rules often have lower support (rarer combos)
- Rules in the top-right corner are the most useful (high support AND confidence)

**5.4b — Top 15 Rules by Lift (horizontal bar chart)**
- Visually ranks the strongest associations
- Pasta cluster (dry pasta / pasta sauce / packaged cheese) clearly dominates the top slots
- Rule label format: `{antecedent} → {consequent}`

**5.4c — Item Co-occurrence Heatmap**
- Matrix of top items that appear in rules
- Cell colour = maximum lift between that pair
- Dark clusters reveal which aisles form natural "shopping groups"

**5.4d — Network Graph of Association Rules (directed graph)**
- Nodes = aisles; Edges = rules (A → B)
- Edge thickness and colour reflect lift
- Shows pasta / fresh produce as two dense hubs in the rule network

---

### Phase 6 — Deployment
**Cells 70–72**

#### Cell 70 — 6.1 Real-World Applications
Documents how the discovered rules can be used in production:
- **"Frequently bought together" widgets** on product detail pages
- **Cart recommendations** — suggest consequents when an antecedent is added
- **Email promotions** — design bundle offers from a customer's last basket
- **Inventory co-location** — adjacent warehouse bins for high-lift pairs

#### Cell 70 (continued) — 6.2 Limitations
1. **Static rules** — mined offline; don't adapt to trends or new products
2. **Popularity bias** — niche products rarely reach `min_support`
3. **Binary encoding** — quantity ignored (10 bananas = 1 banana)
4. **No personalisation** — same rules for all users

#### Cell 72 — 6.4 Recommendation Function
Python function `recommend_products(product_name, rules_df, top_n=5)`:
- Searches all rules where `product_name` is in the antecedent
- Falls back to a case-insensitive substring match if no exact match found
- Returns a ranked table sorted by lift

**Demo output:**
```
Recommendations for: 'dry pasta'
  rank | recommended_product      | support | confidence | lift
  1    | pasta sauce              | 0.0109  | 0.3499     | 5.3710
  2    | fresh vegetables         | 0.0122  | 0.3284     | 3.0267
  3    | fresh fruits             | 0.0122  | 0.3284     | 3.0267
  4    | packaged cheese          | 0.0122  | 0.3284     | 3.0267
  5    | packaged vegetables fru. | 0.0122  | 0.3181     | 2.6948
```

---

### Bonus Extensions

#### Bonus 1 — Apriori vs FP-Growth (Cells 73–74)
Side-by-side comparison of the two main frequent itemset algorithms:

| Metric | Apriori | FP-Growth |
|--------|---------|-----------|
| Runtime (s) | **24.18** | 107.68 |
| Frequent Itemsets | 3,249 | 3,249 (identical) |
| Association Rules | 7,746 | 7,746 (identical) |

**Key takeaway:** Both algorithms produce **exactly the same rules** — only the runtime differs. Apriori is actually faster here because the aisle-level matrix (134 items, 5.7% density) is small enough that FP-Growth's tree-building overhead dominates. FP-Growth wins on very large, dense datasets.

#### Bonus 2 — Hyperparameter Tuning (Cells 75–76)
Systematic sweep over 25 combinations: `min_support ∈ [0.02, 0.03, 0.05, 0.07, 0.10]` × `min_confidence ∈ [0.20, 0.30, 0.40, 0.50, 0.60]`

**Best combination:** `min_support=0.02, min_confidence=0.20` → **2,520 rules with lift > 1**

Displayed as a heatmap: rows = support values, columns = confidence values, colour = rule count. Shows the classic trade-off: lower thresholds → more rules, but also more noise.

**Why we used support=0.01:** The sweep confirms 0.01 produces the most rules (7,410 after filtering), which maximises recommendation coverage.

#### Bonus 3 — Extra Visualisations (Cells 77–83)
Three additional plots:

**3a — Word Cloud of Frequent Products**
Font size ∝ purchase frequency across all 20,000 transactions. Visually dominant items: bananas, organic strawberries, organic baby spinach, organic avocado. Good for presentation impact.

**3b — Parallel Coordinates Plot**
Each rule drawn as a line crossing three normalised axes: support → confidence → lift. Lines ascending left to right = rules with consistent strength across all three metrics. Reveals the "elite" rules that score high on everything.

**3c — Product Pair Co-occurrence Heatmap**
Raw co-occurrence counts (not lift-adjusted) for the top 10 most co-purchased pairs. Shows the absolute frequency of shopping together vs. the lift-based statistical significance.

#### Bonus 4 — Interactive Widget (Cells 84–85)
An `ipywidgets` dropdown + slider that lets anyone explore recommendations without writing code:
- **Dropdown:** select any product that appears as an antecedent in the rules
- **Slider:** choose top_n (1–10)
- **Output:** live-updating recommendation table in the notebook

Works in JupyterLab or classic Jupyter Notebook. The dropdown is populated from actual rule antecedents so every selection returns results.

#### Bonus 5 — Ethical Considerations (Cell 86)
Four key ethical areas examined:
1. **Data Privacy** — MBA uses aggregated transactions, no PII. But production systems risk re-identification via loyalty card cross-reference.
2. **Algorithmic Fairness** — Popular items are over-recommended. Niche dietary needs (halal, kosher, allergy-specific) may be invisible below `min_support`.
3. **Consumer Manipulation** — Upsell rules can exploit compulsive buying. Bundles with deep discounts may nudge unhealthy consumption.
4. **Transparency** — Rules are interpretable (unlike neural recommenders) but users are rarely informed that recommendations are data-driven.

---

## 5. Backend — main.py (FastAPI)

The production application is a **FastAPI server** that re-runs the Apriori pipeline on startup and exposes REST endpoints for the frontend.

### Startup Pipeline (runs once, in a background thread)
1. Loads the 4 CSVs from `DATA_PATH`
2. Merges them (same as notebook Cell 8)
3. Builds baskets from the last **5,000** multi-item orders (slightly fewer than notebook for speed)
4. Runs Apriori with adaptive support (same adaptive logic as notebook)
5. Generates rules, filters to `lift > 1`
6. Builds a product catalog of the top 100 most-purchased items
7. Seeds the catalog with named products from the actual top rules (pasta, cheese, etc.)
8. Sets `_ready = True`

**Startup log (printed to terminal):**
```
📦 Loading CSVs…
⚙️  Running Apriori…
   support=0.05  →  N itemsets
✅ Ready — 100 products, N rules (lift>1)
```

### Recommendation Functions (5 types)
| Function | Description |
|----------|-------------|
| `rec_fbt(product, top_n)` | Frequently Bought Together — rules where product is in antecedent, ranked by lift |
| `rec_bundles(product, top_n)` | Bundle Deals — full itemsets containing the product, ranked by lift |
| `rec_also_buy(product, top_n)` | Customers Also Buy — same as FBT but filtered to confidence > 50% |
| `rec_cart_might_need(items, top_n)` | Cart-level — aggregates rules for all cart items, returns highest-lift non-cart items |
| `rec_cart_bundles(items, top_n)` | Bundle completion — finds bundles overlapping the cart, shows what's missing |

### API Endpoints
| Method | Path | What it returns |
|--------|------|-----------------|
| `GET` | `/` | Serves `frontend/index.html` |
| `GET` | `/api/status` | `{ready, products, rules}` — used by frontend loading screen |
| `GET` | `/api/departments` | List of department names |
| `GET` | `/api/products` | Paginated product catalog (supports `search`, `department`, `limit`, `offset`) |
| `GET` | `/api/products/{name}` | Single product with department, emoji, color |
| `GET` | `/api/recommendations/frequently-bought-together?product=X` | FBT recommendations |
| `GET` | `/api/recommendations/bundle-deals?product=X` | Bundle deals |
| `GET` | `/api/recommendations/customers-also-buy?product=X` | Also-buy recs |
| `POST` | `/api/recommendations/cart` | Cart recs: `{items: [...]}` → `{might_need, bundles, complete_order}` |
| `POST` | `/api/recommendations/checkout` | Final checkout suggestions |
| `GET` | `/api/smart-bundles` | The 3 specific bundles (Italian dinner, healthy, breakfast) |
| `GET` | `/api/quick-recommendations?product=X` | Fast recs: Apriori rules with rule-map fallback |
| `GET` | `/api/popup-recommendations` | Bundle popup data (title, discount, items) |
| `GET` | `/api/analytics` | Stats: total rules, strongest lift, peak hour, peak day, orders by day/hour |
| `POST` | `/api/chat` | Simple chatbot: returns recommendations based on keyword in message |

### Hardcoded Business Data
The backend includes pre-computed data from the notebook's EDA, hardcoded for fast serving:
- `ORDERS_BY_DAY` — real counts from the Instacart dataset (e.g., Sunday: 557,772)
- `ORDERS_BY_HOUR` — real counts by hour (peak at 10:00 with 157,502 orders)
- `SPECIFIC_BUNDLES` — 3 bundles tied to the top association rules:
  - 🍝 Italian Dinner Bundle (dry pasta + pasta sauce + cheese, 15% discount, Lift 5.37)
  - 🥗 Fresh Healthy Bundle (fresh vegetables + fruits + herbs, 12% discount, Lift 3.36)
  - 🌅 Breakfast Essentials Bundle (milk + bread + yogurt, 10% discount, Lift 3.24)

---

## 6. Frontend — HTML/CSS/JS

A single-page web app served at `http://localhost:8000`.

### Loading Screen
On first load the frontend polls `/api/status` every 2 seconds. While `ready: false`, it shows a loading card with an animated progress bar and the message "Apriori algorithm warming up · please wait". Once the server returns `ready: true` the loading screen fades out and the main app appears.

### Main App Sections
1. **Header** — ShopSmart logo, cart badge with item count
2. **Product Browsing** — Grid of product cards fetched from `/api/products`. Each card shows department emoji, department badge, product name, and an "Add to Cart" button.
3. **Search + Filter** — Live search box and department dropdown that filter the product grid in real time.
4. **Cart Sidebar** — Tracks selected items. Updates live as products are added/removed.
5. **Recommendations Panel** — Appears when items are in the cart. Shows "You might also need" items from `/api/recommendations/cart`.
6. **Bundle Deals** — Three promoted bundles from `/api/smart-bundles` with discount percentages and "Add Bundle" buttons.
7. **Analytics Section** — Charts for orders by day and by hour (using the data from `/api/analytics`).
8. **Chat Widget** — Simple text input that sends a message to `/api/chat` and displays product recommendations.

### Department Colour Coding
Each department has a unique colour (e.g., produce = green `#22c55e`, dairy = blue `#3b82f6`) applied to product cards and badges for visual organisation.

---

## 7. Streamlit Alternative — app.py

A fully self-contained Streamlit version of the app. Runs the same Apriori pipeline internally but renders entirely in a Streamlit layout instead of using the FastAPI + HTML frontend.

Run with:
```bash
streamlit run app.py
```

It includes the same recommendation logic, department colours, and product catalog. Useful for quick demos without needing to set up the full FastAPI stack.

---

## 8. Key Numbers to Know for the Presentation

| Fact | Value |
|------|-------|
| Dataset size | 32.4 million rows, ~3.4 million orders |
| Unique products | ~49,700 |
| Unique customers | ~200,000 |
| Transactions used for mining | 20,000 (notebook) / 5,000 (app) |
| Aisle categories used | 134 |
| Matrix density (product-level) | 0.05% (too sparse for Apriori) |
| Matrix density (aisle-level) | 5.70% (workable) |
| Frequent itemsets found | 3,249 |
| Association rules generated | 7,746 (before filter), 7,410 (after) |
| Strongest rule | dry pasta + packaged cheese → pasta sauce, **Lift = 5.37** |
| Peak shopping day | Sunday (557,772 orders) |
| Peak shopping hour | 10:00 AM (157,502 orders) |
| Overall reorder rate | ~59% |
| FP-Growth runtime vs Apriori | 107s vs 24s (same results) |
| Best hyperparameter combo | support=0.02, confidence=0.20 → 2,520 lift>1 rules |
| App startup time | ~1–2 minutes (Apriori pipeline) |
| Recommendation types | 5 (FBT, bundles, also-buy, cart, checkout) |

---

*This document covers every phase of `final.ipynb` (88 cells), the full FastAPI backend (`main.py`), the web frontend, and the Streamlit UI. Use Sections 4 and 8 as the core of your presentation.*
