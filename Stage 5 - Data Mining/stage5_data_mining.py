"""Stage 5 – Data Mining for the E-commerce Project.

Run this file from any working directory:
    python stage5_data_mining.py

Keep this script and the eight input CSV files in the same folder.
The script creates the analysis outputs, trained model, JSON summaries,
and a Word report in that folder.
"""

from __future__ import annotations

import itertools
import json
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    silhouette_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR
RANDOM_STATE = 42

SOURCE_FILES = [
    "Fact_Sales.csv",
    "Dim_Product.csv",
    "Dim_Customer.csv",
    "Dim_Date.csv",
    "Dim_Location.csv",
    "Dim_Seller.csv",
    "customer_features.csv",
    "order_model_table.csv",
]

KMEANS_FEATURES = [
    "recency_days",
    "frequency",
    "monetary",
    "avg_freight",
    "avg_installments",
    "avg_review",
    "avg_delivery_days",
]

CLASSIFICATION_EXCLUDED_COLUMNS = [
    "order_id",
    "customer_unique_id",
    "is_late",
    "delivery_days",
    "delay_days",
    "review_score",
    "is_unhappy",
    "purchase_hour",
]


def save_json(data: dict, filename: str) -> None:
    """Save a dictionary as a readable UTF-8 JSON file."""
    path = OUTPUT_DIR / filename
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)


def load_csv(filename: str, required_columns: list[str] | None = None) -> pd.DataFrame:
    """Load an input CSV and give a clear error if it is missing or incomplete."""
    path = BASE_DIR / filename
    if not path.exists():
        raise FileNotFoundError(
            f"Missing input file: {filename}. Keep all input CSV files beside this script."
        )

    data = pd.read_csv(path)
    if required_columns:
        missing = [column for column in required_columns if column not in data.columns]
        if missing:
            raise ValueError(f"{filename} is missing required columns: {missing}")
    return data


# ---------------------------------------------------------------------------
# Technique A – K-Means customer segmentation (Stage 4)
# ---------------------------------------------------------------------------
def run_kmeans() -> tuple[pd.DataFrame, int, float]:
    print("\n[1/4] Running K-Means customer segmentation...")

    customers = load_csv(
        "customer_features.csv",
        required_columns=["customer_unique_id", *KMEANS_FEATURES],
    )

    features = customers[KMEANS_FEATURES].apply(pd.to_numeric, errors="coerce")
    imputer = SimpleImputer(strategy="median")
    features_imputed = imputer.fit_transform(features)

    scaler = StandardScaler()
    features_scaled = scaler.fit_transform(features_imputed)

    # Compare K=2..6 using a reproducible sample for silhouette evaluation.
    rng = np.random.RandomState(RANDOM_STATE)
    sample_size = min(10_000, len(features_scaled))
    sample_indices = rng.choice(len(features_scaled), size=sample_size, replace=False)
    evaluation_rows = []

    for k in range(2, 7):
        candidate = KMeans(n_clusters=k, random_state=RANDOM_STATE, n_init=10)
        all_labels = candidate.fit_predict(features_scaled)
        sample_silhouette = silhouette_score(
            features_scaled[sample_indices], all_labels[sample_indices]
        )
        evaluation_rows.append(
            {
                "k": k,
                "silhouette_sample": float(sample_silhouette),
                "inertia": float(candidate.inertia_),
            }
        )

    evaluation = pd.DataFrame(evaluation_rows)
    evaluation.to_csv(OUTPUT_DIR / "kmeans_k_evaluation.csv", index=False)
    best_k = int(evaluation.loc[evaluation["silhouette_sample"].idxmax(), "k"])
    best_silhouette = float(evaluation["silhouette_sample"].max())

    final_model = KMeans(n_clusters=best_k, random_state=RANDOM_STATE, n_init=10)
    clusters = customers.copy()
    clusters["cluster"] = final_model.fit_predict(features_scaled)
    clusters.to_csv(OUTPUT_DIR / "customer_clusters_kmeans.csv", index=False)

    profile = (
        clusters.groupby("cluster")
        .agg(
            customers=("customer_unique_id", "count"),
            avg_recency_days=("recency_days", "mean"),
            avg_frequency=("frequency", "mean"),
            avg_monetary=("monetary", "mean"),
            avg_review=("avg_review", "mean"),
            avg_delivery_days=("avg_delivery_days", "mean"),
        )
        .reset_index()
    )
    profile.to_csv(OUTPUT_DIR / "kmeans_cluster_profile.csv", index=False)

    print(f"      Selected K: {best_k} | Sample silhouette: {best_silhouette:.4f}")
    return profile, best_k, best_silhouette


