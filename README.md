# Multi-Plan-Telecommunications-Cost-Optimization
# Multi-Plan Telecommunications Cost Optimization

A deterministic tariff comparison and optimization engine written in Python. It evaluates multiple prepaid and postpaid mobile plans against a subscriber's usage pattern, validity requirements, and budget limits—calculating exact overage charges and identifying the most economical eligible plan.

---

## Key Features

- **Daily-Cap vs. Pooled Data Modeling:**
  - **Daily Data Plans:** Daily allowances reset every 24 hours without rollover; daily shortfalls (`avg_daily_data_gb - daily_data_gb`) accumulate across the evaluation window.
  - **Pooled Data Plans:** Total usage across the horizon is compared against total cycle data (`pooled_data_gb * cycles`).
- **Multi-Cycle Horizon Normalization:** Fairly compares plans with differing validity durations (e.g., `28-day` vs. `30-day` vs. `84-day` packs) by computing required recharge cycles (`ceil(evaluation_days / validity_days)`) and ranking on **Effective Daily Cost**.
- **Comprehensive Excess Charge Calculation:** Computes overage costs for data (per GB), voice (per minute), and SMS (per message), plus standard `18%` telecom GST (supporting both tax-exclusive and tax-inclusive base prices).
- **Hard Constraint Filtering:** Rejects plans violating minimum validity days, maximum total budget, 5G availability, or preferred operator constraints, recording explicit rejection reasons.

---

## Cost & Ranking Methodology

1. **Eligibility Gate:**
   - `plan.validity_days >= user.min_validity_days`
   - `plan.provider in user.allowed_providers` (if specified)
   - `plan.includes_5g == True` (if `user.require_5g` is enabled)
   - `total_horizon_cost <= user.max_total_budget`
2. **Total Horizon Cost:**
   $$\text{Total Cost} = \left(\text{Base Cost} + \text{Excess Data} + \text{Excess Voice} + \text{Excess SMS}\right) \times \left(1 + \frac{\text{GST}\%}{100}\right)$$
3. **Optimization Tie-Breaker Order:**
   1. Lowest **Effective Daily Cost** (`total_horizon_cost / evaluation_days`)
   2. Lowest **Total Horizon Cost**
   3. Longest **Plan Validity Days**

---

## Project Structure

```text
├── telecom_optimizer.py   # Plan/user models, overage engine, constraint filter & CLI comparison report
└── README.md              # System documentation
