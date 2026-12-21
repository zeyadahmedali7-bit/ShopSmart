# 🛍️ ShopSmart: E-Commerce Recommendation Engine

A grocery recommendation system powered by **Market Basket Analysis (Apriori Algorithm)** applied to the Instacart dataset. The project includes a FastAPI backend, a vanilla JS/HTML frontend, and a Streamlit alternative UI. A Jupyter notebook (`final.ipynb`) documents the full data mining workflow.

---

## Project Structure

```
dataminingfinalproject/
├── main.py          # FastAPI backend (primary app)
├── app.py           # Streamlit alternative UI
├── final.ipynb      # Data mining notebook (EDA + Apriori analysis)
└── frontend/
    ├── index.html   # Web UI
    ├── app.js       # Frontend logic
    └── style.css    # Styles
```

---

## Requirements

### Python dependencies

```bash
pip install fastapi uvicorn pandas mlxtend pydantic streamlit
```

### Dataset

The app requires the **Instacart Online Grocery Basket Analysis** dataset from Kaggle. The easiest way to download it is via `kagglehub`:

```bash
pip install kagglehub
python -c "import kagglehub; kagglehub.dataset_download('yasserh/instacart-online-grocery-basket-analysis-dataset')"
```

This downloads the dataset to `~/.cache/kagglehub/datasets/yasserh/instacart-online-grocery-basket-analysis-dataset/versions/1/`.

The app expects these CSV files inside that directory:
- `orders.csv`
- `order_products__prior.csv`
- `products.csv`
- `departments.csv`

> **Note:** If your dataset is somewhere else, set the `DATA_PATH` environment variable, e.g. `DATA_PATH=/path/to/instacart uvicorn main:app`.

---

## Running the App

### Option 1 — FastAPI + Web UI (recommended)

```bash
uvicorn main:app --reload --port 8000
```

Then open [http://localhost:8000](http://localhost:8000) in your browser.

On startup the server runs the full Apriori pipeline (~1–2 minutes depending on hardware). The loading screen in the UI will disappear once the model is ready.

### Option 2 — Streamlit UI

```bash
streamlit run app.py
```

Then open the URL printed in the terminal (typically [http://localhost:8501](http://localhost:8501)).

### Option 3 — Jupyter Notebook

Open `final.ipynb` to explore the full data mining workflow (EDA, preprocessing, Apriori mining, association rule analysis):

```bash
jupyter notebook final.ipynb
```

---

## API Endpoints (FastAPI)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Serves the web UI |
| `GET` | `/api/products` | List available products in the catalog |
| `POST` | `/api/recommend` | Get recommendations for a cart (body: `{"items": [...], "top_n": 6}`) |
| `GET` | `/api/stats` | Association rule statistics |
| `POST` | `/api/chat` | Simple chat interface |

---

## How It Works

1. **Data Loading** — merges `orders`, `order_products`, `products`, and `departments` CSVs.
2. **Transaction Extraction** — takes the last 5,000 multi-item orders to form the transaction matrix.
3. **Apriori Mining** — finds frequent itemsets (support tuned automatically from 5% down to 0.5%).
4. **Association Rules** — generates rules filtered to `lift > 1` (confidence threshold tuned from 40% down to 10%).
5. **Recommendations** — given a cart, returns consequents of matching antecedents ranked by lift.

---

## License

[MIT](LICENSE)
