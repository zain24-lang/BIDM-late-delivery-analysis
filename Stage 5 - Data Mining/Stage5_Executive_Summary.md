# Stage 5 – Executive Summary

## Implemented techniques
- **K-Means:** 3 customer segments; sampled Silhouette Score = 0.3483. Cluster 1 has higher spend but lower reviews and longer delivery; Cluster 2 has highest purchase frequency.
- **Decision Tree:** late-delivery baseline; Accuracy 64.64%, Precision 10.12%, Recall 54.70%, F1 17.08%, ROC-AUC 0.611. Weak baseline, not production-ready.
- **Association analysis:** 82 directional category-pair rules from 98,666 orders. Only 0.80% of baskets have 2+ categories, so results are exploratory.

## Recommendations
1. Investigate delivery problems affecting Cluster 1.
2. Test loyalty/retention campaigns for Cluster 2.
3. Improve late-delivery prediction before operational use; compare models and tune thresholds to business costs.
4. Treat product-category associations as hypotheses and validate them with controlled experiments.

## Scope note
Stage 4 data is used for K-Means and Decision Tree. Stage 2 Fact_Sales and Dim_Product are used for category association analysis. Dashboards belong to Stage 6 and strategic business insights are expanded in Stage 7 per the project requirements.
