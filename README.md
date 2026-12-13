# Late Delivery and Customer Satisfaction in E-Commerce

This project measures how late delivery affects customer satisfaction on the Olist Brazilian marketplace, and puts the answer in front of the people who can act on it. Eight related tables of orders, order items, payments, reviews, customers, sellers, products and geography, covering September 2016 to August 2018 (with a single stray order in September 2018), were cleaned, loaded into a SQL Server star schema and then analysed four ways: SQL for OLAP, Python for exploratory analysis, three data mining models, and two dashboards. The answer is narrow and strong. Only 6.77% of the orders with a recorded delivery date arrived late, 6,535 of 96,476, but those orders carry an average review score of 2.27 against 4.29 for orders that arrived on time, a gap that is statistically significant and very large (Mann-Whitney p < 0.001, Cohen's d = 1.47). The warehouse holds 98,666 orders, 112,650 order items, 13,591,643.70 BRL of item revenue and 2,251,909.54 BRL of freight.

## What is in the folder

`BIDM_Project_Report_v2.pdf` is the written report: all seven stages and the business insights.

| Folder | What it holds | Tools |
| --- | --- | --- |
| `Stage 1 - Idea and KPIs` | The problem statement, the KPIs and the presentation deck that opens the project | PowerPoint |
| `Stage 2 - Data Warehouse` | The star-schema design, the ETL documentation, the build script and the adjustment script, and the cleaned dimension and fact exports in `clean_dw/` | SQL Server, Python (pandas, SQLAlchemy) |
| `Stage 3 - OLAP` | The OLAP architecture, fifteen SQL queries with their results (fourteen executed, one prepared), and the architecture and results write-ups | SQL Server (T-SQL, ROLAP) |
| `Stage 4 - EDA` | The exploratory analysis script, notebook, HTML export and figures | Python (pandas, matplotlib, seaborn) |
| `Stage 5 - Data Mining` | The mining report, the script, and every result file it writes: classification, clustering, association rules and their evaluation | Python (scikit-learn, mlxtend) |
| `Stage 6 - Dashboards` | The Power BI report, and the Streamlit dashboard packed as `olist_dashboard.zip` with its own `app.py`, `requirements.txt` and `data/` folder | Power BI, Python (Streamlit, Plotly) |
| `Stage 7 - Business Insights` | The insights document that turns the analysis into recommendations | - |

The SQL stages expect a SQL Server instance with a database called `olistDW`. `Stage 2 - Data Warehouse/02_build_dw.py` rebuilds the warehouse from the eight source CSVs, and `Stage2.sql` applies the post-load adjustment that creates `Order_Review` and `vw_Order_Grain`.

## Running the dashboard

The dashboard ships as `olist_dashboard.zip` inside `Stage 6 - Dashboards`. Unzip it first (right-click, Extract All) into a folder of its own, then from that unzipped folder run:

```
py -m pip install -r requirements.txt
py -m streamlit run app.py
```

The app reads the star-schema CSV exports from its own `data/` folder, so it runs without a database connection.

## The data warehouse backup

The 65 MB SQL Server backup, `olistDW_new.bak`, is not included with this folder download. It stays in the submission folder on Google Drive, under `BIDM - Final Submission/Stage 2 - Data Warehouse/`.

To restore it, open SQL Server Management Studio, right-click **Databases**, choose **Restore Database**, select **Device** and add the `.bak` file, and restore it as `olistDW`. The backup is the database after the Stage 2 adjustment, so it already contains `Order_Review` and `vw_Order_Grain`; do not re-run `02_build_dw.py` on top of it, because that rebuilds the pre-adjustment tables.

## Repository and live dashboard

The whole submission is published as a public Git repository at
`https://github.com/zain24-lang/BIDM-late-delivery-analysis`, with one folder per stage, the report and the
presentation. The Streamlit dashboard runs from the same repository on Streamlit Community Cloud; its public
address is added here once the app is deployed.

## Data

The source data is the public Olist Brazilian E-Commerce dataset. The cleaned exports in `Stage 2 - Data Warehouse/clean_dw/` and the dashboard copy inside `olist_dashboard.zip` are derived from it.
