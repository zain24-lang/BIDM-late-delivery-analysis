"""Olist E-Commerce BI Dashboard (Stage 6A) - Streamlit + Plotly.
Run:  pip install -r requirements.txt  &&  streamlit run app.py
Reads the star-schema CSV exports of olistDW from ./data
"""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Olist BI Dashboard", page_icon="📊", layout="wide")

APP_DIR = Path(__file__).resolve().parent


def resolve_data_dirs():
    """Find the warehouse exports and the Stage 5 results.

    In the GitHub repo the app lives in dashboard/ and the CSVs sit in the stage
    folders, so walk up from this file until both are found. A standalone copy
    that ships its own data/ folder (the old zip) still works.
    """
    for base in [APP_DIR] + list(APP_DIR.parents)[:3]:
        stage2 = base / "Stage 2 - Data Warehouse" / "clean_dw"
        stage5 = base / "Stage 5 - Data Mining"
        if (stage2 / "Fact_Sales.csv").is_file() and (stage5 / "customer_clusters_kmeans.csv").is_file():
            return stage2, stage5
    local = APP_DIR / "data"
    if (local / "Fact_Sales.csv").is_file():
        return local, local
    return (APP_DIR / "Stage 2 - Data Warehouse" / "clean_dw", APP_DIR / "Stage 5 - Data Mining")


DATA_WAREHOUSE, STAGE5_DIR = resolve_data_dirs()

if not (DATA_WAREHOUSE / "Fact_Sales.csv").is_file():
    st.error(
        "Could not find the data files. The app expects "
        "`Stage 2 - Data Warehouse/clean_dw/Fact_Sales.csv` and the Stage 5 CSVs "
        "in `Stage 5 - Data Mining/`, either next to this file or one or two folders above it."
    )
    st.stop()


# ----------------------------------------------------------------- data
@st.cache_data(show_spinner="Loading data warehouse...")
def load_data() -> pd.DataFrame:
    fact = pd.read_csv(DATA_WAREHOUSE / "Fact_Sales.csv")
    date = pd.read_csv(DATA_WAREHOUSE / "Dim_Date.csv", parse_dates=["full_date"])
    prod = pd.read_csv(DATA_WAREHOUSE / "Dim_Product.csv", usecols=["product_key", "product_id", "category_name"])
    cust = pd.read_csv(DATA_WAREHOUSE / "Dim_Customer.csv", usecols=["customer_key", "customer_unique_id", "customer_state"])
    sell = pd.read_csv(DATA_WAREHOUSE / "Dim_Seller.csv", usecols=["seller_key", "seller_state"])

    df = (
        fact.merge(date[["date_key", "full_date", "year", "quarter_label"]], on="date_key", how="left")
        .merge(prod, on="product_key", how="left")
        .merge(cust, on="customer_key", how="left")
        .merge(sell, on="seller_key", how="left")
    )
    df["category_name"] = df["category_name"].fillna("unknown")
    df["month"] = df["full_date"].dt.to_period("M").dt.to_timestamp()
    df["year"] = df["year"].astype(str)
    return df


df = load_data()

# -------------------------------------------------------------- sidebar
st.sidebar.title("🔎 Filters")
years = sorted(df["year"].unique())
sel_years = st.sidebar.multiselect("Year", years, default=years)
quarters = ["Q1", "Q2", "Q3", "Q4"]
sel_q = st.sidebar.multiselect("Quarter", quarters, default=quarters)
cats = sorted(df["category_name"].unique())
sel_cats = st.sidebar.multiselect("Product category", cats, placeholder="All categories")
states = sorted(df["customer_state"].dropna().unique())
sel_states = st.sidebar.multiselect("Customer state", states, placeholder="All states")
delivered_only = st.sidebar.toggle(
    "Completed (delivered) orders only", value=False,
    help="Off by default so the headline numbers match the project report (98,666 orders, "
         "R$ 13,591,644 revenue). Switch it on to see delivered orders only.",
)

f = df[df["year"].isin(sel_years) & df["quarter_label"].isin(sel_q)]
if sel_cats:
    f = f[f["category_name"].isin(sel_cats)]
if sel_states:
    f = f[f["customer_state"].isin(sel_states)]
if delivered_only:
    f = f[f["is_delivered"] == 1]

st.title("📊 Olist E-Commerce Performance Dashboard")
st.caption("Source: olistDW star schema (Fact_Sales + 4 dimensions: Date, Product, Customer, Seller). "
           "Currency: BRL. Revenue = item price.")
