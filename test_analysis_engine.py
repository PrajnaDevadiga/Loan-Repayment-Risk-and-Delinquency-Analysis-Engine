import unittest
import os
import csv
import json
import tempfile
import shutil
from analysis_engine import parse_date, parse_amount, run_analysis

class TestAnalysisEngine(unittest.TestCase):
    def setUp(self):
        # Create a temporary directory for each test's output and input files
        self.test_dir = tempfile.mkdtemp()
        self.master_path = os.path.join(self.test_dir, 'loan_master.csv')
        self.payments_path = os.path.join(self.test_dir, 'loan_payments.csv')

    def tearDown(self):
        # Clean up the directory after test run
        shutil.rmtree(self.test_dir)

    def write_csv(self, path, headers, rows):
        with open(path, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(rows)

    def test_parse_date_valid(self):
        # Test valid date format
        dt = parse_date("2025-09-02")
        self.assertEqual(dt.year, 2025)
        self.assertEqual(dt.month, 9)
        self.assertEqual(dt.day, 2)

    def test_parse_date_invalid(self):
        # Test invalid date format raises ValueError
        with self.assertRaises(ValueError):
            parse_date("invalid-date")
        with self.assertRaises(ValueError):
            parse_date("02-09-2025")

    def test_parse_amount_valid(self):
        # Test valid positive amount
        amount = parse_amount("120.50")
        self.assertEqual(amount, 120.50)

    def test_parse_amount_invalid(self):
        # Test zero or negative amount raises ValueError
        with self.assertRaises(ValueError):
            parse_amount("0")
        with self.assertRaises(ValueError):
            parse_amount("-10.50")
        with self.assertRaises(ValueError):
            parse_amount("not_a_number")

    def test_invalid_loan_rejected(self):
        # Write master loan (LN001 is active)
        self.write_csv(self.master_path, 
                       ['loan_id', 'customer_id', 'loan_amount', 'interest_rate', 'loan_status'],
                       [['LN001', 'CUST001', '5000', '10', 'ACTIVE']])
        
        # Payment has LN002 (doesn't exist in master)
        self.write_csv(self.payments_path,
                       ['payment_id', 'loan_id', 'payment_amount', 'payment_date', 'payment_status'],
                       [['PAY001', 'LN002', '100', '2025-09-01', 'PAID']])
        
        run_analysis(self.master_path, self.payments_path, self.test_dir)
        
        # Load dashboard to verify rejection
        with open(os.path.join(self.test_dir, 'risk_dashboard.json'), 'r') as f:
            dashboard = json.load(f)
        
        self.assertEqual(dashboard['summary']['total_invalid_payments_rejected'], 1)
        self.assertEqual(dashboard['rejection_breakdown']['missing_loan_master'], 1)

    def test_closed_loan_skipped(self):
        # Write master loan (LN001 is CLOSED)
        self.write_csv(self.master_path, 
                       ['loan_id', 'customer_id', 'loan_amount', 'interest_rate', 'loan_status'],
                       [['LN001', 'CUST001', '5000', '10', 'CLOSED']])
        
        # Payment for LN001
        self.write_csv(self.payments_path,
                       ['payment_id', 'loan_id', 'payment_amount', 'payment_date', 'payment_status'],
                       [['PAY001', 'LN001', '100', '2025-09-01', 'PAID']])
        
        run_analysis(self.master_path, self.payments_path, self.test_dir)
        
        with open(os.path.join(self.test_dir, 'risk_dashboard.json'), 'r') as f:
            dashboard = json.load(f)
            
        # Verify the loan is skipped (not processed, not rejected as invalid, but skipped)
        self.assertEqual(dashboard['summary']['total_closed_loans_skipped'], 1)
        self.assertEqual(dashboard['summary']['total_invalid_payments_rejected'], 0)
        self.assertEqual(dashboard['summary']['total_valid_payments_processed'], 0)

    def test_invalid_date_rejected(self):
        # Write master loan (LN001 is ACTIVE)
        self.write_csv(self.master_path, 
                       ['loan_id', 'customer_id', 'loan_amount', 'interest_rate', 'loan_status'],
                       [['LN001', 'CUST001', '5000', '10', 'ACTIVE']])
        
        # Payment has invalid date format
        self.write_csv(self.payments_path,
                       ['payment_id', 'loan_id', 'payment_amount', 'payment_date', 'payment_status'],
                       [['PAY001', 'LN001', '100', 'invalid_date', 'PAID']])
        
        run_analysis(self.master_path, self.payments_path, self.test_dir)
        
        with open(os.path.join(self.test_dir, 'risk_dashboard.json'), 'r') as f:
            dashboard = json.load(f)
            
        self.assertEqual(dashboard['summary']['total_invalid_payments_rejected'], 1)
        self.assertEqual(dashboard['rejection_breakdown']['invalid_date_format'], 1)

    def test_negative_payment_rejected(self):
        # Write master loan (LN001 is ACTIVE)
        self.write_csv(self.master_path, 
                       ['loan_id', 'customer_id', 'loan_amount', 'interest_rate', 'loan_status'],
                       [['LN001', 'CUST001', '5000', '10', 'ACTIVE']])
        
        # Payment has negative and zero amounts
        self.write_csv(self.payments_path,
                       ['payment_id', 'loan_id', 'payment_amount', 'payment_date', 'payment_status'],
                       [['PAY001', 'LN001', '-100', '2025-09-01', 'PAID'],
                        ['PAY002', 'LN001', '0', '2025-09-02', 'PAID']])
        
        run_analysis(self.master_path, self.payments_path, self.test_dir)
        
        with open(os.path.join(self.test_dir, 'risk_dashboard.json'), 'r') as f:
            dashboard = json.load(f)
            
        self.assertEqual(dashboard['summary']['total_invalid_payments_rejected'], 2)
        self.assertEqual(dashboard['rejection_breakdown']['non_positive_amount'], 2)

    def test_missed_payment_count(self):
        # Write master loan (LN001 is ACTIVE)
        self.write_csv(self.master_path, 
                       ['loan_id', 'customer_id', 'loan_amount', 'interest_rate', 'loan_status'],
                       [['LN001', 'CUST001', '5000', '10', 'ACTIVE']])
        
        # Write payments with 2 missed payments and 1 paid
        self.write_csv(self.payments_path,
                       ['payment_id', 'loan_id', 'payment_amount', 'payment_date', 'payment_status'],
                       [['PAY001', 'LN001', '100', '2025-09-01', 'MISSED'],
                        ['PAY002', 'LN001', '100', '2025-09-02', 'MISSED'],
                        ['PAY003', 'LN001', '150', '2025-09-03', 'PAID']])
        
        run_analysis(self.master_path, self.payments_path, self.test_dir)
        
        # Check repayment_summary.csv
        summary_rows = []
        with open(os.path.join(self.test_dir, 'repayment_summary.csv'), mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                summary_rows.append(row)
                
        self.assertEqual(len(summary_rows), 1)
        self.assertEqual(summary_rows[0]['loan_id'], 'LN001')
        self.assertEqual(int(summary_rows[0]['missed_payments']), 2)
        self.assertEqual(int(summary_rows[0]['risk_score']), 2)
        self.assertEqual(summary_rows[0]['risk_status'], 'NORMAL')

    def test_high_risk_customer_detection(self):
        # Write master loan (LN001 is ACTIVE, LN002 is ACTIVE for the same customer CUST001)
        self.write_csv(self.master_path, 
                       ['loan_id', 'customer_id', 'loan_amount', 'interest_rate', 'loan_status'],
                       [['LN001', 'CUST001', '5000', '10', 'ACTIVE'],
                        ['LN002', 'CUST001', '10000', '12', 'ACTIVE']])
        
        # Write payments such that customer has 3 missed payments in total (2 on LN001, 1 on LN002)
        self.write_csv(self.payments_path,
                       ['payment_id', 'loan_id', 'payment_amount', 'payment_date', 'payment_status'],
                       [['PAY001', 'LN001', '100', '2025-09-01', 'MISSED'],
                        ['PAY002', 'LN001', '100', '2025-09-02', 'MISSED'],
                        ['PAY003', 'LN002', '200', '2025-09-03', 'MISSED']])
        
        run_analysis(self.master_path, self.payments_path, self.test_dir)
        
        # Check high_risk_customers.csv
        high_risk_rows = []
        with open(os.path.join(self.test_dir, 'high_risk_customers.csv'), mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                high_risk_rows.append(row)
                
        self.assertEqual(len(high_risk_rows), 1)
        self.assertEqual(high_risk_rows[0]['customer_id'], 'CUST001')
        self.assertEqual(int(high_risk_rows[0]['total_missed_payments']), 3)
        self.assertEqual(high_risk_rows[0]['risk_status'], 'HIGH_RISK')
        
        # Check repayment_summary.csv: both active loans for CUST001 should be flagged as HIGH_RISK
        summary_rows = []
        with open(os.path.join(self.test_dir, 'repayment_summary.csv'), mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                summary_rows.append(row)
        
        self.assertEqual(len(summary_rows), 2)
        for row in summary_rows:
            self.assertEqual(row['risk_status'], 'HIGH_RISK')

    def test_total_paid_calculation(self):
        # Write master loan (LN001 is ACTIVE)
        self.write_csv(self.master_path, 
                       ['loan_id', 'customer_id', 'loan_amount', 'interest_rate', 'loan_status'],
                       [['LN001', 'CUST001', '5000', '10', 'ACTIVE']])
        
        # Write payments: 2 paid and 1 missed
        self.write_csv(self.payments_path,
                       ['payment_id', 'loan_id', 'payment_amount', 'payment_date', 'payment_status'],
                       [['PAY001', 'LN001', '100.50', '2025-09-01', 'PAID'],
                        ['PAY002', 'LN001', '250.75', '2025-09-02', 'PAID'],
                        ['PAY003', 'LN001', '150.00', '2025-09-03', 'MISSED']])
        
        run_analysis(self.master_path, self.payments_path, self.test_dir)
        
        # Check repayment_summary.csv
        summary_rows = []
        with open(os.path.join(self.test_dir, 'repayment_summary.csv'), mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                summary_rows.append(row)
                
        self.assertEqual(len(summary_rows), 1)
        self.assertEqual(float(summary_rows[0]['total_paid']), 351.25)

if __name__ == '__main__':
    unittest.main()
