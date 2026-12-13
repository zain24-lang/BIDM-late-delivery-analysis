from pathlib import Path
from urllib.parse import quote_plus
import pandas as pd
import pyodbc
from sqlalchemy import create_engine, text, Integer, Float, String, Unicode, Date

# ==========================================
# 1. SETTINGS: Where the files & DB live
# ==========================================
DATA_DIR = Path("data_olist")
SERVER_NAME = r".\SQLEXPRESS01"
DATABASE_NAME = "olistDW"

installed_drivers = pyodbc.drivers()
if "ODBC Driver 17 for SQL Server" in installed_drivers:
    driver_name = "ODBC Driver 17 for SQL Server"
    extra_params = ""
elif "ODBC Driver 18 for SQL Server" in installed_drivers:
    driver_name = "ODBC Driver 18 for SQL Server"
    extra_params = "Encrypt=yes;TrustServerCertificate=yes;"
else:
    driver_name = "SQL Server"
    extra_params = ""

conn_str = (
    f"DRIVER={{{driver_name}}};"
    f"SERVER={SERVER_NAME};"
    f"DATABASE={DATABASE_NAME};"
    "Trusted_Connection=yes;"
    f"{extra_params}"
)
engine = create_engine(
    f"mssql+pyodbc:///?odbc_connect={quote_plus(conn_str)}",
    fast_executemany=True,
)

print(f"Using driver: {driver_name}")
print("Testing connection to SQL Server...")
with engine.connect() as conn:
    conn.execute(text("SELECT 1"))
print("Connected to olistDW successfully!")

# ==========================================
# 2. EXTRACT: Read raw CSVs
# ==========================================
print("\nReading CSV files from data_olist...")
orders = pd.read_csv(DATA_DIR / "orders.csv")
order_items = pd.read_csv(DATA_DIR / "order_items.csv")
customers = pd.read_csv(
    DATA_DIR / "customers.csv", dtype={"customer_zip_code_prefix": str}
)
products = pd.read_csv(DATA_DIR / "products.csv")
sellers = pd.read_csv(
    DATA_DIR / "sellers.csv", dtype={"seller_zip_code_prefix": str}
)
payments = pd.read_csv(DATA_DIR / "order_payments.csv")
reviews = pd.read_csv(DATA_DIR / "order_reviews.csv")
geo = pd.read_csv(
    DATA_DIR / "geolocation_zip.csv", dtype={"geolocation_zip_code_prefix": str}
)

customers["customer_zip_code_prefix"] = customers["customer_zip_code_prefix"].str.zfill(5)
sellers["seller_zip_code_prefix"] = sellers["seller_zip_code_prefix"].str.zfill(5)
geo["geolocation_zip_code_prefix"] = geo["geolocation_zip_code_prefix"].str.zfill(5)

orders["order_purchase_timestamp"] = pd.to_datetime(orders["order_purchase_timestamp"])
orders["order_date"] = orders["order_purchase_timestamp"].dt.normalize()

# ==========================================
# 3. TRANSFORM: Build Dimensions & Fact
# ==========================================
print("Building Dimension tables...")

# --- Dim_Date ---
min_date = orders["order_date"].min()
max_date = orders["order_date"].max()
all_dates = pd.date_range(start=min_date, end=max_date, freq="D")
dim_date = pd.DataFrame({"full_date": all_dates})
dim_date["date_key"] = dim_date["full_date"].dt.strftime("%Y%m%d").astype(int)
dim_date["year"] = dim_date["full_date"].dt.year
dim_date["quarter"] = dim_date["full_date"].dt.quarter
dim_date["quarter_label"] = "Q" + dim_date["quarter"].astype(str)
dim_date["month"] = dim_date["full_date"].dt.month
dim_date["month_name"] = dim_date["full_date"].dt.month_name()
dim_date["day"] = dim_date["full_date"].dt.day
dim_date["day_of_week"] = dim_date["full_date"].dt.day_name()
dim_date["is_weekend"] = (dim_date["full_date"].dt.dayofweek >= 5).astype(int)
dim_date["full_date"] = dim_date["full_date"].dt.date
dim_date = dim_date[
    [
        "date_key", "full_date", "year", "quarter", "quarter_label",
        "month", "month_name", "day", "day_of_week", "is_weekend",
    ]
]