if f.empty:
    st.warning("No data for the selected filters.")
    st.stop()

# ----------------------------------------------------------------- KPIs
scope = "delivered" if delivered_only else "all orders"
orders = f["order_id"].nunique()
customers = f["customer_unique_id"].nunique()
revenue = f["price"].sum()
aov = revenue / orders
qty = int(f["quantity"].sum())
freq = orders / customers
clv = aov * freq  # simple historical CLV = AOV x purchase frequency
per_cust = f.groupby("customer_unique_id")["order_id"].nunique()
retention = (per_cust > 1).mean()

# Monthly trend. A month with fewer than 50 orders is an incomplete/stub month
# (2016-09 has 3 orders, 2016-12 and 2018-09 have 1 each) and would distort both
# the trend and the growth figure, so those months are left out.
mcount = f.groupby("month", as_index=False).agg(revenue=("price", "sum"),
                                                orders=("order_id", "nunique"))
monthly = mcount[mcount["orders"] >= 50].copy()
if len(monthly) < 2:
    monthly = mcount.copy()
monthly["growth_pct"] = monthly["revenue"].pct_change() * 100
last_growth = monthly["growth_pct"].iloc[-1] if len(monthly) > 1 else None
growth_month = monthly["month"].iloc[-1] if len(monthly) > 1 else None
prev_month = monthly["month"].iloc[-2] if len(monthly) > 1 else None
growth_help = (f"{growth_month:%b %Y} vs {prev_month:%b %Y}. Complete months only: months with "
               "fewer than 50 orders are excluded.") if last_growth is not None else \
    "Needs at least two complete months in the selected range."

st.markdown(
    f"**Showing: {scope}.** " + (
        f"Delivered orders only ({orders:,} orders)." if delivered_only
        else f"Every order in the warehouse ({orders:,} orders), matching the project report.")
)
r1 = st.columns(5)
r1[0].metric("Total Revenue", f"R$ {revenue:,.0f}")
r1[1].metric("Total Orders", f"{orders:,}")
r1[2].metric("Total Customers", f"{customers:,}")
r1[3].metric("Avg Order Value", f"R$ {aov:,.2f}")
r1[4].metric("Quantity Sold", f"{qty:,}")
r2 = st.columns(6)
r2[0].metric("Avg Delivery Days", f"{f.drop_duplicates('order_id')['delivery_days'].mean():.2f}",
             help="Mean delivery time in days")
late = f.drop_duplicates("order_id")["is_late"].dropna()
r2[1].metric("Late Delivery Rate", f"{late.mean():.2%}" if len(late) else "n/a",
             help="Share of orders delivered after the estimated date")
r2[2].metric("Monthly Revenue Growth", "n/a" if last_growth is None else f"{last_growth:+.1f}%",
             help=growth_help)
r2[3].metric("Purchase Frequency", f"{freq:.3f}")
r2[4].metric("Customer Lifetime Value", f"R$ {clv:,.2f}", help="AOV x purchase frequency")
r2[5].metric("Retention Rate", f"{retention:.2%}", help="Customers with more than one order")

st.divider()
tab_over, tab_prod, tab_cust, tab_del, tab_mine = st.tabs(
    ["📈 Overview", "📦 Products", "👥 Customers & Regions", "🚚 Delivery", "🧠 Data Mining (Stage 5)"]
)

# ------------------------------------------------------------- overview
with tab_over:
    c1, c2 = st.columns(2)
    fig = px.line(monthly, x="month", y="revenue", markers=True, title="Monthly Revenue",
                  labels={"month": "", "revenue": "Revenue (BRL)"})
    c1.plotly_chart(fig, width="stretch")
    g = monthly.dropna(subset=["growth_pct"])
    fig = px.bar(g, x="month", y="growth_pct", title="Month-over-Month Growth (%)",
                 labels={"month": "", "growth_pct": "%"}, color="growth_pct",
                 color_continuous_scale="RdYlGn", color_continuous_midpoint=0)
    fig.update_layout(coloraxis_showscale=False, bargap=0.25)
    c2.plotly_chart(fig, width="stretch")
    st.caption("Monthly trend and growth use complete months only: months with fewer than 50 orders "
               "(Sep 2016, Dec 2016, Sep 2018) are excluded.")

    c3, c4 = st.columns(2)
    pay = f.drop_duplicates("order_id").groupby("payment_type", as_index=False)["order_id"].count()
    pay = pay.sort_values("order_id", ascending=False)
    pay["pct"] = pay["order_id"] / pay["order_id"].sum() * 100
    fig_pay = px.pie(pay, names="payment_type", values="order_id", hole=0.45,
                     title="Orders by Payment Type")
    fig_pay.update_traces(text=[f"{p:.1f}%" if p >= 1 else "" for p in pay["pct"]],
                          textinfo="text", textposition="outside", sort=False)
    fig_pay.update_layout(legend_title_text="", margin=dict(t=50, b=20, l=70, r=20))
    c3.plotly_chart(fig_pay, width="stretch")
    qrev = f.groupby(["year", "quarter_label"], as_index=False)["price"].sum()
    c4.plotly_chart(px.bar(qrev, x="quarter_label", y="price", color="year", barmode="group",
                           title="Revenue by Quarter", labels={"price": "Revenue", "quarter_label": ""}),
                    width="stretch")

