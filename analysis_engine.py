import csv
import json
import os
from datetime import datetime

def parse_date(date_str):
    """
    Validates and parses a date string in YYYY-MM-DD format.
    Raises ValueError if format is invalid.
    """
    return datetime.strptime(date_str.strip(), '%Y-%m-%d')

def parse_amount(amount_str):
    """
    Parses and validates a payment amount.
    Must be a float and strictly positive (> 0).
    Raises ValueError if invalid or non-positive.
    """
    val = float(amount_str)
    if val <= 0:
        raise ValueError("Payment amount must be positive")
    return val

def run_analysis(master_path, payments_path, output_dir="."):
    """
    Main function to run the Loan Repayment Risk & Delinquency Analysis.
    """
    # 1. Load active and closed loans from loan_master.csv
    # Mapping: loan_id -> {customer_id, loan_amount, interest_rate, loan_status}
    loans = {}
    with open(master_path, mode='r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            loan_id = row['loan_id'].strip()
            loans[loan_id] = {
                'customer_id': row['customer_id'].strip(),
                'loan_amount': float(row['loan_amount'].strip()),
                'interest_rate': float(row['interest_rate'].strip()),
                'loan_status': row['loan_status'].strip().upper()
            }

    # Initialize tracking structures for active loans
    # Only active loans will be summarized
    active_loan_stats = {}
    for loan_id, details in loans.items():
        if details['loan_status'] == 'ACTIVE':
            active_loan_stats[loan_id] = {
                'loan_id': loan_id,
                'customer_id': details['customer_id'],
                'loan_amount': details['loan_amount'],
                'interest_rate': details['interest_rate'],
                'total_paid': 0.0,
                'missed_payments': 0,
                'risk_score': 0,
                'risk_status': 'NORMAL'
            }

    # Tracking metrics for the dashboard
    total_valid_payments = 0
    total_closed_skipped = 0
    total_rejected = 0
    rejection_breakdown = {
        'missing_loan_master': 0,
        'invalid_date_format': 0,
        'non_positive_amount': 0
    }

    # 2. Process loan_payments.csv
    if os.path.exists(payments_path):
        with open(payments_path, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                loan_id = row.get('loan_id', '').strip()
                payment_amount_str = row.get('payment_amount', '').strip()
                payment_date_str = row.get('payment_date', '').strip()
                payment_status = row.get('payment_status', '').strip().upper()

                # Rule check 1: Does loan exist in master?
                if loan_id not in loans:
                    total_rejected += 1
                    rejection_breakdown['missing_loan_master'] += 1
                    continue

                # Rule check 2: Is the loan CLOSED?
                if loans[loan_id]['loan_status'] == 'CLOSED':
                    total_closed_skipped += 1
                    continue

                # Rule check 3: Valid date format?
                try:
                    parse_date(payment_date_str)
                except ValueError:
                    total_rejected += 1
                    rejection_breakdown['invalid_date_format'] += 1
                    continue

                # Rule check 4: Positive payment amount?
                try:
                    amount = parse_amount(payment_amount_str)
                except ValueError:
                    total_rejected += 1
                    rejection_breakdown['non_positive_amount'] += 1
                    continue

                # Valid active loan payment!
                total_valid_payments += 1
                stats = active_loan_stats[loan_id]

                if payment_status == 'PAID':
                    stats['total_paid'] += amount
                elif payment_status == 'MISSED':
                    stats['missed_payments'] += 1
                    stats['risk_score'] += 1

    # 3. Post-process active loan stats and evaluate customer risk
    # Map customer_id to their total missed payments across all active loans
    customer_missed = {}
    for stats in active_loan_stats.values():
        cust_id = stats['customer_id']
        customer_missed[cust_id] = customer_missed.get(cust_id, 0) + stats['missed_payments']

    # Update risk status for loans and collect high risk customers
    high_risk_customers = []
    for cust_id, total_missed in customer_missed.items():
        if total_missed >= 3:
            high_risk_customers.append({
                'customer_id': cust_id,
                'total_missed_payments': total_missed,
                'risk_score': total_missed,
                'risk_status': 'HIGH_RISK'
            })

    # Update individual loan risk status based on customer's total risk or loan risk?
    # "3 or more MISSED payments => HIGH_RISK."
    # Let's apply risk status to active_loan_stats
    for stats in active_loan_stats.values():
        cust_id = stats['customer_id']
        # If the customer has >= 3 missed payments overall, check if we mark active loans as HIGH_RISK
        if customer_missed[cust_id] >= 3:
            stats['risk_status'] = 'HIGH_RISK'
        else:
            stats['risk_status'] = 'NORMAL'

    # 4. Write output files
    # Create output directories if they don't exist
    if output_dir and output_dir != ".":
        os.makedirs(output_dir, exist_ok=True)

    summary_file = os.path.join(output_dir, 'repayment_summary.csv')
    high_risk_file = os.path.join(output_dir, 'high_risk_customers.csv')
    dashboard_file = os.path.join(output_dir, 'risk_dashboard.json')

    # Write repayment_summary.csv
    with open(summary_file, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            'loan_id', 'customer_id', 'loan_amount', 'interest_rate',
            'total_paid', 'missed_payments', 'risk_score', 'risk_status'
        ])
        for stats in active_loan_stats.values():
            writer.writerow([
                stats['loan_id'],
                stats['customer_id'],
                f"{stats['loan_amount']:.2f}" if isinstance(stats['loan_amount'], float) else stats['loan_amount'],
                stats['interest_rate'],
                f"{stats['total_paid']:.2f}",
                stats['missed_payments'],
                stats['risk_score'],
                stats['risk_status']
            ])

    # Write high_risk_customers.csv
    # Sort high risk customers by customer_id for deterministic output
    high_risk_customers.sort(key=lambda x: x['customer_id'])
    with open(high_risk_file, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['customer_id', 'total_missed_payments', 'risk_score', 'risk_status'])
        for cust in high_risk_customers:
            writer.writerow([
                cust['customer_id'],
                cust['total_missed_payments'],
                cust['risk_score'],
                cust['risk_status']
            ])

    # Calculate total amount paid across all active loans
    total_amount_paid = sum(stats['total_paid'] for stats in active_loan_stats.values())
    total_missed_payments = sum(stats['missed_payments'] for stats in active_loan_stats.values())

    # Build dashboard JSON
    dashboard_data = {
        "summary": {
            "total_active_loans": len(active_loan_stats),
            "total_closed_loans_skipped": total_closed_skipped,
            "total_valid_payments_processed": total_valid_payments,
            "total_invalid_payments_rejected": total_rejected,
            "total_amount_paid": round(total_amount_paid, 2),
            "total_missed_payments": total_missed_payments,
            "high_risk_customers_count": len(high_risk_customers)
        },
        "rejection_breakdown": rejection_breakdown
    }

    with open(dashboard_file, mode='w', encoding='utf-8') as f:
        json.dump(dashboard_data, f, indent=2)

    print("Analysis execution completed successfully.")
    print(f"Repayment Summary: {summary_file}")
    print(f"High Risk Customers: {high_risk_file}")
    print(f"Risk Dashboard: {dashboard_file}")

if __name__ == '__main__':
    # Default paths matching project workspace
    master_csv = "loan_master.csv"
    payments_csv = "loan_payments.csv"
    
    if os.path.exists(master_csv):
        run_analysis(master_csv, payments_csv)
    else:
        print(f"Error: {master_csv} not found in current directory.")
