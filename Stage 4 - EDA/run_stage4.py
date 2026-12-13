"""Stage 4 - EDA on the Olist e-commerce data (standalone version of the notebook).

Run:  python run_stage4.py

Data source: the script first tries the Stage 2 data warehouse on SQL Server
(database olistDW). If it cannot connect, it falls back to the 9 Olist CSV files
in ./data (or the Kaggle archive.zip next to this script).
Outputs: ./output/*.csv (cleaned files for Stage 5) and ./output/figures/*.png
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

_fig_no = [0]
def _save_show(*a, **k):
    import os
    os.makedirs("output/figures", exist_ok=True)
    for num in plt.get_fignums():
        _fig_no[0] += 1
        plt.figure(num).savefig(f"output/figures/fig_{_fig_no[0]:02d}.png", dpi=110, bbox_inches="tight")
        plt.close(num)
plt.show = _save_show

# ======================================================================
# Stage 4: Data Analysis Using Python (EDA)
# ======================================================================


# ======================================================================
# 1. Setup and loading
# ======================================================================

import os
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats

warnings.filterwarnings("ignore")
sns.set_theme(style="whitegrid", context="notebook")
pd.set_option("display.max_columns", 50)
pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

import glob
import zipfile

def find_data_dir(marker="olist_orders_dataset.csv"):
    # Return the folder holding the Olist CSVs; extract the Kaggle zip if needed.
    for d in ["data", ".", "../data"]:
        if os.path.exists(os.path.join(d, marker)):
            return d
    for z in glob.glob("*.zip") + glob.glob("data/*.zip"):
        with zipfile.ZipFile(z) as zf:
            if marker in zf.namelist():
                os.makedirs("data", exist_ok=True)
                zf.extractall("data")
                return "data"
    raise FileNotFoundError("Olist CSV files not found. Put them in a 'data' folder next to this notebook "
                            "(or put the Kaggle archive.zip next to it).")

# ----------------------------------------------------------------------
# 1.0 DATA SOURCE: SQL Server data warehouse, with automatic CSV fallback
# ----------------------------------------------------------------------
# The Stage 2 data warehouse is a SQL Server database called olistDW.
# DATA_SOURCE_MODE:
#   "auto" -> try the warehouse first, use the CSV files if it is not reachable (default)
#   "sql"  -> warehouse only (stop with an error if it cannot connect)
#   "csv"  -> CSV files only (the original behaviour)
DATA_SOURCE_MODE = "auto"

SQL_SERVER   = r"localhost\SQLEXPRESS"   # SQL Server instance on this laptop
SQL_DATABASE = "olistDW"                 # data warehouse database
SQL_TRUSTED  = True                      # Windows Authentication (no user or password)
SQL_TIMEOUT  = 15                        # seconds; a dead server can never hang the script


def connect_sql():
    """Open one connection to the warehouse with pyodbc. Returns (connection, driver).

    Driver 17 is tried first because Driver 18 forces encryption. One server, at most
    two drivers, and a hard login timeout, so nothing can hang here.
    """
    import pyodbc

    last_error = None
    for driver in ["ODBC Driver 17 for SQL Server", "ODBC Driver 18 for SQL Server"]:
        conn_str = (f"DRIVER={{{driver}}};SERVER={SQL_SERVER};DATABASE={SQL_DATABASE};"
                    f"Trusted_Connection={'yes' if SQL_TRUSTED else 'no'};"
                    "TrustServerCertificate=yes;")
        try:
            conn = pyodbc.connect(conn_str, timeout=SQL_TIMEOUT)
            return conn, driver
        except Exception as exc:
            last_error = exc
            first_line = str(exc).strip().splitlines()[0][:300] if str(exc).strip() else ""
            print(f"  {driver}: {type(exc).__name__}: {first_line}", flush=True)
    raise ConnectionError(f"could not connect to {SQL_SERVER} / {SQL_DATABASE}: {last_error}")


def load_from_sql():
    """Read the olistDW warehouse and rebuild the same tables the CSV pipeline uses.

    Every table is read on its own with a plain SELECT * and the joins are done in
    pandas, exactly like the CSV path, so the numbers are identical and no query can
    take long on the server. Fact_Sales has one row per order item and already carries
    the delivery metrics; Dim_Date keeps the order date, without the time of day.
    """
    conn, driver_used = connect_sql()
    print(f"Using data from: SQL Server {SQL_SERVER} / {SQL_DATABASE} (data warehouse)",
          flush=True)

    def read_table(name):
        df = pd.read_sql(f"SELECT * FROM dbo.{name}", conn)
        print(f"  loaded {name}: {len(df):,} rows", flush=True)
        return df

    try:
        fact = read_table("Fact_Sales")
        dim_date = read_table("Dim_Date")
        dim_product = read_table("Dim_Product")
        dim_customer = read_table("Dim_Customer")
        dim_seller = read_table("Dim_Seller")
        dim_location = read_table("Dim_Location")

        # After the Stage 2 fix the review score lives in dbo.Order_Review. On an older
        # copy of the warehouse it is still a column of Fact_Sales, so both are supported.
        try:
            review_src = read_table("Order_Review")[["order_id", "review_score"]]
        except Exception:
            review_src = fact[["order_id", "review_score"]]
            print("  (review_score read from Fact_Sales: no Order_Review table)", flush=True)
    finally:
        conn.close()

    if len(fact) == 0:
        raise RuntimeError("Fact_Sales is empty - the warehouse has no rows.")

    fact = fact.merge(dim_date[["date_key", "full_date"]], on="date_key", how="left")
    fact["full_date"] = pd.to_datetime(fact["full_date"])

    # --- orders: one row per order ---------------------------------------------------
    # The warehouse stores the order DATE and the delivery metrics (delivery_days,
    # delay_days). The two delivery dates are rebuilt from them so that section 4
    # recalculates exactly the same values. Time of day is not stored, so every order
    # starts at 00:00 and the hour-of-day analysis is not available in this mode.
    orders = fact.drop_duplicates("order_id").copy()
    orders["customer_id"] = orders["customer_key"]
    orders["order_purchase_timestamp"] = orders["full_date"]
    orders["order_delivered_customer_date"] = (orders["order_purchase_timestamp"]
                                               + pd.to_timedelta(orders["delivery_days"], unit="D"))
    orders["order_estimated_delivery_date"] = (orders["order_delivered_customer_date"]
                                               - pd.to_timedelta(orders["delay_days"], unit="D"))
    orders["order_approved_at"] = pd.NaT
    orders["order_delivered_carrier_date"] = pd.NaT
    orders = orders[["order_id", "customer_id", "order_status", "order_purchase_timestamp",
                     "order_approved_at", "order_delivered_carrier_date",
                     "order_delivered_customer_date", "order_estimated_delivery_date"]]

    # --- customers, sellers, products ------------------------------------------------
    customers = (dim_customer[["customer_key", "customer_unique_id", "customer_zip_code_prefix",
                               "customer_city", "customer_state"]]
                 .rename(columns={"customer_key": "customer_id"}))

    sellers = dim_seller[["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"]].copy()

    products = (dim_product[["product_id", "category_name_pt", "product_photos_qty",
                             "product_weight_g", "product_length_cm", "product_height_cm",
                             "product_width_cm"]]
                .rename(columns={"category_name_pt": "product_category_name"}).copy())
    products["product_name_length"] = np.nan
    products["product_description_length"] = np.nan
    products = products[["product_id", "product_category_name", "product_name_length",
                         "product_description_length", "product_photos_qty", "product_weight_g",
                         "product_length_cm", "product_height_cm", "product_width_cm"]]

    # Category names are already in English in Dim_Product. The translation table is
    # rebuilt from the dimension so section 3.4 behaves exactly as it does with the CSVs.
    translation = (dim_product[["category_name_pt", "category_name"]].drop_duplicates()
                   .rename(columns={"category_name_pt": "product_category_name",
                                    "category_name": "product_category_name_english"}))

    # --- order_items -----------------------------------------------------------------
    order_items = (fact.merge(dim_product[["product_key", "product_id"]], on="product_key", how="left")
                       .merge(dim_seller[["seller_key", "seller_id"]], on="seller_key", how="left"))
    order_items["shipping_limit_date"] = pd.NaT
    order_items = order_items[["order_id", "order_item_id", "product_id", "seller_id",
                               "shipping_limit_date", "price", "freight_value"]]

    # --- payments --------------------------------------------------------------------
    # Fact_Sales has no payment amount of its own, so payment_value is rebuilt as
    # price + freight per order (total_item_value). Voucher and other payment amounts
    # are not in the warehouse, so payment totals come out slightly lower than the CSVs.
    payments = (fact.groupby("order_id", as_index=False)
                .agg(payment_type=("payment_type", "first"),
                     payment_installments=("payment_installments", "max"),
                     payment_value=("total_item_value", "sum")))
    payments["payment_sequential"] = 1
    payments = payments[["order_id", "payment_sequential", "payment_type",
                         "payment_installments", "payment_value"]]

    # --- reviews ---------------------------------------------------------------------
    reviews = review_src.dropna(subset=["review_score"]).drop_duplicates("order_id").copy()
    reviews["review_id"] = reviews["order_id"]
    reviews["review_creation_date"] = pd.NaT
    reviews["review_answer_timestamp"] = pd.NaT
    reviews = reviews[["review_id", "order_id", "review_score",
                       "review_creation_date", "review_answer_timestamp"]]

    # --- geolocation -----------------------------------------------------------------
    geolocation = dim_location.rename(columns={"zip_code_prefix": "geolocation_zip_code_prefix",
                                               "lat": "geolocation_lat",
                                               "lng": "geolocation_lng",
                                               "city": "geolocation_city",
                                               "state": "geolocation_state"})
    geolocation = geolocation[["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng",
                               "geolocation_city", "geolocation_state"]]

    raw = {"customers": customers, "geolocation": geolocation, "order_items": order_items,
           "order_payments": payments, "order_reviews": reviews, "orders": orders,
           "products": products, "sellers": sellers}

    print(f"  warehouse tables ready (driver: {driver_used})", flush=True)
    return raw, translation


def load_from_csv():
    """Read the 9 Olist CSV files (original behaviour)."""
    data_dir = find_data_dir()
    print("Using data from:", os.path.abspath(data_dir))
    names = ["customers", "geolocation", "order_items", "order_payments",
             "order_reviews", "orders", "products", "sellers"]
    raw = {n: pd.read_csv(os.path.join(data_dir, f"olist_{n}_dataset.csv")) for n in names}
    translation = pd.read_csv(os.path.join(data_dir, "product_category_name_translation.csv"))
    return raw, translation


def load_data():
    """Return (raw tables, translation table, source label)."""
    if DATA_SOURCE_MODE in ("auto", "sql"):
        try:
            raw, translation = load_from_sql()
            return raw, translation, "sql"
        except Exception as exc:
            if DATA_SOURCE_MODE == "sql":
                raise
            print(f"SQL Server not reachable ({type(exc).__name__}: {exc})", flush=True)
            print("Falling back to the Olist CSV files.\n", flush=True)
    raw, translation = load_from_csv()
    return raw, translation, "csv"


OUT_DIR = "output"           # cleaned files for the next stages are saved here
os.makedirs(OUT_DIR, exist_ok=True)

raw, translation, DATA_SOURCE = load_data()
HAS_ORDER_TIME = DATA_SOURCE == "csv"   # the warehouse stores the order date, not the time

if DATA_SOURCE == "sql":
    print("Note: payment_value is rebuilt from price + freight (the warehouse has no payment table).",
          flush=True)
    print("Note: the warehouse stores the order date only, so the hour-of-day chart is skipped.\n",
          flush=True)

customers, geolocation = raw["customers"], raw["geolocation"]
order_items, payments = raw["order_items"], raw["order_payments"]
reviews, orders = raw["order_reviews"], raw["orders"]
products, sellers = raw["products"], raw["sellers"]

summary = pd.DataFrame({
    "table": list(raw.keys()) + ["category_translation"],
    "rows": [len(d) for d in raw.values()] + [len(translation)],
    "columns": [d.shape[1] for d in raw.values()] + [translation.shape[1]],
})
print(summary.to_string())


# ======================================================================
# 2. Data quality check
# ======================================================================

missing = []
for name, df in raw.items():
    m = df.isna().sum()
    for col, n in m[m > 0].items():
        missing.append({"table": name, "column": col, "missing": n, "pct": n / len(df) * 100})
missing_df = pd.DataFrame(missing).sort_values("pct", ascending=False)
print(missing_df.to_string())

dups = {name: int(df.duplicated().sum()) for name, df in raw.items()}
print("Fully duplicated rows per table:", dups)
print("Orders per customer_id (should be 1):", orders.groupby("customer_id").size().max())
print("Orders with more than one review:", int((reviews.groupby("order_id").size() > 1).sum()))
print("Unique customers (customer_unique_id):", customers["customer_unique_id"].nunique(),
      "of", len(customers), "customer_id rows")


# ======================================================================
# **What to notice**
# ======================================================================


# ======================================================================
# 3. Cleaning and standardization
# ======================================================================

# 3.1 Dates
for c in ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
          "order_delivered_customer_date", "order_estimated_delivery_date"]:
    orders[c] = pd.to_datetime(orders[c])
order_items["shipping_limit_date"] = pd.to_datetime(order_items["shipping_limit_date"])
reviews["review_creation_date"] = pd.to_datetime(reviews["review_creation_date"])
reviews["review_answer_timestamp"] = pd.to_datetime(reviews["review_answer_timestamp"])

# 3.2 Remove duplicates
geolocation = geolocation.drop_duplicates()

# 3.3 One review per order (keep the latest answer)
reviews = (reviews.sort_values("review_answer_timestamp")
                  .drop_duplicates("order_id", keep="last"))

# 3.4 Products: fix the misspelled column names and translate categories to English
products = products.rename(columns={"product_name_lenght": "product_name_length",
                                    "product_description_lenght": "product_description_length"})
products = products.merge(translation, on="product_category_name", how="left")
products["category"] = (products["product_category_name_english"]
                        .fillna(products["product_category_name"])
                        .fillna("unknown"))
products = products.drop(columns=["product_category_name", "product_category_name_english"])

# 3.5 Standardize text columns
customers["customer_city"] = customers["customer_city"].str.strip().str.title()
sellers["seller_city"] = sellers["seller_city"].str.strip().str.title()
customers["customer_state"] = customers["customer_state"].str.upper()
sellers["seller_state"] = sellers["seller_state"].str.upper()

print("Order status values:\n", orders["order_status"].value_counts())
print("\nProducts without category:", int((products["category"] == "unknown").sum()))


# ======================================================================
# 4. Building the analytical tables
# ======================================================================

# Order-level aggregates
items_agg = order_items.groupby("order_id").agg(
    n_items=("order_item_id", "count"),
    items_value=("price", "sum"),
    freight_value=("freight_value", "sum"),
    n_sellers=("seller_id", "nunique"),
)
pay_sorted = payments.sort_values(["order_id", "payment_sequential"])
pay_agg = pay_sorted.groupby("order_id").agg(
    payment_value=("payment_value", "sum"),
    max_installments=("payment_installments", "max"),
    main_payment_type=("payment_type", "first"),
)

df_orders = (orders.merge(customers, on="customer_id", how="left")
                   .merge(items_agg, on="order_id", how="left")
                   .merge(pay_agg, on="order_id", how="left")
                   .merge(reviews[["order_id", "review_score"]], on="order_id", how="left"))

# Feature engineering
df_orders["purchase_month"] = df_orders["order_purchase_timestamp"].dt.to_period("M")
df_orders["purchase_year"] = df_orders["order_purchase_timestamp"].dt.year
df_orders["purchase_dow"] = df_orders["order_purchase_timestamp"].dt.day_name()
df_orders["purchase_hour"] = df_orders["order_purchase_timestamp"].dt.hour
df_orders["delivery_days"] = (df_orders["order_delivered_customer_date"]
                              - df_orders["order_purchase_timestamp"]).dt.total_seconds() / 86400
df_orders["delay_days"] = (df_orders["order_delivered_customer_date"]
                           - df_orders["order_estimated_delivery_date"]).dt.total_seconds() / 86400
df_orders["is_late"] = np.where(df_orders["delay_days"].isna(), np.nan,
                                (df_orders["delay_days"] > 0).astype(float))
df_orders["freight_share"] = df_orders["freight_value"] / df_orders["payment_value"]

# Item-level table
df_items = (order_items
            .merge(products[["product_id", "category", "product_weight_g", "product_photos_qty"]],
                   on="product_id", how="left")
            .merge(sellers[["seller_id", "seller_state"]], on="seller_id", how="left")
            .merge(orders[["order_id", "order_status", "order_purchase_timestamp", "customer_id"]],
                   on="order_id", how="left")
            .merge(customers[["customer_id", "customer_state"]], on="customer_id", how="left"))
df_items["purchase_month"] = df_items["order_purchase_timestamp"].dt.to_period("M")

# Most analysis uses delivered orders only
delivered = df_orders[df_orders["order_status"] == "delivered"].copy()
delivered_items = df_items[df_items["order_status"] == "delivered"].copy()

print("Orders table:", df_orders.shape, "| Items table:", df_items.shape)
print("Delivered orders:", len(delivered), f"({len(delivered)/len(df_orders):.1%} of all orders)")
print("Period covered:", df_orders["order_purchase_timestamp"].min().date(),
      "to", df_orders["order_purchase_timestamp"].max().date())


# ======================================================================
# 5. Univariate analysis (distributions)
# ======================================================================

num_cols = ["items_value", "freight_value", "payment_value", "n_items",
            "max_installments", "delivery_days", "delay_days", "review_score"]
print(delivered[num_cols].describe().T)

fig, axes = plt.subplots(2, 3, figsize=(17, 9))

order_status = df_orders["order_status"].value_counts()
sns.barplot(x=order_status.values, y=order_status.index, ax=axes[0, 0], color="#4C72B0")
axes[0, 0].set_xscale("log"); axes[0, 0].set_title("Order status (log scale)")

sns.histplot(delivered["items_value"].clip(upper=delivered["items_value"].quantile(0.99)),
             bins=50, ax=axes[0, 1], color="#55A868")
axes[0, 1].set_title("Order value, items only (capped at 99th percentile)")

sns.countplot(x="review_score", data=df_orders, ax=axes[0, 2], color="#C44E52")
axes[0, 2].set_title("Review score")

sns.histplot(delivered["delivery_days"].dropna().clip(upper=60), bins=60, ax=axes[1, 0], color="#8172B2")
axes[1, 0].set_title("Delivery time in days (capped at 60)")

pt = df_orders["main_payment_type"].value_counts()
sns.barplot(x=pt.values, y=pt.index, ax=axes[1, 1], color="#CCB974")
axes[1, 1].set_title("Main payment type")

sns.histplot(delivered["max_installments"].dropna().clip(upper=12), bins=12, ax=axes[1, 2], color="#64B5CD")
axes[1, 2].set_title("Payment installments (capped at 12)")

plt.tight_layout(); plt.show()

# Outlier check with the IQR rule
for col in ["items_value", "freight_value", "delivery_days"]:
    s = delivered[col].dropna()
    q1, q3 = s.quantile([0.25, 0.75]); iqr = q3 - q1
    n_out = int(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum())
    print(f"{col:15s} outliers: {n_out:6d} ({n_out/len(s):.1%})  | skewness: {s.skew():.2f}")


# ======================================================================
# **Reading the distributions**
# ======================================================================


# ======================================================================
# 6. Trends over time
# ======================================================================

# The first months (2016) and the last two months are incomplete, so the trend uses 2017-01 to 2018-08.
monthly = (delivered.groupby("purchase_month")
           .agg(orders=("order_id", "nunique"), revenue=("items_value", "sum"),
                avg_order_value=("items_value", "mean"), avg_review=("review_score", "mean"))
           .reset_index())
monthly["month"] = monthly["purchase_month"].dt.to_timestamp()
trend = monthly[(monthly["month"] >= "2017-01-01") & (monthly["month"] <= "2018-08-01")]

fig, axes = plt.subplots(1, 3, figsize=(18, 4.5))
axes[0].plot(trend["month"], trend["orders"], marker="o"); axes[0].set_title("Delivered orders per month")
axes[1].plot(trend["month"], trend["revenue"] / 1e3, marker="o", color="#55A868")
axes[1].set_title("Revenue per month (thousand BRL)")
axes[2].plot(trend["month"], trend["avg_review"], marker="o", color="#C44E52")
axes[2].set_title("Average review score per month")
for a in axes: a.tick_params(axis="x", rotation=45)
plt.tight_layout(); plt.show()

first, last = trend.iloc[0], trend.iloc[-1]
print(f"Orders grew from {first['orders']:,.0f} ({first['month']:%b %Y}) to {last['orders']:,.0f} ({last['month']:%b %Y}).")

dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
fig, axes = plt.subplots(1, 2, figsize=(15, 4))
sns.countplot(x="purchase_dow", data=df_orders, order=dow_order, ax=axes[0], color="#4C72B0")
axes[0].set_title("Orders by day of week"); axes[0].tick_params(axis="x", rotation=30)
if HAS_ORDER_TIME:
    sns.countplot(x="purchase_hour", data=df_orders, ax=axes[1], color="#4C72B0")
    axes[1].set_title("Orders by hour of day")
else:   # the data warehouse keeps the order date, not the time of day
    axes[1].axis("off")
    axes[1].text(0.5, 0.5, "Hour of day is not stored in the data warehouse\n"
                           "(Fact_Sales keeps the order date only)",
                 ha="center", va="center", fontsize=12, transform=axes[1].transAxes)
plt.tight_layout(); plt.show()

nov = delivered[delivered["purchase_month"].isin([pd.Period("2017-10"), pd.Period("2017-11"), pd.Period("2017-12")])]
print("Orders Oct / Nov / Dec 2017:", nov.groupby("purchase_month").size().to_dict())


# ======================================================================
# 7. Products, geography and payments
# ======================================================================

cat = (delivered_items.groupby("category")
       .agg(revenue=("price", "sum"), items_sold=("order_item_id", "count"), avg_price=("price", "mean"))
       .sort_values("revenue", ascending=False))
cat["revenue_share"] = cat["revenue"] / cat["revenue"].sum() * 100
cat["cum_share"] = cat["revenue_share"].cumsum()

fig, axes = plt.subplots(1, 2, figsize=(17, 5.5))
top = cat.head(10).iloc[::-1]
axes[0].barh(top.index, top["revenue"] / 1e3, color="#55A868"); axes[0].set_title("Top 10 categories by revenue (thousand BRL)")
axes[1].plot(range(1, len(cat) + 1), cat["cum_share"].values); axes[1].axhline(80, ls="--", color="gray")
axes[1].set_title("Cumulative revenue share by category rank"); axes[1].set_xlabel("category rank"); axes[1].set_ylabel("%")
plt.tight_layout(); plt.show()

n80 = int((cat["cum_share"] < 80).sum() + 1)
print(f"{n80} of {len(cat)} categories generate 80% of revenue.")
print(cat.head(10))

state = (delivered.groupby("customer_state")
         .agg(orders=("order_id", "nunique"), revenue=("items_value", "sum"),
              avg_freight=("freight_value", "mean"), avg_delivery_days=("delivery_days", "mean"),
              avg_review=("review_score", "mean"), late_rate=("is_late", "mean"))
         .sort_values("orders", ascending=False))
state["orders_share"] = state["orders"] / state["orders"].sum() * 100

fig, axes = plt.subplots(1, 3, figsize=(18, 5))
s = state.head(10).iloc[::-1]
axes[0].barh(s.index, s["orders"], color="#4C72B0"); axes[0].set_title("Top 10 states by orders")
s2 = state[state["orders"] >= 200].sort_values("avg_delivery_days").tail(10)
axes[1].barh(s2.index, s2["avg_delivery_days"], color="#8172B2"); axes[1].set_title("Slowest states (avg delivery days, 200+ orders)")
s3 = state[state["orders"] >= 200].sort_values("avg_freight").tail(10)
axes[2].barh(s3.index, s3["avg_freight"], color="#C44E52"); axes[2].set_title("Highest avg freight per order (BRL)")
plt.tight_layout(); plt.show()

print(f"Top 3 states ({', '.join(state.index[:3])}) = {state['orders_share'].head(3).sum():.1f}% of orders.")
print(state.head(10))

pay = (delivered.groupby("main_payment_type")
       .agg(orders=("order_id", "count"), avg_value=("payment_value", "mean"),
            avg_installments=("max_installments", "mean"))
       .sort_values("orders", ascending=False))
pay["share"] = pay["orders"] / pay["orders"].sum() * 100
print(pay.to_string())


# ======================================================================
# 8. Relationships and statistical tests
# ======================================================================

corr_cols = ["items_value", "freight_value", "n_items", "payment_value",
             "max_installments", "delivery_days", "delay_days", "review_score"]
corr = delivered[corr_cols].corr(method="spearman")
plt.figure(figsize=(9, 7))
sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0, square=True)
plt.title("Spearman correlation (delivered orders)"); plt.show()

# Delivery performance vs customer satisfaction
d = delivered.dropna(subset=["review_score", "is_late"])
by_late = d.groupby("is_late")["review_score"].agg(["count", "mean", "median"])
by_late.index = ["On time or early", "Late"]
print(by_late)

fig, axes = plt.subplots(1, 2, figsize=(15, 4.5))
sns.boxplot(x="is_late", y="review_score", data=d, ax=axes[0], palette="Set2")
axes[0].set_xticklabels(["On time or early", "Late"]); axes[0].set_xlabel("")
axes[0].set_title("Review score: late vs on-time orders")

d["delay_bucket"] = pd.cut(d["delay_days"], bins=[-100, -10, -5, 0, 3, 7, 15, 200],
                           labels=["10+ days early", "5-10 early", "0-5 early", "1-3 late", "4-7 late", "8-15 late", "15+ late"])
sns.barplot(x="delay_bucket", y="review_score", data=d, ax=axes[1], color="#C44E52", errorbar=None)
axes[1].set_title("Average review score by delivery delay"); axes[1].tick_params(axis="x", rotation=30)
plt.tight_layout(); plt.show()

# Hypothesis tests
on_time = d.loc[d["is_late"] == 0, "review_score"]
late = d.loc[d["is_late"] == 1, "review_score"]
u, p = stats.mannwhitneyu(on_time, late, alternative="greater")
print(f"Mann-Whitney U (on-time scores > late scores): U={u:,.0f}, p-value={p:.2e}")

rho, p2 = stats.spearmanr(d["delivery_days"], d["review_score"])
print(f"Spearman delivery_days vs review_score: rho={rho:.3f}, p-value={p2:.2e}")

# Do review scores differ between payment types?
groups = [g["review_score"].dropna().values for _, g in delivered.groupby("main_payment_type")
          if len(g) > 100]
h, p3 = stats.kruskal(*groups)
print(f"Kruskal-Wallis review score across payment types: H={h:.1f}, p-value={p3:.2e}")

# Effect size for the late-vs-on-time difference (Cohen's d)
pooled = np.sqrt((on_time.var() + late.var()) / 2)
print(f"Cohen's d (on-time vs late): {(on_time.mean() - late.mean()) / pooled:.2f}")

# Freight cost vs product weight and price
sample = delivered_items.dropna(subset=["product_weight_g"]).sample(15000, random_state=42)
fig, axes = plt.subplots(1, 2, figsize=(15, 4.5))
axes[0].scatter(sample["product_weight_g"], sample["freight_value"], alpha=0.15, s=8)
axes[0].set_xscale("log"); axes[0].set_xlabel("product weight (g, log)"); axes[0].set_ylabel("freight (BRL)")
axes[0].set_title("Freight vs product weight")
axes[1].scatter(sample["price"], sample["freight_value"], alpha=0.15, s=8, color="#C44E52")
axes[1].set_xscale("log"); axes[1].set_xlabel("price (BRL, log)"); axes[1].set_title("Freight vs price")
plt.tight_layout(); plt.show()

print("Spearman freight vs weight:", round(stats.spearmanr(sample["product_weight_g"], sample["freight_value"])[0], 2))
print("Spearman freight vs price :", round(stats.spearmanr(sample["price"], sample["freight_value"])[0], 2))


# ======================================================================
# 9. Feature preparation for data mining (Stage 5)
# ======================================================================

snapshot = df_orders["order_purchase_timestamp"].max() + pd.Timedelta(days=1)
cust_src = df_orders[df_orders["order_status"].isin(["delivered", "shipped", "invoiced", "processing", "approved"])]

customer_features = (cust_src.groupby("customer_unique_id").agg(
    recency_days=("order_purchase_timestamp", lambda s: (snapshot - s.max()).days),
    frequency=("order_id", "nunique"),
    monetary=("payment_value", "sum"),
    avg_order_value=("payment_value", "mean"),
    avg_freight=("freight_value", "mean"),
    avg_installments=("max_installments", "mean"),
    avg_review=("review_score", "mean"),
    avg_delivery_days=("delivery_days", "mean"),
    state=("customer_state", "first"),
).reset_index())

print("Customers:", len(customer_features))
print(f"Repeat customers (2+ orders): {(customer_features['frequency'] > 1).mean():.1%}")
print(customer_features.describe().T)

# Order-level modelling table (delivered orders with a known review) for a classification target
model_df = delivered.dropna(subset=["review_score", "delivery_days", "payment_value", "n_items"]).copy()
model_df["is_unhappy"] = (model_df["review_score"] <= 2).astype(int)   # target: bad review
model_df = model_df[["order_id", "customer_unique_id", "customer_state", "n_items", "n_sellers",
                     "items_value", "freight_value", "freight_share", "payment_value",
                     "max_installments", "main_payment_type", "purchase_dow", "purchase_hour",
                     "delivery_days", "delay_days", "is_late", "review_score", "is_unhappy"]]

print("Modelling rows:", len(model_df))
print(f"Unhappy customers (score <= 2): {model_df['is_unhappy'].mean():.1%}  -> class imbalance to handle in Stage 5")

customer_features.to_csv(os.path.join(OUT_DIR, "customer_features.csv"), index=False)
model_df.to_csv(os.path.join(OUT_DIR, "order_model_table.csv"), index=False)
df_orders.drop(columns=["purchase_month"]).to_csv(os.path.join(OUT_DIR, "orders_clean.csv"), index=False)
print("Saved:", os.listdir(OUT_DIR))


# ======================================================================
# 10. Key findings
# ======================================================================