# ------------------------------------------------------------- products
with tab_prod:
    c1, c2 = st.columns(2)
    top_cat = f.groupby("category_name", as_index=False)["price"].sum().nlargest(10, "price").sort_values("price")
    c1.plotly_chart(px.bar(top_cat, x="price", y="category_name", orientation="h",
                           title="Top 10 Categories by Revenue", labels={"price": "Revenue", "category_name": ""}),
                    width="stretch")
    top_prod = (f.groupby(["product_id", "category_name"], as_index=False)
                .agg(units=("quantity", "sum"), revenue=("price", "sum")).nlargest(10, "units"))
    top_prod["product"] = top_prod["product_id"].str[:8] + " (" + top_prod["category_name"] + ")"
    c2.plotly_chart(px.bar(top_prod.sort_values("units"), x="units", y="product", orientation="h",
                           title="Top-Selling Products (units)", labels={"units": "Units sold", "product": ""}),
                    width="stretch")
    tree = f.groupby("category_name", as_index=False)["price"].sum().nlargest(20, "price")
    st.plotly_chart(px.treemap(tree, path=["category_name"], values="price",
                               title="Revenue Share - Top 20 Categories"), width="stretch")

# ------------------------------------------------------------ customers
with tab_cust:
    c1, c2 = st.columns(2)
    st_rev = f.groupby("customer_state", as_index=False).agg(revenue=("price", "sum"),
                                                             customers=("customer_unique_id", "nunique"))
    c1.plotly_chart(px.bar(st_rev.sort_values("revenue", ascending=False).head(15), x="customer_state",
                           y="revenue", title="Revenue by Customer State (Top 15)",
                           labels={"customer_state": "", "revenue": "Revenue"}), width="stretch")
    ord_dist = per_cust.clip(upper=5).value_counts().sort_index().reset_index()
    ord_dist.columns = ["orders_per_customer", "customers"]
    ord_dist["label"] = ord_dist["orders_per_customer"].map(
        lambda n: "5+ orders" if n >= 5 else ("1 order" if n == 1 else f"{int(n)} orders"))
    ord_dist["share"] = ord_dist["customers"] / ord_dist["customers"].sum()
    fig_od = px.bar(ord_dist, x="customers", y="label", orientation="h",
                    title="Customers by Number of Orders (repeat-buyer gap)",
                    text=[f"{c:,} ({s*100:.1f}%)" if s >= 0.001 else f"{c:,} ({s*100:.2f}%)"
                          for c, s in zip(ord_dist["customers"], ord_dist["share"])])
    fig_od.update_traces(textposition="outside", cliponaxis=False)
    fig_od.update_xaxes(type="log", title="Customers (log scale)", range=[0, 6.1])
    fig_od.update_yaxes(title="")
    c2.plotly_chart(fig_od, width="stretch")
    st.subheader("Top States - Detail")
    st.dataframe(st_rev.sort_values("revenue", ascending=False).style.format(
        {"revenue": "R$ {:,.0f}", "customers": "{:,}"}), width="stretch", hide_index=True)