# ---------------------------------------------------------------------------
# Technique B – Decision Tree late-delivery classification (Stage 4)
# ---------------------------------------------------------------------------
def run_decision_tree() -> dict:
    print("\n[2/4] Running Decision Tree classification...")

    orders = load_csv(
        "order_model_table.csv",
        required_columns=["order_id", "is_late"],
    )
    if orders["is_late"].nunique() != 2:
        raise ValueError("The target column 'is_late' must contain both classes 0 and 1.")

    excluded = [column for column in CLASSIFICATION_EXCLUDED_COLUMNS if column in orders.columns]
    feature_columns = [column for column in orders.columns if column not in excluded]
    if not feature_columns:
        raise ValueError("No predictor columns remain for Decision Tree classification.")

    X = orders[feature_columns].copy()
    y = pd.to_numeric(orders["is_late"], errors="raise").astype(int)

    categorical_columns = X.select_dtypes(include=["object", "category"]).columns.tolist()
    numeric_columns = [column for column in X.columns if column not in categorical_columns]

    numeric_pipeline = Pipeline(
        steps=[("imputer", SimpleImputer(strategy="median"))]
    )
    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore")),
        ]
    )
    preprocessor = ColumnTransformer(
        transformers=[
            ("numeric", numeric_pipeline, numeric_columns),
            ("categorical", categorical_pipeline, categorical_columns),
        ]
    )

    # Stratified 60/20/20 train-validation-test split.
    X_train_validation, X_test, y_train_validation, y_test = train_test_split(
        X, y, test_size=0.20, random_state=RANDOM_STATE, stratify=y
    )
    X_train, X_validation, y_train, y_validation = train_test_split(
        X_train_validation,
        y_train_validation,
        test_size=0.25,
        random_state=43,
        stratify=y_train_validation,
    )

    # Select tree settings using validation F1; keep the test set untouched.
    candidate_settings = []
    for depth in [4, 6, 8, 10, None]:
        for minimum_leaf in [100, 200, 400]:
            candidate_pipeline = Pipeline(
                steps=[
                    ("preprocessor", preprocessor),
                    (
                        "classifier",
                        DecisionTreeClassifier(
                            max_depth=depth,
                            min_samples_leaf=minimum_leaf,
                            class_weight="balanced",
                            random_state=RANDOM_STATE,
                        ),
                    ),
                ]
            )
            candidate_pipeline.fit(X_train, y_train)
            validation_probabilities = candidate_pipeline.predict_proba(X_validation)[:, 1]
            validation_predictions = (validation_probabilities >= 0.5).astype(int)
            validation_f1 = f1_score(
                y_validation, validation_predictions, zero_division=0
            )
            candidate_settings.append(
                (validation_f1, depth, minimum_leaf, candidate_pipeline)
            )

    _, best_depth, best_leaf, final_model = max(
        candidate_settings, key=lambda result: result[0]
    )
    final_model.fit(X_train_validation, y_train_validation)

    probabilities = final_model.predict_proba(X_test)[:, 1]
    predictions = (probabilities >= 0.5).astype(int)
    matrix = confusion_matrix(y_test, predictions, labels=[0, 1])

    metrics = {
        "model": "Decision Tree Classifier",
        "target": "is_late (1=late, 0=not late)",
        "features": feature_columns,
        "excluded_columns": excluded,
        "best_max_depth": best_depth,
        "best_min_samples_leaf": int(best_leaf),
        "threshold": 0.5,
        "test_rows": int(len(y_test)),
        "late_rate_test": float(y_test.mean()),
        "accuracy": float(accuracy_score(y_test, predictions)),
        "precision_late": float(precision_score(y_test, predictions, zero_division=0)),
        "recall_late": float(recall_score(y_test, predictions, zero_division=0)),
        "f1_late": float(f1_score(y_test, predictions, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_test, probabilities)),
        "confusion_matrix_labels_0_1": matrix.tolist(),
    }
    save_json(metrics, "classification_evaluation.json")

    pd.DataFrame(
        matrix,
        index=["actual_not_late", "actual_late"],
        columns=["predicted_not_late", "predicted_late"],
    ).to_csv(OUTPUT_DIR / "classification_confusion_matrix.csv")

    pd.DataFrame(
        {
            "order_id": orders.loc[y_test.index, "order_id"].values,
            "actual_is_late": y_test.values,
            "predicted_is_late": predictions,
            "late_probability": probabilities,
        }
    ).to_csv(OUTPUT_DIR / "decision_tree_test_predictions.csv", index=False)

    # Save feature importance when the installed scikit-learn version supports it.
    try:
        feature_names = final_model.named_steps["preprocessor"].get_feature_names_out()
        importances = final_model.named_steps["classifier"].feature_importances_
        importance_table = pd.DataFrame(
            {"feature": feature_names, "importance": importances}
        ).sort_values("importance", ascending=False)
        importance_table.to_csv(
            OUTPUT_DIR / "late_delivery_feature_importance.csv", index=False
        )
    except (AttributeError, ValueError) as error:
        print(f"      Note: feature importance file was not created: {error}")

    joblib.dump(final_model, OUTPUT_DIR / "late_delivery_decision_tree.joblib")
    print(
        "      Test F1: "
        f"{metrics['f1_late']:.3f} | Recall: {metrics['recall_late']:.3f} "
        f"| ROC-AUC: {metrics['roc_auc']:.3f}"
    )
    return metrics


