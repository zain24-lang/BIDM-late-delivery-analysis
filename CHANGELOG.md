# CHANGELOG: BIDM - Final Submission (corrected)

This folder is a **new tree**. Every original file in the Drive folder `BIDM - Final Submission` is
untouched; nothing here overwrites anything there, and nothing has been uploaded to Drive.

**How the numbers were checked.** There is no SQL Server on this machine, so every figure in this revision was
verified against the warehouse CSV exports in `Stage 2 - Data Warehouse/clean_dw/` (Fact_Sales.csv, the five
Dim files) plus the raw `orders.csv` and `order_reviews.csv` from the `data_olist` folder, and cross-checked
against the Stage 3 results document and the Stage 5 output files. Where a number can only come from a live
query, it is listed under "Not verified" below instead of being changed or invented.

---

## 1. The verified numbers this revision is built on

| Figure | Verified value | Where it comes from |
|---|---|---|
| Fact rows | 112,650 | Fact_Sales.csv |
| Orders in the warehouse (all statuses) | 98,666 | distinct order_id in Fact_Sales.csv |
| Orders with a recorded delivery date | 96,476 | Fact_Sales.csv, is_late not null |
| Delivered orders (status = delivered) | 96,478 | Fact_Sales.csv is_delivered = 1 |
| Late orders | 6,535 (6,534 delivered + 1 cancelled that still has both dates) | Fact_Sales.csv is_late = 1.0 |
| Late rate | 6.77% (6,535 / 96,476 = 6.7726%) | computed |
| Item revenue | 13,591,643.70 BRL | sum of price in Fact_Sales.csv |
| Freight | 2,251,909.54 BRL | sum of freight_value |
| Delivered item revenue | 13,221,498.11 BRL | sum of price where is_delivered = 1 |
| Average order value | 137.04 BRL (13,221,498.11 / 96,478) | computed |
| Review mean, delivered orders | 4.1562 = 4.16 | Fact_Sales.csv review_score, one value per order |
| Review mean, late / on time | 2.2718 = 2.27 / 4.2906 = 4.29 | same |
| Average delivery time | 12.09 days | Fact_Sales.csv delivery_days |
| Data range | 2016-09-04 to 2018-09-03; Aug 2018 = 6,452 orders, Sep 2018 = 1 order / 145.00 BRL, Oct 2018 = none | date_key in Fact_Sales.csv, Stage 3 Q3 |
| Customers | 96,096 (Dim_Customer) / 95,420 (in the fact) / 93,358 (delivered) / 94,983 (Stage 5 RFM) | Dim_Customer.csv, Fact_Sales.csv, customer_features.csv |
| Nov 2017 orders | 7,451 all / 7,289 delivered | date_key in Fact_Sales.csv |
| Jan 2017 orders | 789 all / 750 delivered | same |
| Classifier (is_late) | test 19,165 rows, base rate 6.66%, accuracy 64.64%, precision 10.12%, recall 54.70%, F1 17.08%, ROC-AUC 0.611 | classification_evaluation.json |
| K-Means | k = 3, silhouette 0.3483, clusters 69,694 / 22,403 / 2,886 | kmeans_cluster_profile.csv |
| Association rules | 98,666 baskets, 74 categories, 786 orders with 2+ categories (0.80%), 262 pairs, 82 rules | stage5_final_summary.json |
| Cohen's d (on time vs late) | 1.47, reproducible with the Stage 4 script's own formula (average of the two variances) | run_stage4.py line 578, recomputed from Fact_Sales.csv |
| Spearman, delivery days vs review | -0.235 | recomputed from Fact_Sales.csv |

---

## 2. Files created or changed