# ------------------------------------------------------------- delivery
with tab_del:
    o = f.drop_duplicates("order_id")
    c1, c2 = st.columns(2)
    late_state = (o.dropna(subset=["is_late"]).groupby("customer_state", as_index=False)
                  .agg(late_rate=("is_late", "mean"), orders=("order_id", "count")))
    late_state = late_state[late_state["orders"] >= 30].sort_values("late_rate", ascending=False).head(15)
    late_state["late_rate"] *= 100
    c1.plotly_chart(px.bar(late_state, x="customer_state", y="late_rate",
                           title="Late Delivery Rate by State (%, states with 30+ orders)",
                           labels={"customer_state": "", "late_rate": "% late"}), width="stretch")
    rv = o.dropna(subset=["review_score", "is_late"]).copy()
    rv["Delivery"] = rv["is_late"].map({0.0: "On time / early", 1.0: "Late"})
    rv = rv.groupby("Delivery", as_index=False)["review_score"].mean()
    c2.plotly_chart(px.bar(rv, x="Delivery", y="review_score", text_auto=".2f",
                           title="Average Review Score: Late vs On-time",
                           labels={"review_score": "Avg review (1-5)"}), width="stretch")
    dd = o.dropna(subset=["delivery_days"])
    dd = dd[dd["delivery_days"] <= 60]
    st.plotly_chart(px.histogram(dd, x="delivery_days", nbins=40, title="Delivery Time Distribution (days)"),
                    width="stretch")

# --------------------------------------------------------------- mining
# Stage 5 outputs (K-Means, Decision Tree, Association rules) - read as exported by the Stage 5 notebook.
SEG_NAMES = {0: "Cluster 0 - Standard one-time buyers", 1: "Cluster 1 - High-spend, unhappy",
             2: "Cluster 2 - Repeat buyers"}


@st.cache_data
def load_stage5():
    d = {k: pd.read_csv(STAGE5_DIR / f"{k}.csv") for k in [
        "customer_clusters_kmeans", "kmeans_k_evaluation", "association_rules_category",
        "association_item_support", "late_delivery_feature_importance", "decision_tree_test_predictions"]}
    d["eval"] = json.loads((STAGE5_DIR / "classification_evaluation.json").read_text())
    # The association headline numbers live in association_summary.json in some exports and
    # inside stage5_final_summary.json in others; fall back to deriving them from the CSVs.
    assoc = None
    if (STAGE5_DIR / "association_summary.json").is_file():
        assoc = json.loads((STAGE5_DIR / "association_summary.json").read_text())
    elif (STAGE5_DIR / "stage5_final_summary.json").is_file():
        assoc = json.loads((STAGE5_DIR / "stage5_final_summary.json").read_text()).get("association_summary")
    if not assoc:
        support = d["association_item_support"]
        cats_per_order = df.groupby("order_id")["category_name"].nunique()
        assoc = {
            "transaction_count": int(round(support["orders_containing_category"].iloc[0] / support["support"].iloc[0])),
            "unique_categories": int(len(support)),
            "rules_generated": int(len(d["association_rules_category"])),
            "share_orders_with_2plus_categories": float((cats_per_order >= 2).mean()),
        }
    d["assoc"] = assoc
    return d


