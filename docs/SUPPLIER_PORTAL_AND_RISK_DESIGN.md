# 🤝 Supplier Input Portal & Risk Detection Design Document

## 📌 1. Supplier Portal Workflow
The **Supplier Input Portal** enables vendors to receive, acknowledge, counter-propose, or reject Purchase Orders (POs) issued by the manufacturing plant.

### Status Transitions:
```text
  [ Pending ] ───► [ Accepted ] (Delivered On-Time)
       │
       ├───► [ Counter Proposed ] (+Extra Days / Price Adjustment) ──► Admin Review (Approve/Reject)
       │
       └───► [ Rejected ] (+3 Day Buffer Applied) ──► Auto Waterfall Re-allocation
```

---

## 🛡️ 2. Risk Detection & Scoring Framework

### A. Supply Risk Score (0–100)
Evaluates supplier trust index, lead-time variance, and historical delivery reliability:
$$\text{Supply Risk} = (100 - \text{Supplier Trust Score}) \times 0.6 + (\text{Material Delay Days} \times 4.0)$$

### B. Production Risk Score (0–100)
Evaluates inventory shortage severity against Bill of Materials (BOM) requirements:
$$\text{Production Risk} = \left( \frac{\text{Shortage Quantity}}{\text{Total Required Quantity}} \right) \times 100$$

### C. Overall Unified Order Risk Score (0–100)
Blends Supply, Production, and Business Financial risk into a single integer score:
$$\text{Overall Risk} = \text{Round}\left(0.40 \times \text{Supply Risk} + 0.40 \times \text{Production Risk} + 0.20 \times \text{Business Risk}\right)$$

---

## 💰 3. Financial Profit & Cost Accounting Design

For every evaluated Sales Order, the financial module calculates:

1. **Customer Revenue at Risk (`Money In`)**:
   $$\text{Customer Payment} = \text{Order Quantity} \times \text{Product Unit Price}$$

2. **Procurement Cost (`Money Out`)**:
   $$\text{Material Bills} = \sum (\text{Component Quantity Needed} \times \text{Supplier Unit Price})$$

3. **Net Factory Profit (`Money Kept`)**:
   $$\text{Net Profit} = \text{Money In} - \text{Money Out}$$

4. **Overtime Premium Cost Calculator (Dual-Tranche Split Mode M)**:
   - `Standard Cost`: Base unit price allocation.
   - `Overtime Expedited Cost`: +15% expedited rush fee.
   - `Extra Premium Fee`: $+\Delta \text{Cost}$ paid for rush delivery.