| File | Status | Why |
|---|---|---|
| `BIDM_Project_Report_v2.pdf` | **new**, 25 pages (replaces the 17-page `BIDM_Project_Report.pdf`) | All twelve corrections in section 3 below, plus the chapter 6 rebuild and the chapter 8 deliverable map |
| `README.md` | **corrected** in this tree | Carried the same stale date range and late count as the report; now matches the verified numbers and points at `BIDM_Project_Report_v2.pdf`, fifteen Stage 3 queries, the GitHub repository and the live dashboard placeholder |
| `CHANGELOG.md` | **new** | This file |
| `Stage 1 - Idea and KPIs/BIDM Stage 1 - ... .pptx` | unchanged copy | Deliberately not edited; its errors are listed in section 4 for manual fixing |
| `Stage 2 - Data Warehouse/*` | unchanged copies | The warehouse documents are accurate as they stand |
| `Stage 2 - Data Warehouse/audit_report.txt` | **added** | The Stage 3 results document cites it but it was missing from the submission folder; the copy comes from the project folder on Drive |
| `Stage 3 - OLAP/Stage3_OLAP_Queries_v2.sql` | **new** | Adds Q15 (seller performance, untested). Q1–Q14 are byte-identical to the original file |
| `Stage 3 - OLAP/Stage3_OLAP_Results_v2.pdf` | **new** | Technique table corrected (slice/dice now Q7, Q8, Q9, Q15; Q15 added to window functions), Q15 results entry added and marked pending, note 4 rewritten with the correct 8 / 6 explanation |
| `Stage 3 - OLAP/Stage3_OLAP_Architecture_v2.pdf` | **new** | One page that argues ROLAP instead of only describing it, with an honest trade-off table against MOLAP and HOLAP |
| `Stage 4 - EDA/*` | unchanged copies | Checked for the stale figures: the HTML export prints 96,478 correctly and creates is_unhappy as a label without claiming it is the classifier's target. No change needed |
| `Stage 5 - Data Mining/*` | unchanged copies | The Stage 5 report already states the target is is_late and that is_unhappy was excluded; no stale figure found |
| `Stage 6 - Dashboards/olist_dashboard.zip` | unchanged copy | `app.py` contains no hardcoded late count or date range (it computes everything from the CSVs), and its README quotes the correct figures. Nothing to fix |
| `Stage 6 - Dashboards/BIDM_powerBI_stage6.pbix` | unchanged copy | The newest Power BI file on Drive: modified 13 Dec 2026 at 6:34 PM, 17.8 MB, against 5:42 PM for `BIDM_powerBI.pbix` and 5:54–5:58 PM for the three Overview and test variants |
| `Stage 7 - Business Insights/Stage7_v2.pdf` | **new** | Date range corrected to "September 2016 to August 2018, with a single stray order in September 2018", late count added as 6,535 of 96,476, November 2017 orders labelled as orders placed |

**Power BI note.** Drive holds five BIDM .pbix files plus an unrelated online-retail prototype. By modification
time: `BIDM_powerBI_stage6.pbix` 6:34 PM (17.8 MB, in the Stage 6 folder, the one the report describes),
`BIDM_test_one_visual.pbix` 5:58 PM, `BIDM_powerBI_Overview_v2.pbix` 5:55 PM, `BIDM_powerBI_Overview.pbix`
5:54 PM and `BIDM_powerBI.pbix` 5:42 PM (18.4 MB). The last four sit in the older `BIDM project` folder.
Only `BIDM_powerBI_stage6.pbix` is included here. **Mohammed should confirm which file he last worked in**: all
five were touched within an hour of each other this evening, and the older folder holds three variants of an
"Overview" report.

---

## 3. Corrections inside `BIDM_Project_Report_v2.pdf`

1. **Late-order count.** Was "6,534 of 96,478". Now "6,535 of the 96,476 orders with a recorded delivery date
   (6.77%)", in the executive summary, the KPI strip, chapter 2 and chapter 3. The old explanation ("two
   delivered orders have no delivery date") was wrong: **eight** delivered orders have no delivery date and
   **six** cancelled orders do have both dates, which is why the lateness base is 96,476. A footnote states
   this. The 6.77% rate is unchanged.
