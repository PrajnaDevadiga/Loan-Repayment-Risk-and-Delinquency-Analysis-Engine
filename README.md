# Loan Repayment Risk & Delinquency Analysis Engine

## Project Overview

The **Loan Repayment Risk & Delinquency Analysis Engine** is a Python-based analytics system developed for financial institutions to monitor loan repayments, identify risky customers, validate payment records, and generate summary reports.

The system processes loan master data and repayment transactions, applies business validation rules, calculates repayment statistics, detects high-risk customers based on missed payments, and produces CSV and JSON reports for further analysis.

---

## User Story

**Scenario**

A financial institution wants to analyze loan repayments and identify customers who are likely to default on their loans.

### Input Files

- `loan_master.csv`
- `loan_payments.csv`

### Business Rules

- Loan must exist in the master file.
- Only **ACTIVE** loans should be processed.
- **CLOSED** loans are skipped.
- Payment date must be in **YYYY-MM-DD** format.
- Payment amount must be greater than zero.
- Every **MISSED** payment increases the customer's risk score.
- Customers with **3 or more missed payments** are classified as **HIGH_RISK**.

---

## Features

- Validates loan payment records
- Rejects invalid transactions
- Skips closed loans
- Tracks total repayment amount
- Counts missed payments
- Calculates customer risk score
- Detects high-risk customers
- Generates repayment summary reports
- Produces dashboard metrics in JSON format
- Includes comprehensive unit testing

---

## Project Structure

```
Loan_Repayment_Analysis/
│
├── analysis_engine.py          # Main processing engine
├── app.py                      # Streamlit dashboard
├── test_analysis_engine.py     # Unit test cases
│
├── loan_master.csv             # Loan master dataset
├── loan_payments.csv           # Loan payment dataset
│
├── repayment_summary.csv       # Generated output
├── high_risk_customers.csv     # Generated output
├── risk_dashboard.json         # Generated output
│
└── README.md
```

---

## Processing Workflow

### Step 1: Load Loan Master

- Read loan master data.
- Store loan information.
- Separate ACTIVE and CLOSED loans.

### Step 2: Validate Payments

For every payment:

- Verify loan exists.
- Skip CLOSED loans.
- Validate payment date.
- Validate payment amount.
- Process only valid payments.

### Step 3: Risk Analysis

- Calculate total amount paid.
- Count missed payments.
- Compute customer risk score.
- Mark customers with three or more missed payments as **HIGH_RISK**.

### Step 4: Generate Reports

Create:

- repayment_summary.csv
- high_risk_customers.csv
- risk_dashboard.json

---

# Input Files

## loan_master.csv

| Column |
|---------|
| loan_id |
| customer_id |
| loan_amount |
| interest_rate |
| loan_status |

---

## loan_payments.csv

| Column |
|---------|
| payment_id |
| loan_id |
| payment_amount |
| payment_date |
| payment_status |

---

# Output Files

## repayment_summary.csv

Contains:

- Loan ID
- Customer ID
- Loan Amount
- Interest Rate
- Total Paid
- Missed Payments
- Risk Score
- Risk Status

---

## high_risk_customers.csv

Contains customers having **3 or more missed payments**.

Columns:

- Customer ID
- Total Missed Payments
- Risk Score
- Risk Status

---

## risk_dashboard.json

Contains overall analytics including:

- Active loans
- Closed loans skipped
- Valid payments processed
- Invalid payments rejected
- Total amount paid
- Total missed payments
- High-risk customer count
- Rejection breakdown

---

# Validation Rules

| Validation | Action |
|------------|--------|
| Loan not found | Reject payment |
| Closed loan | Skip payment |
| Invalid date | Reject payment |
| Zero payment | Reject payment |
| Negative payment | Reject payment |
| Missed payment | Increase risk score |
| 3+ missed payments | HIGH_RISK |

---

# Unit Tests

The project includes automated unit tests covering all business rules.

| Test Case | Description |
|-----------|-------------|
| test_invalid_loan_rejected | Rejects payments whose loan ID is missing from the master file |
| test_closed_loan_skipped | Skips payments for closed loans |
| test_invalid_date_rejected | Rejects payments with invalid date format |
| test_negative_payment_rejected | Rejects zero or negative payment amounts |
| test_missed_payment_count | Verifies missed payment count and risk score calculation |
| test_high_risk_customer_detection | Detects customers with three or more missed payments |
| test_total_paid_calculation | Verifies total amount paid calculation |

---

# Dashboard

The project also includes a **Streamlit dashboard** (`app.py`) that provides:

- Executive Summary
- Customer Search
- Risk & Delinquency Analysis
- Repayment Analytics
- Interactive Reports
- Predictive Insights

The dashboard visualizes:

- Active vs Closed Loans
- Portfolio Health
- High-Risk Customers
- Repayment Trends
- Outstanding Balance
- Expected Loss
- Risk Distribution

---

# Technologies Used

- Python 3
- CSV
- JSON
- Streamlit
- Pandas
- Plotly
- unittest

---

# How to Run

## 1. Install Dependencies

```bash
pip install pandas plotly streamlit
```

---

## 2. Run Analysis Engine

```bash
python analysis_engine.py
```

Generated files:

- repayment_summary.csv
- high_risk_customers.csv
- risk_dashboard.json

---

## 3. Launch Dashboard

```bash
streamlit run app.py
```

---

## 4. Run Unit Tests

```bash
python -m unittest test_analysis_engine.py
```

---

# Business Outcome

This project enables financial institutions to:

- Monitor loan repayments
- Detect delinquent customers
- Reduce default risk
- Improve portfolio management
- Generate actionable repayment insights
- Support data-driven lending decisions

---

## Author

**Loan Repayment Risk & Delinquency Analysis Engine**

Python-based Financial Analytics & Risk Assessment Project.