# --- Dim_Product ---
dim_product = products.copy()
dim_product = dim_product.rename(
    columns={
        "product_category_name_english": "category_name",
        "product_category_name": "category_name_pt",
    }
)
dim_product["category_name"] = dim_product["category_name"].fillna("unknown")
dim_product["category_name_pt"] = dim_product["category_name_pt"].fillna("unknown")
dim_product = dim_product.sort_values("product_id").reset_index(drop=True)
dim_product.insert(0, "product_key", range(1, len(dim_product) + 1))
dim_product = dim_product[
    [
        "product_key", "product_id", "category_name", "category_name_pt",
        "product_photos_qty", "product_weight_g", "product_length_cm",
        "product_height_cm", "product_width_cm",
    ]
]

# --- Dim_Customer (deduplicated to real people via customer_unique_id) ---
cust_with_date = customers.merge(
    orders[["customer_id", "order_purchase_timestamp"]], on="customer_id", how="left"
).sort_values("order_purchase_timestamp", ascending=False)

dim_customer = (
    cust_with_date.drop_duplicates(subset=["customer_unique_id"], keep="first")
    .sort_values("customer_unique_id")
    .reset_index(drop=True)
)
dim_customer.insert(0, "customer_key", range(1, len(dim_customer) + 1))
dim_customer = dim_customer[
    [
        "customer_key", "customer_unique_id", "customer_zip_code_prefix",
        "customer_city", "customer_state",
    ]
]

# --- Dim_Seller ---
dim_seller = sellers.sort_values("seller_id").reset_index(drop=True)
dim_seller.insert(0, "seller_key", range(1, len(dim_seller) + 1))
dim_seller = dim_seller[
    [
        "seller_key", "seller_id", "seller_zip_code_prefix",
        "seller_city", "seller_state",
    ]
]

# --- Dim_Location (geolocation_zip + any missing customer/seller zips) ---
geo_base = geo.rename(columns={"geolocation_zip_code_prefix": "zip_code_prefix"})[
    ["zip_code_prefix", "city", "state", "lat", "lng"]
]
cust_zips = customers[
    ["customer_zip_code_prefix", "customer_city", "customer_state"]
].rename(
    columns={
        "customer_zip_code_prefix": "zip_code_prefix",
        "customer_city": "city",
        "customer_state": "state",
    }
)
sell_zips = sellers[
    ["seller_zip_code_prefix", "seller_city", "seller_state"]
].rename(
    columns={
        "seller_zip_code_prefix": "zip_code_prefix",
        "seller_city": "city",
        "seller_state": "state",
    }
)
all_zips = pd.concat([geo_base, cust_zips, sell_zips], ignore_index=True)
dim_location = (
    all_zips.drop_duplicates(subset=["zip_code_prefix"], keep="first")
    .sort_values("zip_code_prefix")
    .reset_index(drop=True)
)
dim_location["country"] = "Brazil"
dim_location.insert(0, "location_key", range(1, len(dim_location) + 1))
dim_location = dim_location[
    ["location_key", "zip_code_prefix", "city", "state", "country", "lat", "lng"]
]

# --- Order-level payment & review summaries ---
primary_payment = (
    payments.sort_values(["order_id", "payment_value"], ascending=[True, False])
    .drop_duplicates(subset=["order_id"], keep="first")[
        ["order_id", "payment_type", "payment_installments"]
    ]
)
order_reviews_agg = reviews.groupby("order_id", as_index=False)["review_score"].mean()

# --- Fact_Sales ---
print("Building Fact_Sales...")
fact = order_items.merge(
    orders[
        [
            "order_id", "customer_id", "order_status", "order_date",
            "delivery_days", "delay_days", "is_late",
        ]
    ],
    on="order_id",
    how="left",
)
fact = fact.merge(
    customers[["customer_id", "customer_unique_id", "customer_zip_code_prefix"]],
    on="customer_id",
    how="left",
)
fact = fact.merge(primary_payment, on="order_id", how="left")
fact = fact.merge(order_reviews_agg, on="order_id", how="left")

fact["date_key"] = pd.to_datetime(fact["order_date"]).dt.strftime("%Y%m%d").astype(int)
fact = fact.merge(dim_product[["product_key", "product_id"]], on="product_id", how="left")
fact = fact.merge(dim_customer[["customer_key", "customer_unique_id"]], on="customer_unique_id", how="left")
fact = fact.merge(dim_seller[["seller_key", "seller_id"]], on="seller_id", how="left")
fact = fact.merge(
    dim_location[["location_key", "zip_code_prefix"]],
    left_on="customer_zip_code_prefix",
    right_on="zip_code_prefix",
    how="left",
)