2. **Data end date.** One statement everywhere: "September 2016 to August 2018 (a single stray order in
   September 2018)". Replaces "October 2018" (cover, executive summary, chapter 1) and "September 2018"
   (chapter 3, chapter 4).
3. **Classification target.** Chapter 4 said the target was is_unhappy at 12.8% and that this explained the
   classifier's low precision. Corrected: the order table carries both labels, the classifier predicts
   is_late, and it is the 6.66% base rate in the test set that explains the 10.12% precision.
4. **Average review KPI target.** "4.0 or more overall" was already met at 4.16. Replaced with "3.5 or more on
   late orders; 4.3 or more overall", and the paragraph above Table 1.2 explains why the target sits on late
   orders.
5. **Average order value.** 140.88 (all item revenue over delivered orders) replaced by **137.04** (delivered
   revenue over delivered orders) in Table 1.2 and in the paragraph beneath it. The "not an error"
   justification paragraph is deleted.
6. **Order counts labelled.** Every order count now says whether it is delivered orders or all orders: Table 3.2
   ("Orders, all statuses"), Table 3.4 ("Orders with a delivery date"), chapter 4 trends ("7,289 delivered
   orders against 4,478 in October, out of 7,451 orders placed in November and 4,568 in October").
7. **Customer counts labelled.** A note box in chapter 2 gives all four counts with the table each comes from
   (96,096 / 95,420 / 93,358 / 94,983), and D2 now says "among the 93,358 customers with a delivered order".
8. **Sellers.** Chapter 1 no longer claims Stage 3 breaks delays down by seller; it says the seller breakdown
   is prepared as Q15 and has not been executed. Chapter 3's note says the same, and Table 3.1 lists Q15.
   Nothing in the report claims the "promised delivery window" was a model feature: the predictor list in
   chapter 5 is exactly the ten features in the trained model, and the estimated delivery date appears only as
   future work in M3.
9. **Table 2.1.** Was "the six warehouse tables". Now the warehouse objects: Fact_Sales, Fact_Sales_backup,
   Order_Review, vw_Order_Grain and the five dimensions, each with its grain. Order_Review's row count is not
   quoted because it cannot be verified from the exports (it is one row per order, as the Stage 2 script's
   SELECT … GROUP BY order_id shows).
10. **Table 3.1 technique mapping.** Slice and dice now reads "Q7, Q8, Q9, Q15", with a note that Q9 is the dice
    query.
11. **Figure numbering.** The old report jumped from Figure 4.2 to Figure 4.4; the figures are now 4.1, 4.2,
    4.3.
12. **Spearman rho.** Was -0.24; the recomputation from the exports gives -0.235, which is what the report now
    prints.
13. **Chapter 6 rebuilt around the five dashboard screenshots.** Figures 6.1 to 6.5 are the Overview,
    Products, Customers and regions, Delivery and Data mining tabs, captured from the app running in a clean
    environment (Streamlit 1.65.0, pandas 2.3.3, Plotly 7.2.0). The sentence saying no dashboard page was
    reviewed visually is gone and is replaced with what is now true: all five tabs were run and reviewed. The
    chapter also states the basis of the average order value card (137.75 BRL on all orders against 137.04 BRL
    on delivered orders, the figure this report uses), and says plainly that the Power BI pages were not
    captured, so nothing in the chapter describes how they look.
14. **Chapter 8 deliverable map** now lists the final presentation (`BIDM_Final_Presentation.pptx` with its PDF
    export), the GitHub repository `https://github.com/zain24-lang/BIDM-late-delivery-analysis`, and a
    placeholder for the live dashboard URL. The Drive link for the dashboard stays where it was, in chapter 6
    and in the deliverables table.

---

## 4. Stage 1 deck: errors left for me to fix manually

The deck was not edited, as instructed. Each line below is verified against the file itself, with the slide it
appears on.

1. **Slide 11, K-Means.** "Groups orders by delivery profile." K-Means clusters **customers**, not orders, using
   recency, frequency, monetary value, freight, installments, review and delivery days. Reword to "groups
   customers by spend, frequency and delivery experience".
2. **Slide 11, association rules.** "Finds products bought and shipped together." The rules are **category
   pairs bought in the same order**, at category level, and nothing about shipping enters the calculation.
   Reword to "finds product categories bought together in the same order".
3. **Slide 9 and slide 13, Stage 7.** Stage 7 is called "Presentation and demo" and the deck says "Stage 7 is
   this presentation". Stage 7 is **Business Insights**: the insights document that turns the analysis into
   recommendations. Rename the stage and fix the closing sentence.
4. **Slide 12, expected benefits.** "Orders flagged as at risk before they turn late." The model's precision on
   late orders is **10.12%**, so nine of every ten orders it flags are not late. Reword as an aspiration with
   the measured limit, or drop the line.
5. **Slide 7 and slide 13, late count.** "6,534 of 96,478". Should be **6,535 of 96,476** with the definition
   that travels with it (orders that carry a recorded delivery date).
6. **Slide 10, date range.** "Sept 2016 – Oct 2018." Should be **September 2016 to August 2018, with a single
   stray order in September 2018**.
7. **Slide 8, KPI table.** Average review score target "≥ 4.0 overall ≥ 3.5 on late orders": the overall 4.0 is
   already met at 4.16. Replace with "3.5 or more on late orders; 4.3 or more overall". The same table's
   average order value row shows 140.88 BRL; it should be **137.04** (delivered revenue over delivered orders).
8. **Slide 13, conclusion.** "the warehouse reports that figure at order, seller, category and region level":
   there is no seller-level analysis yet (Q15 is written but not run). Drop "seller" until Q15 has been run.
9. **Slide 12, visibility and action.** "One dashboard for the late rate by region, seller and category" and
   "Sellers and categories with chronic delay identified, not guessed": both depend on the seller analysis that
   has not been executed.

---

## 5. Not verified in this revision

1. **The Order_Review table itself.** There is no CSV export of it, so its row count and column set are
   confirmed only from the Stage 2 script that creates it (`SELECT order_id, MAX(review_score) … GROUP BY
   order_id`). The review means above come from the review_score column in the Fact_Sales.csv export. A live
   query is needed to confirm the table's row count and that review_score is really gone from Fact_Sales in the
   fixed database.
2. **Whether the fixed database is the one backed up.** The `.bak` on Drive has been stale before; the CSV
   exports match the row counts in the Stage 3 pre-check (112,650 / 98,666 / 13,591,643.70), which is the best
   evidence available without a server.
3. **Q15's output.** Not run. No seller-level number appears anywhere in this tree.
4. **Kruskal-Wallis H = 8.0, p = 0.046** and the Mann-Whitney p-value come from the Stage 4 script run on
   Mohammed's laptop; they were not recomputed here (no scipy run against the warehouse in this environment).
   Cohen's d and Spearman were recomputed and match.
5. **`requirements.txt` for the dashboard.** Statically, it covers every import in `app.py` (json and pathlib
   are standard library; pandas, plotly and streamlit are listed). The clean-install test is being run
   separately; `streamlit>=1.49` is the documented floor for the `width="stretch"` API the app uses.

---

## 6. Still to do before submission

1. **Fix the Stage 1 deck** using the list in section 4.
2. **Run Q15** and paste its output into `Stage3_OLAP_Results_v2.pdf`, or leave it marked pending.
3. **Fill the placeholders** in the report and README: the live dashboard URL (chapter 8, deliverables table,
   README) and, if the presentation is renamed, its file name.
4. **Confirm the Power BI file** (see the note in section 2).
5. **Copy `olistDW_new.bak`** into `Stage 2 - Data Warehouse/` if the submission should be self-contained. It is
   65 MB and is not in this tree; the README explains it stays on Drive, which is where it is now.