# ---------------------------------------------------------------------------
# Technique C – Association Rules on product categories (Stage 2)
# ---------------------------------------------------------------------------
def run_association_rules() -> dict:
    print("\n[3/4] Running Association Rules analysis...")

    fact_sales = load_csv("Fact_Sales.csv", required_columns=["order_id", "product_key"])
    products = load_csv(
        "Dim_Product.csv", required_columns=["product_key", "category_name"]
    )

    merged = fact_sales[["order_id", "product_key"]].merge(
        products[["product_key", "category_name"]], on="product_key", how="left"
    )
    merged = merged.dropna(subset=["order_id", "category_name"])

    # Each order becomes a basket of distinct product categories.
    baskets = (
        merged.groupby("order_id")["category_name"]
        .agg(lambda values: sorted(set(values)))
        .to_dict()
    )
    transaction_count = len(baskets)
    if transaction_count == 0:
        raise ValueError("No valid order baskets were found for Association Rules.")

    item_counts: Counter = Counter()
    pair_counts: Counter = Counter()
    for items in baskets.values():
        item_counts.update(items)
        pair_counts.update(itertools.combinations(items, 2))

    minimum_pair_count = 5
    rules = []
    for (category_a, category_b), pair_count in pair_counts.items():
        if pair_count < minimum_pair_count:
            continue

        count_a = item_counts[category_a]
        count_b = item_counts[category_b]
        support = pair_count / transaction_count
        lift = (pair_count * transaction_count) / (count_a * count_b)

        rules.append(
            {
                "antecedent": category_a,
                "consequent": category_b,
                "support": support,
                "confidence": pair_count / count_a,
                "lift": lift,
                "pair_orders": pair_count,
            }
        )
        rules.append(
            {
                "antecedent": category_b,
                "consequent": category_a,
                "support": support,
                "confidence": pair_count / count_b,
                "lift": lift,
                "pair_orders": pair_count,
            }
        )

    rules_table = pd.DataFrame(rules)
    if not rules_table.empty:
        rules_table = rules_table.sort_values(
            ["lift", "confidence", "support"], ascending=False
        )
    rules_table.to_csv(OUTPUT_DIR / "association_rules_category.csv", index=False)

    item_support = pd.DataFrame(
        [
            {
                "category": category,
                "orders_containing_category": count,
                "support": count / transaction_count,
            }
            for category, count in item_counts.items()
        ]
    ).sort_values("orders_containing_category", ascending=False)
    item_support.to_csv(OUTPUT_DIR / "association_item_support.csv", index=False)

    multi_category_orders = sum(len(items) >= 2 for items in baskets.values())
    summary = {
        "method": "Frequent 1-itemsets and 2-itemsets with pair-derived directional rules",
        "transaction_count": transaction_count,
        "unique_categories": len(item_counts),
        "orders_with_2plus_distinct_categories": multi_category_orders,
        "share_orders_with_2plus_categories": multi_category_orders / transaction_count,
        "min_pair_count": minimum_pair_count,
        "observed_category_pairs": len(pair_counts),
        "rules_generated": len(rules_table),
        "note": "Category baskets are sparse; rules are exploratory. No 3+ itemsets are claimed.",
    }
    save_json(summary, "association_summary.json")

    print(
        f"      Orders: {transaction_count:,} | Categories: {len(item_counts)} "
        f"| Rules: {len(rules_table)}"
    )
    return summary