fact["quantity"] = 1
fact["total_item_value"] = (fact["price"] + fact["freight_value"]).round(2)
fact["is_delivered"] = (fact["order_status"] == "delivered").astype(int)
fact["payment_type"] = fact["payment_type"].fillna("unknown")
fact["payment_installments"] = fact["payment_installments"].fillna(1).astype(int)

fact = fact.sort_values(["order_id", "order_item_id"]).reset_index(drop=True)
fact.insert(0, "sales_key", range(1, len(fact) + 1))

fact_sales = fact[
    [
        "sales_key", "order_id", "order_item_id",
        "date_key", "product_key", "customer_key", "seller_key", "location_key",
        "order_status", "is_delivered", "payment_type", "payment_installments",
        "quantity", "price", "freight_value", "total_item_value",
        "review_score", "delivery_days", "delay_days", "is_late",
    ]
]

# ==========================================
# 4. LOAD: Push to SQL Server + Add PKs & FKs
# ==========================================
print("\nLoading tables into SQL Server (olistDW)...")

with engine.begin() as conn:
    for tbl in [
        "Fact_Sales", "Dim_Date", "Dim_Product",
        "Dim_Customer", "Dim_Seller", "Dim_Location",
    ]:
        conn.execute(text(f"IF OBJECT_ID('dbo.{tbl}', 'U') IS NOT NULL DROP TABLE dbo.{tbl};"))

dim_date.to_sql(
    "Dim_Date", engine, if_exists="replace", index=False, chunksize=5000,
    dtype={
        "date_key": Integer(), "full_date": Date(), "year": Integer(),
        "quarter": Integer(), "quarter_label": String(10), "month": Integer(),
        "month_name": String(20), "day": Integer(), "day_of_week": String(20),
        "is_weekend": Integer(),
    },
)
dim_product.to_sql(
    "Dim_Product", engine, if_exists="replace", index=False, chunksize=5000,
    dtype={
        "product_key": Integer(), "product_id": String(50),
        "category_name": Unicode(120), "category_name_pt": Unicode(120),
        "product_photos_qty": Float(), "product_weight_g": Float(),
        "product_length_cm": Float(), "product_height_cm": Float(),
        "product_width_cm": Float(),
    },
)
dim_customer.to_sql(
    "Dim_Customer", engine, if_exists="replace", index=False, chunksize=5000,
    dtype={
        "customer_key": Integer(), "customer_unique_id": String(50),
        "customer_zip_code_prefix": String(10),
        "customer_city": Unicode(100), "customer_state": String(10),
    },
)
dim_seller.to_sql(
    "Dim_Seller", engine, if_exists="replace", index=False, chunksize=5000,
    dtype={
        "seller_key": Integer(), "seller_id": String(50),
        "seller_zip_code_prefix": String(10),
        "seller_city": Unicode(100), "seller_state": String(10),
    },
)
dim_location.to_sql(
    "Dim_Location", engine, if_exists="replace", index=False, chunksize=5000,
    dtype={
        "location_key": Integer(), "zip_code_prefix": String(10),
        "city": Unicode(100), "state": String(10), "country": String(20),
        "lat": Float(), "lng": Float(),
    },
)
fact_sales.to_sql(
    "Fact_Sales", engine, if_exists="replace", index=False, chunksize=10000,
    dtype={
        "sales_key": Integer(), "order_id": String(50), "order_item_id": Integer(),
        "date_key": Integer(), "product_key": Integer(), "customer_key": Integer(),
        "seller_key": Integer(), "location_key": Integer(),
        "order_status": String(30), "is_delivered": Integer(),
        "payment_type": String(30), "payment_installments": Integer(),
        "quantity": Integer(), "price": Float(), "freight_value": Float(),
        "total_item_value": Float(), "review_score": Float(),
        "delivery_days": Float(), "delay_days": Float(), "is_late": Float(),
    },
)

