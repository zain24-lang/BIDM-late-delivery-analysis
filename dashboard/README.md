# Olist dashboard - Stage 6 (Streamlit)

The Python dashboard for the BIDM project. It reads the warehouse exports that are already in
this repository, so nothing is duplicated here:

- `Stage 2 - Data Warehouse/clean_dw/` - `Fact_Sales.csv`, `Dim_Date.csv`, `Dim_Product.csv`,
  `Dim_Customer.csv`, `Dim_Seller.csv`
- `Stage 5 - Data Mining/` - the K-Means, decision-tree and association-rule outputs

The app looks for those folders by walking up from its own location, so it works wherever the
repository is cloned. Nothing is hard-coded to a Windows path and there is no database
connection.

## Files

| File | Purpose |
| --- | --- |
| `app.py` | the dashboard (five tabs, four filters) |
| `requirements.txt` | the three packages the app needs, pinned |

## Run it locally

From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r dashboard/requirements.txt
streamlit run dashboard/app.py
```

It opens at http://localhost:8501.

## Deploy on Streamlit Community Cloud

1. Go to https://share.streamlit.io and sign in with the GitHub account that owns the repository.
2. Click **Create app** (top right), then **Yup, I have an app**.
3. Repository: `zain24-lang/BIDM-late-delivery-analysis`
   Branch: `main`
   Main file path: `dashboard/app.py`
4. (Optional) In **Advanced settings** pick the Python version. The default works; 3.11 also works.
5. Click **Deploy**. The first build takes a few minutes while the packages install.
6. When it finishes, copy the `*.streamlit.app` link. Open it once before the demo: the free tier
   puts the app to sleep when nobody visits, and the first load after that takes 30-60 seconds.

## What it shows

| Tab | Content |
| --- | --- |
| Overview | Headline KPIs, monthly revenue, month-over-month growth, orders by payment type, revenue by quarter |
| Products | Top 10 categories by revenue, top-selling products, revenue-share treemap |
| Customers & Regions | Revenue by customer state, customers by number of orders, state detail table |
| Delivery | Late-delivery rate by state, review score late vs on time, delivery-time distribution |
| Data Mining (Stage 5) | K-Means segments, decision tree for late delivery, category association rules |

Filters: year, quarter, product category, customer state, and a delivered-only toggle. The toggle
starts off, so the app opens on the figures quoted in the report: 98,666 orders, R$ 13,591,644
revenue, 6.77% late, 4.29 vs 2.27 review score, 12.09 average delivery days.

Months with fewer than 50 orders (Sep 2016, Dec 2016, Sep 2018) are treated as incomplete and left
out of the monthly trend and the growth figure.

## Notes

- Revenue means item price (freight excluded), in BRL.
- The Stage 5 tab shows the exported results as they are; only the customer-state filter applies.
- If the warehouse is rebuilt, re-export the CSVs into the same folders with the same column names.