# ---------------------------------------------------------------------------
# Data quality – summarize the eight supplied input files
# ---------------------------------------------------------------------------
def run_data_quality() -> dict:
    print("\n[4/4] Checking input data quality...")
    quality = {}

    for filename in SOURCE_FILES:
        data = load_csv(filename)
        quality[filename] = {
            "rows": int(len(data)),
            "columns": int(len(data.columns)),
            "duplicate_rows": int(data.duplicated().sum()),
            "missing_cells": int(data.isna().sum().sum()),
        }

    save_json(quality, "data_quality_summary.json")
    print(f"      Checked {len(quality)} input files.")
    return quality


# ---------------------------------------------------------------------------
# Build the final Word report
# ---------------------------------------------------------------------------
def create_report(
    profile: pd.DataFrame,
    best_k: int,
    silhouette: float,
    metrics: dict,
    association: dict,
    quality: dict,
) -> None:
    report = Document()
    section = report.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)

    normal_style = report.styles["Normal"]
    normal_style.font.name = "Arial"
    normal_style.font.size = Pt(10)

    title = report.add_heading("Stage 5 – Data Mining", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle = report.add_paragraph(
        "E-commerce project | Stage 2 Data Warehouse and Stage 4 prepared datasets"
    )
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER

    report.add_heading("1. Objective and data sources", level=1)
    report.add_paragraph(
        "This stage applies suitable data-mining techniques, explains why they were "
        "selected, and evaluates their results. Stage 4 customer and order feature "
        "tables are used for K-Means and Decision Tree. Stage 2 Fact_Sales and "
        "Dim_Product are used for product-category Association Rules."
    )

    report.add_heading("2. Data quality checks", level=1)
    for filename, values in quality.items():
        report.add_paragraph(
            f"{filename}: {values['rows']:,} rows, {values['columns']} columns, "
            f"{values['duplicate_rows']:,} duplicate rows, "
            f"{values['missing_cells']:,} missing cells.",
            style="List Bullet",
        )
    report.add_paragraph(
        "K-Means numeric missing values were imputed using the median before scaling. "
        "The classification pipeline imputes missing numeric and categorical values. "
        "Association analysis excludes rows without an order identifier or product category."
    )

    report.add_heading("3. Technique A – K-Means customer segmentation", level=1)
    report.add_paragraph(
        "Purpose: group customers with similar purchasing and service-experience patterns. "
        f"The selected number of clusters is K={best_k}; sampled Silhouette Score="
        f"{silhouette:.4f}. Candidate K values from 2 to 6 were compared using a "
        "reproducible sample of up to 10,000 customers."
    )
    for _, row in profile.iterrows():
        report.add_paragraph(
            f"Cluster {int(row['cluster'])}: {int(row['customers']):,} customers; "
            f"average frequency {row['avg_frequency']:.2f}; "
            f"average monetary value {row['avg_monetary']:.2f}; "
            f"average review {row['avg_review']:.2f}; "
            f"average delivery days {row['avg_delivery_days']:.2f}.",
            style="List Bullet",
        )
    report.add_paragraph(
        "Cluster IDs are arbitrary labels. The profiles are descriptive and should be "
        "validated with business stakeholders before operational use."
    )

    report.add_heading("4. Technique B – Decision Tree classification", level=1)
    report.add_paragraph(
        "Purpose: estimate whether an order will be late (is_late=1). A stratified "
        "60/20/20 train-validation-test split was used. Tree settings were selected "
        "using validation F1, and the final model was evaluated on the untouched test set. "
        "Identifiers and post-delivery information were excluded to reduce target leakage."
    )
    report.add_paragraph(
        f"Selected max_depth={metrics['best_max_depth']}, "
        f"min_samples_leaf={metrics['best_min_samples_leaf']}. "
        f"Test rows={metrics['test_rows']:,}; late-order prevalence="
        f"{metrics['late_rate_test']:.2%}."
    )
    report.add_paragraph(
        f"Test metrics: accuracy={metrics['accuracy']:.3f}; "
        f"precision (late)={metrics['precision_late']:.3f}; "
        f"recall (late)={metrics['recall_late']:.3f}; "
        f"F1 (late)={metrics['f1_late']:.3f}; ROC-AUC={metrics['roc_auc']:.3f}."
    )
    report.add_paragraph(
        "Late delivery is the minority class. Low precision means many orders flagged "
        "by the model may not actually be late; this is an academic baseline, not a "
        "production-ready alert system."
    )

    report.add_heading("5. Technique C – Association Rules", level=1)
    report.add_paragraph(
        "Purpose: identify product categories that occur together in the same order. "
        "Fact_Sales was joined to Dim_Product through product_key. Each order was "
        "converted into a basket of distinct category names. Support, confidence, and "
        "lift were calculated for observed category pairs."
    )
    report.add_paragraph(
        f"Transactions={association['transaction_count']:,}; "
        f"categories={association['unique_categories']}; "
        f"orders with 2+ distinct categories="
        f"{association['orders_with_2plus_distinct_categories']:,} "
        f"({association['share_orders_with_2plus_categories']:.2%}); "
        f"observed pairs={association['observed_category_pairs']:,}; "
        f"directional rules={association['rules_generated']:,}."
    )
    report.add_paragraph(
        "Category-level baskets are sparse, so the rules are exploratory and should "
        "not be overstated. This implementation reports pair-level relationships only."
    )

    report.add_heading("6. Overall conclusion", level=1)
    report.add_paragraph(
        "The project applies three complementary tasks: customer segmentation with "
        "K-Means, late-delivery classification with a Decision Tree, and product-category "
        "co-occurrence analysis with Association Rules. Results provide useful academic "
        "demonstrations and business hypotheses, subject to the limitations described above."
    )

    report.add_heading("7. Reproducibility", level=1)
    report.add_paragraph(
        "Run stage5_data_mining.py in an environment with pandas, numpy, scikit-learn, "
        "joblib, and python-docx installed. Keep the eight input CSV files beside the "
        "script. The script recreates the output tables, JSON summaries, trained model, "
        "and this report."
    )

    report.save(OUTPUT_DIR / "Stage5_Data_Mining_Report.docx")


def main() -> None:
    """Run the complete Stage 5 workflow in the required order."""
    print("=" * 68)
    print("STAGE 5 – E-COMMERCE DATA MINING")
    print("=" * 68)

    # Check all expected source files before starting the analysis.
    missing_files = [name for name in SOURCE_FILES if not (BASE_DIR / name).exists()]
    if missing_files:
        raise FileNotFoundError(
            "The following input files are missing: " + ", ".join(missing_files)
        )

    profile, best_k, silhouette = run_kmeans()
    classification_metrics = run_decision_tree()
    association_summary = run_association_rules()
    quality_summary = run_data_quality()

    business_insights = {
        "customer_segments": [
            "Cluster 1 has higher average monetary value but lower average review and longer delivery time; investigate service and delivery issues.",
            "Cluster 2 has the highest average purchase frequency and relatively high monetary value; test retention or loyalty campaigns.",
        ],
        "late_delivery_model": (
            "The classifier has low precision and modest ROC-AUC; treat it as an academic baseline."
        ),
        "association_analysis": (
            "Only a small share of orders contains multiple distinct categories; treat rules as exploratory hypotheses."
        ),
        "limitations": [
            "K-Means clusters are descriptive and cluster IDs are arbitrary.",
            "Late-delivery prediction is affected by class imbalance and has low precision.",
            "Category-level baskets are sparse; only pair-level rules are reported.",
        ],
    }
    save_json(business_insights, "business_insights.json")

    final_summary = {
        "selected_k": best_k,
        "kmeans_silhouette_sample": silhouette,
        "decision_tree_test_metrics": classification_metrics,
        "association_summary": association_summary,
        "source_files": SOURCE_FILES,
    }
    save_json(final_summary, "stage5_final_summary.json")

    create_report(
        profile,
        best_k,
        silhouette,
        classification_metrics,
        association_summary,
        quality_summary,
    )

    print("\nAll Stage 5 tasks completed successfully.")
    print(f"Output folder: {OUTPUT_DIR}")
    print("=" * 68)


if __name__ == "__main__":
    main()