print("Adding Primary Keys and Foreign Keys...")
constraints_sql = """
ALTER TABLE dbo.Dim_Date ALTER COLUMN date_key INT NOT NULL;
ALTER TABLE dbo.Dim_Date ADD CONSTRAINT PK_Dim_Date PRIMARY KEY (date_key);

ALTER TABLE dbo.Dim_Product ALTER COLUMN product_key INT NOT NULL;
ALTER TABLE dbo.Dim_Product ADD CONSTRAINT PK_Dim_Product PRIMARY KEY (product_key);

ALTER TABLE dbo.Dim_Customer ALTER COLUMN customer_key INT NOT NULL;
ALTER TABLE dbo.Dim_Customer ADD CONSTRAINT PK_Dim_Customer PRIMARY KEY (customer_key);

ALTER TABLE dbo.Dim_Seller ALTER COLUMN seller_key INT NOT NULL;
ALTER TABLE dbo.Dim_Seller ADD CONSTRAINT PK_Dim_Seller PRIMARY KEY (seller_key);

ALTER TABLE dbo.Dim_Location ALTER COLUMN location_key INT NOT NULL;
ALTER TABLE dbo.Dim_Location ADD CONSTRAINT PK_Dim_Location PRIMARY KEY (location_key);

ALTER TABLE dbo.Fact_Sales ALTER COLUMN sales_key INT NOT NULL;
ALTER TABLE dbo.Fact_Sales ALTER COLUMN date_key INT NOT NULL;
ALTER TABLE dbo.Fact_Sales ALTER COLUMN product_key INT NOT NULL;
ALTER TABLE dbo.Fact_Sales ALTER COLUMN customer_key INT NOT NULL;
ALTER TABLE dbo.Fact_Sales ALTER COLUMN seller_key INT NOT NULL;
ALTER TABLE dbo.Fact_Sales ALTER COLUMN location_key INT NOT NULL;
ALTER TABLE dbo.Fact_Sales ADD CONSTRAINT PK_Fact_Sales PRIMARY KEY (sales_key);

ALTER TABLE dbo.Fact_Sales ADD CONSTRAINT FK_Fact_Date FOREIGN KEY (date_key) REFERENCES dbo.Dim_Date(date_key);
ALTER TABLE dbo.Fact_Sales ADD CONSTRAINT FK_Fact_Product FOREIGN KEY (product_key) REFERENCES dbo.Dim_Product(product_key);
ALTER TABLE dbo.Fact_Sales ADD CONSTRAINT FK_Fact_Customer FOREIGN KEY (customer_key) REFERENCES dbo.Dim_Customer(customer_key);
ALTER TABLE dbo.Fact_Sales ADD CONSTRAINT FK_Fact_Seller FOREIGN KEY (seller_key) REFERENCES dbo.Dim_Seller(seller_key);
ALTER TABLE dbo.Fact_Sales ADD CONSTRAINT FK_Fact_Location FOREIGN KEY (location_key) REFERENCES dbo.Dim_Location(location_key);
"""
with engine.begin() as conn:
    for stmt in constraints_sql.strip().split(";"):
        if stmt.strip():
            conn.execute(text(stmt))

# ==========================================
# 5. VERIFY: Check row counts & totals
# ==========================================
print("\n=== VERIFICATION REPORT ===")
raw_price_sum = round(float(order_items["price"].sum()), 2)
raw_freight_sum = round(float(order_items["freight_value"].sum()), 2)

with engine.connect() as conn:
    for tbl in ["Dim_Date", "Dim_Product", "Dim_Customer", "Dim_Seller", "Dim_Location", "Fact_Sales"]:
        cnt = conn.execute(text(f"SELECT COUNT(*) FROM dbo.{tbl}")).scalar()
        print(f"  {tbl:<15}: {cnt:,} rows")

    db_price_sum = round(float(conn.execute(text("SELECT SUM(price) FROM dbo.Fact_Sales")).scalar()), 2)
    db_freight_sum = round(float(conn.execute(text("SELECT SUM(freight_value) FROM dbo.Fact_Sales")).scalar()), 2)

print(f"\n  Raw order_items price sum : {raw_price_sum:,.2f}")
print(f"  DW Fact_Sales price sum   : {db_price_sum:,.2f}")
print(f"  Match?                    : {abs(raw_price_sum - db_price_sum) < 0.05}")

print(f"\n  Raw freight sum           : {raw_freight_sum:,.2f}")
print(f"  DW Fact_Sales freight sum : {db_freight_sum:,.2f}")
print(f"  Match?                    : {abs(raw_freight_sum - db_freight_sum) < 0.05}")
print("\nDONE! Data Warehouse built and verified in olistDW.")