with tab_mine:
    s5 = load_stage5()
    st.info("Stage 5 results are shown as exported by the Stage 5 notebook. Only the **customer state** filter "
            "applies to the segments; year / category filters and the delivered-only toggle do not apply here.")
    m1, m2, m3 = st.tabs(["Customer Segments (K-Means)", "Late-Delivery Model (Decision Tree)",
                          "Category Associations"])

    # ---- K-Means
    with m1:
        cl = s5["customer_clusters_kmeans"]
        if sel_states:
            cl = cl[cl["state"].isin(sel_states)]
        cl = cl.assign(segment=cl["cluster"].map(SEG_NAMES))
        prof = cl.groupby("segment").agg(customers=("customer_unique_id", "count"), avg_recency_days=("recency_days", "mean"),
                                         avg_frequency=("frequency", "mean"), avg_monetary=("monetary", "mean"),
                                         avg_review=("avg_review", "mean"), avg_delivery_days=("avg_delivery_days", "mean")
                                         ).round(2).reset_index()
        ke = s5["kmeans_k_evaluation"]
        a, b, c = st.columns(3)
        a.metric("Selected k", "3")
        b.metric("Silhouette (k=3, sample)", f"{ke.loc[ke['k'] == 3, 'silhouette_sample'].iloc[0]:.3f}")
        c.metric("Customers clustered", f"{len(cl):,}")
        c1, c2 = st.columns(2)
        c1.plotly_chart(px.pie(prof, names="segment", values="customers", hole=0.4,
                               title="Customers by Segment"), width="stretch")
        c2.plotly_chart(px.line(ke, x="k", y="silhouette_sample", markers=True,
                                title="Choosing k - Silhouette Score"), width="stretch")
        c3, c4 = st.columns(2)
        c3.plotly_chart(px.bar(prof, x="segment", y="avg_monetary", text_auto=".0f",
                               title="Average Spend per Customer (BRL)", labels={"segment": ""}), width="stretch")
        melt = prof.melt(id_vars="segment", value_vars=["avg_review", "avg_delivery_days"])
        c4.plotly_chart(px.bar(melt, x="variable", y="value", color="segment", barmode="group", text_auto=".1f",
                               title="Review Score and Delivery Days by Segment", labels={"variable": ""}),
                        width="stretch")
        st.subheader("Segment profile")
        st.dataframe(prof, width="stretch", hide_index=True)
        st.caption("Segment names are descriptive labels based on the cluster profile; Stage 5 calls them Cluster 0/1/2. "
                   "Moderate separation (silhouette ~0.35): segments are descriptive.")

    # ---- Decision tree
    with m2:
        ev = s5["eval"]
        k1 = st.columns(5)
        k1[0].metric("Accuracy", f"{ev['accuracy']:.1%}")
        k1[1].metric("Precision (late)", f"{ev['precision_late']:.1%}")
        k1[2].metric("Recall (late)", f"{ev['recall_late']:.1%}")
        k1[3].metric("F1 (late)", f"{ev['f1_late']:.1%}")
        k1[4].metric("ROC-AUC", f"{ev['roc_auc']:.3f}")
        c1, c2 = st.columns(2)
        cm = ev["confusion_matrix_labels_0_1"]
        c1.plotly_chart(px.imshow(cm, text_auto=True, color_continuous_scale="Blues",
                                  x=["Pred: on time", "Pred: late"], y=["Actual: on time", "Actual: late"],
                                  title=f"Confusion Matrix (test set, {ev['test_rows']:,} orders)"), width="stretch")
        fi = s5["late_delivery_feature_importance"].nlargest(10, "importance").sort_values("importance")
        fi["feature"] = fi["feature"].str.replace("cat__", "", regex=False).str.replace("num__", "", regex=False)
        c2.plotly_chart(px.bar(fi, x="importance", y="feature", orientation="h",
                               title="Top 10 Feature Importances", labels={"feature": ""}), width="stretch")
        pr = s5["decision_tree_test_predictions"].copy()
        pr["actual"] = pr["actual_is_late"].map({0: "On time", 1: "Late"})
        st.plotly_chart(px.histogram(pr, x="late_probability", color="actual", nbins=30, barmode="overlay",
                                     opacity=0.65, title="Predicted Late Probability by Actual Outcome"),
                        width="stretch")
        st.caption(f"Decision Tree (max_depth={ev['best_max_depth']}, min_samples_leaf={ev['best_min_samples_leaf']}, "
                   f"threshold={ev['threshold']}). Leakage columns (delivery_days, review_score...) were excluded.")

    # ---- Association rules
    with m3:
        asum = s5["assoc"]
        k1 = st.columns(4)
        k1[0].metric("Orders analysed", f"{asum['transaction_count']:,}")
        k1[1].metric("Categories", asum["unique_categories"])
        k1[2].metric("Rules generated", asum["rules_generated"])
        k1[3].metric("Orders with 2+ categories", f"{asum['share_orders_with_2plus_categories']:.2%}")
        rules = s5["association_rules_category"]
        min_orders = st.slider("Minimum orders containing the pair", int(rules["pair_orders"].min()),
                               int(rules["pair_orders"].max()), 10)
        rr = rules[rules["pair_orders"] >= min_orders].sort_values("lift", ascending=False)
        c1, c2 = st.columns(2)
        top = rr.head(10).copy()
        top["rule"] = top["antecedent"] + " -> " + top["consequent"]
        c1.plotly_chart(px.bar(top.sort_values("lift"), x="lift", y="rule", orientation="h",
                               title="Top Rules by Lift", labels={"rule": ""}), width="stretch")
        sup = s5["association_item_support"].nlargest(10, "support").sort_values("support")
        c2.plotly_chart(px.bar(sup, x="support", y="category", orientation="h",
                               title="Top 10 Categories by Support", labels={"category": ""}), width="stretch")
        st.dataframe(rr.style.format({"support": "{:.5f}", "confidence": "{:.3f}", "lift": "{:.2f}"}),
                     width="stretch", hide_index=True)
