import os
import json
import csv
from datetime import datetime
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Set Streamlit Page Config
st.set_page_config(
    page_title="Loan Repayment Risk & Delinquency Dashboard",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Premium Styling (CSS injection)
st.markdown("""
    <style>
        /* CSS styling for professional banking dashboard */
        .main {
            background-color: #f8f9fa;
        }
        .metric-card {
            background-color: #ffffff;
            border-radius: 8px;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.05);
            padding: 20px;
            border-left: 5px solid #2980b9;
            margin-bottom: 20px;
        }
        .metric-card.green {
            border-left-color: #2ecc71;
        }
        .metric-card.orange {
            border-left-color: #e67e22;
        }
        .metric-card.red {
            border-left-color: #e74c3c;
        }
        .metric-label {
            font-size: 14px;
            color: #7f8c8d;
            font-weight: 600;
            text-transform: uppercase;
        }
        .metric-value {
            font-size: 24px;
            color: #2c3e50;
            font-weight: 700;
            margin-top: 5px;
        }
        .badge {
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: bold;
        }
        .badge-green { background-color: #e8f8f0; color: #2ecc71; }
        .badge-orange { background-color: #fdf2e9; color: #e67e22; }
        .badge-red { background-color: #fdedec; color: #e74c3c; }
        
        .header-title {
            color: #2c3e50;
            font-weight: 800;
            font-size: 32px;
            margin-bottom: 5px;
        }
        .header-subtitle {
            color: #7f8c8d;
            font-size: 16px;
            margin-bottom: 30px;
        }
    </style>
""", unsafe_allow_html=True)

# -------------------------------------------------------------
# Data Loader and Processing functions
# -------------------------------------------------------------
@st.cache_data
def load_and_process_data():
    """
    Loads raw CSVs and computes active loan summaries, historical transaction timelines,
    and validation statistics matching analysis_engine.py rules.
    """
    master_path = "loan_master.csv"
    payments_path = "loan_payments.csv"
    
    if not os.path.exists(master_path):
        st.error(f"Error: Required file '{master_path}' not found in directory.")
        st.stop()
        
    # Read loan master
    master_df = pd.read_csv(master_path)
    # Strip spaces
    for col in master_df.columns:
        if master_df[col].dtype == object:
            master_df[col] = master_df[col].str.strip()
            
    # Convert types
    master_df['loan_amount'] = pd.to_numeric(master_df['loan_amount'])
    master_df['interest_rate'] = pd.to_numeric(master_df['interest_rate'])
    master_df['loan_status'] = master_df['loan_status'].str.upper()

    loans_dict = master_df.set_index('loan_id').to_dict(orient='index')

    # Initialize tracking structures
    active_loan_stats = {}
    for loan_id, details in loans_dict.items():
        if details['loan_status'] == 'ACTIVE':
            active_loan_stats[loan_id] = {
                'loan_id': loan_id,
                'customer_id': details['customer_id'],
                'loan_amount': details['loan_amount'],
                'interest_rate': details['interest_rate'],
                'total_paid': 0.0,
                'missed_payments': 0,
                'risk_score': 0,
                'risk_category': 'LOW',
                'payments': []
            }

    # Tracking metrics for rejections/skips
    total_valid = 0
    total_closed_skipped = 0
    total_rejected = 0
    rejection_breakdown = {
        'missing_loan_master': 0,
        'invalid_date_format': 0,
        'non_positive_amount': 0
    }
    
    valid_payments_list = []

    if os.path.exists(payments_path):
        payments_df = pd.read_csv(payments_path)
        for col in payments_df.columns:
            if payments_df[col].dtype == object:
                payments_df[col] = payments_df[col].str.strip()

        for idx, row in payments_df.iterrows():
            loan_id = row.get('loan_id', '')
            payment_amount_str = row.get('payment_amount', '')
            payment_date_str = row.get('payment_date', '')
            payment_status = str(row.get('payment_status', '')).upper()

            # Rule check 1: Exist in master?
            if loan_id not in loans_dict:
                total_rejected += 1
                rejection_breakdown['missing_loan_master'] += 1
                continue

            # Rule check 2: CLOSED loan skipped
            if loans_dict[loan_id]['loan_status'] == 'CLOSED':
                total_closed_skipped += 1
                continue

            # Rule check 3: Date format
            try:
                p_date = datetime.strptime(str(payment_date_str), '%Y-%m-%d')
            except ValueError:
                total_rejected += 1
                rejection_breakdown['invalid_date_format'] += 1
                continue

            # Rule check 4: Positive amount
            try:
                amount = float(payment_amount_str)
                if amount <= 0:
                    raise ValueError()
            except ValueError:
                total_rejected += 1
                rejection_breakdown['non_positive_amount'] += 1
                continue

            # Valid payment record
            total_valid += 1
            stats = active_loan_stats[loan_id]
            
            payment_record = {
                'payment_id': row.get('payment_id'),
                'loan_id': loan_id,
                'customer_id': stats['customer_id'],
                'payment_amount': amount,
                'payment_date': p_date,
                'payment_status': payment_status
            }
            stats['payments'].append(payment_record)
            valid_payments_list.append(payment_record)

            if payment_status == 'PAID':
                stats['total_paid'] += amount
            elif payment_status == 'MISSED':
                stats['missed_payments'] += 1
                stats['risk_score'] += 1

    # Post process customer risk
    customer_missed = {}
    for stats in active_loan_stats.values():
        cust_id = stats['customer_id']
        customer_missed[cust_id] = customer_missed.get(cust_id, 0) + stats['missed_payments']

    # Update risk category for active loans based on customer totals
    for stats in active_loan_stats.values():
        cust_id = stats['customer_id']
        total_missed = customer_missed[cust_id]
        if total_missed >= 3:
            stats['risk_category'] = 'HIGH'
        elif total_missed > 0:
            stats['risk_category'] = 'MEDIUM'
        else:
            stats['risk_category'] = 'LOW'

    # Build detailed pandas dataframes
    active_loans_df = pd.DataFrame(list(active_loan_stats.values()))
    active_loans_df['outstanding_balance'] = active_loans_df['loan_amount'] - active_loans_df['total_paid']
    active_loans_df['repayment_rate'] = (active_loans_df['total_paid'] / active_loans_df['loan_amount']) * 100

    payments_df = pd.DataFrame(valid_payments_list) if valid_payments_list else pd.DataFrame(columns=[
        'payment_id', 'loan_id', 'customer_id', 'payment_amount', 'payment_date', 'payment_status'
    ])
    
    # Calculate portfolio values
    total_amount_repaid = active_loans_df['total_paid'].sum()
    total_active_loans_count = len(active_loans_df)
    
    dashboard_summary = {
        'total_active_loans': total_active_loans_count,
        'total_closed_loans_skipped': total_closed_skipped,
        'total_valid_payments': total_valid,
        'total_rejected_payments': total_rejected,
        'total_amount_paid': total_amount_repaid,
        'total_missed_payments': active_loans_df['missed_payments'].sum(),
        'high_risk_customers_count': sum(1 for v in customer_missed.values() if v >= 3),
        'rejection_breakdown': rejection_breakdown
    }

    return master_df, active_loans_df, payments_df, dashboard_summary, customer_missed

# Load Data
master_df, active_loans_df, payments_df, dashboard_summary, customer_missed = load_and_process_data()

# -------------------------------------------------------------
# SIDEBAR NAVIGATION
# -------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🏛️ Repayment Analytics")
    st.markdown("---")
    page = st.radio(
        "Navigate Dashboard",
        [
            "📊 Executive Summary",
            "🔍 Customer Search",
            "🚨 Risk & Delinquency",
            "💰 Repayment Analytics",
            "📋 Interactive Reports",
            "🔮 Predictive Insights"
        ]
    )
    st.markdown("---")
    st.info("Banking Risk Engine v1.0.0\nDeveloped by Antigravity")

# Header Section
st.markdown('<div class="header-title">Loan Repayment Risk & Delinquency System</div>', unsafe_allow_html=True)
st.markdown('<div class="header-subtitle">Real-time portfolio management and default prediction model.</div>', unsafe_allow_html=True)

# -------------------------------------------------------------
# PAGE 1: EXECUTIVE SUMMARY
# -------------------------------------------------------------
if page == "📊 Executive Summary":
    # Calculating KPI Values
    total_active = dashboard_summary['total_active_loans']
    total_borrowers = active_loans_df['customer_id'].nunique()
    total_repaid = dashboard_summary['total_amount_paid']
    total_missed = dashboard_summary['total_missed_payments']
    high_risk_count = dashboard_summary['high_risk_customers_count']
    avg_risk_score = active_loans_df['risk_score'].mean()
    
    # Delinquent loans: Loans with >= 1 missed payments
    delinquent_loans_count = sum(1 for x in active_loans_df['missed_payments'] if x > 0)
    delinquency_rate = (delinquent_loans_count / total_active * 100) if total_active > 0 else 0.0
    
    # Portfolio Health: Percentage of loans with no missed payments
    health_score = ((total_active - delinquent_loans_count) / total_active * 100) if total_active > 0 else 100.0

    # KPI Layout
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">Active Loans</div>
                <div class="metric-value">{total_active}</div>
            </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">Total Customers</div>
                <div class="metric-value">{total_borrowers}</div>
            </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
            <div class="metric-card green">
                <div class="metric-label">Total Repaid</div>
                <div class="metric-value">${total_repaid:,.2f}</div>
            </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
            <div class="metric-card red">
                <div class="metric-label">Missed Payments</div>
                <div class="metric-value">{total_missed}</div>
            </div>
        """, unsafe_allow_html=True)

    col5, col6, col7, col8 = st.columns(4)
    with col5:
        st.markdown(f"""
            <div class="metric-card red">
                <div class="metric-label">High-Risk Customers</div>
                <div class="metric-value">{high_risk_count}</div>
            </div>
        """, unsafe_allow_html=True)
    with col6:
        st.markdown(f"""
            <div class="metric-card orange">
                <div class="metric-label">Avg Risk Score</div>
                <div class="metric-value">{avg_risk_score:.2f}</div>
            </div>
        """, unsafe_allow_html=True)
    with col7:
        st.markdown(f"""
            <div class="metric-card orange">
                <div class="metric-label">Delinquency Rate</div>
                <div class="metric-value">{delinquency_rate:.1f}%</div>
            </div>
        """, unsafe_allow_html=True)
    with col8:
        st.markdown(f"""
            <div class="metric-card green">
                <div class="metric-label">Portfolio Health</div>
                <div class="metric-value">{health_score:.1f}%</div>
            </div>
        """, unsafe_allow_html=True)

    st.markdown("### Portfolio Health & Loan Breakdown")
    grid1, grid2 = st.columns([1, 1])

    with grid1:
        # Gauge Chart for Portfolio Health Score
        fig_health = go.Figure(go.Indicator(
            mode="gauge+number",
            value=health_score,
            title={'text': "Portfolio Health Index", 'font': {'size': 20}},
            gauge={
                'axis': {'range': [0, 100]},
                'bar': {'color': "#2ecc71"},
                'steps': [
                    {'range': [0, 50], 'color': "#fdedec"},
                    {'range': [50, 80], 'color': "#fdf2e9"},
                    {'range': [80, 100], 'color': "#e8f8f0"}
                ]
            }
        ))
        fig_health.update_layout(height=350, margin=dict(t=50, b=10, l=10, r=10))
        st.plotly_chart(fig_health, use_container_width=True)

    with grid2:
        # Donut Chart for Active vs Closed Loans
        active_count = len(master_df[master_df['loan_status'] == 'ACTIVE'])
        closed_count = len(master_df[master_df['loan_status'] == 'CLOSED'])
        
        fig_donut = go.Figure(data=[go.Pie(
            labels=['Active Loans', 'Closed Loans'],
            values=[active_count, closed_count],
            hole=.4,
            marker_colors=['#2980b9', '#95a5a6']
        )])
        fig_donut.update_layout(
            title_text="Loan Account Lifecycle Breakdown",
            height=350,
            margin=dict(t=50, b=10, l=10, r=10)
        )
        st.plotly_chart(fig_donut, use_container_width=True)

    # Rejections and data issues breakdown
    st.markdown("### ⚠️ Rejection & Data Quality Metrics")
    col_rej1, col_rej2 = st.columns([1, 2])
    with col_rej1:
        st.write("The validation engine validates transactions according to financial safety standards:")
        st.write("- **Invalid Loan**: Payment loan ID doesn't exist in system.")
        st.write("- **Closed Loan**: Skipped as loan is already closed.")
        st.write("- **Negative/Zero Amount**: Rejected due to non-positive transaction value.")
        st.write("- **Bad Date**: Rejected due to invalid format.")
    with col_rej2:
        rej_data = pd.DataFrame({
            'Category': ['Valid Payments', 'Closed Skipped', 'Rejected Payments'],
            'Count': [
                dashboard_summary['total_valid_payments'],
                dashboard_summary['total_closed_loans_skipped'],
                dashboard_summary['total_rejected_payments']
            ]
        })
        fig_rejections = px.bar(
            rej_data,
            x='Count',
            y='Category',
            orientation='h',
            title="Validation Breakdown (Transactions processed vs skipped/rejected)",
            color='Category',
            color_discrete_map={
                'Valid Payments': '#2ecc71',
                'Closed Skipped': '#95a5a6',
                'Rejected Payments': '#e74c3c'
            }
        )
        fig_rejections.update_layout(height=250, margin=dict(t=40, b=10, l=10, r=10))
        st.plotly_chart(fig_rejections, use_container_width=True)

# -------------------------------------------------------------
# PAGE 2: CUSTOMER SEARCH
# -------------------------------------------------------------
elif page == "🔍 Customer Search":
    st.markdown("### Customer & Loan Lookup Portal")
    
    # Combined search field autocomplete
    search_options = []
    for idx, row in active_loans_df.iterrows():
        search_options.append(f"{row['customer_id']} | {row['loan_id']}")
        
    search_query = st.selectbox("Search by Customer ID or Loan ID", [""] + search_options)

    if search_query:
        selected_cust_id = search_query.split(" | ")[0]
        selected_loan_id = search_query.split(" | ")[1]
        
        loan_record = active_loans_df[
            (active_loans_df['customer_id'] == selected_cust_id) & 
            (active_loans_df['loan_id'] == selected_loan_id)
        ].iloc[0]
        
        col_d1, col_d2 = st.columns([1, 1])
        with col_d1:
            st.markdown("#### General Details")
            st.write(f"**Customer ID:** {loan_record['customer_id']}")
            st.write(f"**Loan ID:** {loan_record['loan_id']}")
            st.write(f"**Interest Rate:** {loan_record['interest_rate']}%")
            
            # Risk badge
            risk_cat = loan_record['risk_category']
            badge_class = "badge-green" if risk_cat == "LOW" else ("badge-orange" if risk_cat == "MEDIUM" else "badge-red")
            st.markdown(f"**Risk Level:** <span class='badge {badge_class}'>{risk_cat} RISK</span>", unsafe_allow_html=True)
            
        with col_d2:
            st.markdown("#### Repayment Overview")
            st.write(f"**Total Loan Amount:** ${loan_record['loan_amount']:,.2f}")
            st.write(f"**Total Amount Paid:** ${loan_record['total_paid']:,.2f}")
            st.write(f"**Outstanding Balance:** ${loan_record['outstanding_balance']:,.2f}")
            st.write(f"**Missed Payments Count:** {loan_record['missed_payments']}")
            st.write(f"**Risk Score (defaulter points):** {loan_record['risk_score']}")

        # Repayment progress bar
        repay_pct = min(loan_record['repayment_rate'], 100.0)
        st.markdown("#### Repayment Rate")
        st.progress(float(repay_pct) / 100.0)
        st.write(f"{repay_pct:.1f}% of the total loan has been repaid.")

        # Display historical payments table
        st.markdown("#### Transaction Timeline")
        hist_payments = payments_df[payments_df['loan_id'] == selected_loan_id]
        if not hist_payments.empty:
            # Sort by date
            hist_payments = hist_payments.sort_values(by='payment_date', ascending=False)
            # Display nicely formatted
            display_hist = hist_payments[['payment_id', 'payment_amount', 'payment_date', 'payment_status']].copy()
            display_hist['payment_date'] = display_hist['payment_date'].dt.strftime('%Y-%m-%d')
            display_hist['payment_amount'] = display_hist['payment_amount'].map(lambda x: f"${x:,.2f}")
            
            # Style status column
            st.dataframe(display_hist, hide_index=True)
        else:
            st.info("No transaction records found for this loan.")
    else:
        st.write("Please select or type a Customer ID / Loan ID to view the full investigation file.")

# -------------------------------------------------------------
# PAGE 3: RISK & DELINQUENCY
# -------------------------------------------------------------
elif page == "🚨 Risk & Delinquency":
    st.markdown("### Risk Analysis & Segment Distribution")

    col_risk1, col_risk2 = st.columns([1, 1])

    with col_risk1:
        # Donut Chart for risk category breakdown
        risk_counts = active_loans_df['risk_category'].value_counts()
        labels = risk_counts.index.tolist()
        values = risk_counts.values.tolist()
        
        # Color coding: Green=LOW, Orange=MEDIUM, Red=HIGH
        colors_map = {'LOW': '#2ecc71', 'MEDIUM': '#e67e22', 'HIGH': '#e74c3c'}
        marker_colors = [colors_map.get(lbl, '#2980b9') for lbl in labels]
        
        fig_risk_donut = go.Figure(data=[go.Pie(
            labels=labels,
            values=values,
            hole=.4,
            marker_colors=marker_colors
        )])
        fig_risk_donut.update_layout(
            title_text="Risk Category Distribution",
            height=350,
            margin=dict(t=50, b=10, l=10, r=10)
        )
        st.plotly_chart(fig_risk_donut, use_container_width=True)

    with col_risk2:
        # Bar Chart of Risk Score by Loan (showing loans with highest risk first)
        top_risk_loans = active_loans_df[active_loans_df['risk_score'] > 0].sort_values(by='risk_score', ascending=False).head(10)
        if not top_risk_loans.empty:
            fig_risk_bar = px.bar(
                top_risk_loans,
                x='loan_id',
                y='risk_score',
                color='risk_category',
                title="Top 10 Active Loans by Risk Score",
                color_discrete_map=colors_map,
                category_orders={'risk_category': ['LOW', 'MEDIUM', 'HIGH']}
            )
            fig_risk_bar.update_layout(height=350, margin=dict(t=50, b=10, l=10, r=10))
            st.plotly_chart(fig_risk_bar, use_container_width=True)
        else:
            st.info("No active loans have a risk score above 0.")

    # Show alerts for customers nearing threshold
    st.markdown("### 🔔 Smart Risk Alerts & Proactive Flags")
    
    nearing_high_risk = active_loans_df[active_loans_df['risk_score'] == 2]
    high_risk_list = active_loans_df[active_loans_df['risk_score'] >= 3]
    
    col_al1, col_al2 = st.columns(2)
    
    with col_al1:
        st.markdown("#### 🟠 Nearing HIGH RISK Threshold (Exactly 2 Missed Payments)")
        if not nearing_high_risk.empty:
            st.warning(f"Found {len(nearing_high_risk)} loans approaching delinquency limit:")
            st.dataframe(
                nearing_high_risk[['loan_id', 'customer_id', 'loan_amount', 'outstanding_balance', 'risk_score']],
                hide_index=True
            )
        else:
            st.success("No active borrowers have exactly 2 missed payments.")
            
    with col_al2:
        st.markdown("#### 🔴 HIGH RISK Delinquent Accounts (3+ Missed Payments)")
        if not high_risk_list.empty:
            st.error(f"Found {len(high_risk_list)} high-risk loans:")
            st.dataframe(
                high_risk_list[['loan_id', 'customer_id', 'loan_amount', 'outstanding_balance', 'risk_score']],
                hide_index=True
            )
        else:
            st.success("No active borrowers are classified as High Risk (3+ missed payments).")

# -------------------------------------------------------------
# PAGE 4: REPAYMENT ANALYTICS
# -------------------------------------------------------------
elif page == "💰 Repayment Analytics":
    st.markdown("### Loan Repayments & Balance Breakdown")
    
    # Financial metrics
    total_portfolio_size = active_loans_df['loan_amount'].sum()
    total_repaid = active_loans_df['total_paid'].sum()
    total_outstanding = active_loans_df['outstanding_balance'].sum()
    avg_repay_rate = active_loans_df['repayment_rate'].mean()
    
    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    col_m1.metric("Active Portfolio Size", f"${total_portfolio_size:,.2f}")
    col_m2.metric("Total Repaid", f"${total_repaid:,.2f}")
    col_m3.metric("Outstanding Balance", f"${total_outstanding:,.2f}")
    col_m4.metric("Avg Repayment Rate", f"{avg_repay_rate:.1f}%")

    col_rep_c1, col_rep_c2 = st.columns([1, 1])

    with col_rep_c1:
        # Paid vs Outstanding Stacked Bar
        repay_breakdown = pd.DataFrame({
            'Status': ['Total Paid Amount', 'Outstanding Balance'],
            'Amount': [total_repaid, total_outstanding]
        })
        fig_repay_pie = px.pie(
            repay_breakdown,
            names='Status',
            values='Amount',
            title='Portfolio Paid vs. Outstanding Balance',
            color='Status',
            color_discrete_map={'Total Paid Amount': '#2ecc71', 'Outstanding Balance': '#2980b9'},
            hole=0.4
        )
        fig_repay_pie.update_layout(height=350, margin=dict(t=50, b=10, l=10, r=10))
        st.plotly_chart(fig_repay_pie, use_container_width=True)

    with col_rep_c2:
        # Repayment Trend Over Time (Aggregating transactions by date)
        if not payments_df.empty:
            timeline_df = payments_df[payments_df['payment_status'] == 'PAID'].groupby('payment_date')['payment_amount'].sum().reset_index()
            timeline_df = timeline_df.sort_values(by='payment_date')
            timeline_df['Cumulative Paid'] = timeline_df['payment_amount'].cumsum()
            
            fig_timeline = px.line(
                timeline_df,
                x='payment_date',
                y='Cumulative Paid',
                title='Cumulative Repayments Timeline (PAID Transactions)',
                markers=True
            )
            fig_timeline.update_layout(height=350, margin=dict(t=50, b=10, l=10, r=10))
            st.plotly_chart(fig_timeline, use_container_width=True)
        else:
            st.info("No transaction data available to plot repayment trend.")

    # Leaderboards
    st.markdown("### Portfolio Leaderboards")
    col_l1, col_l2 = st.columns(2)
    
    with col_l1:
        st.markdown("#### 🌟 Top Repaying Borrowers (Most Paid)")
        top_repaying = active_loans_df.sort_values(by='total_paid', ascending=False).head(5)
        st.dataframe(
            top_repaying[['customer_id', 'loan_id', 'loan_amount', 'total_paid', 'repayment_rate']],
            hide_index=True
        )
        
    with col_l2:
        st.markdown("#### ⚠️ Highest Outstanding Balance Accounts")
        top_debtors = active_loans_df.sort_values(by='outstanding_balance', ascending=False).head(5)
        st.dataframe(
            top_debtors[['customer_id', 'loan_id', 'loan_amount', 'outstanding_balance', 'repayment_rate']],
            hide_index=True
        )

# -------------------------------------------------------------
# PAGE 5: INTERACTIVE REPORTS
# -------------------------------------------------------------
elif page == "📋 Interactive Reports":
    st.markdown("### Repayment Summary Ledger")
    
    # Filter controls in a row
    st.markdown("#### Report Filters")
    col_f1, col_f2, col_f3 = st.columns(3)
    
    with col_f1:
        risk_filter = st.multiselect("Risk Categories", ['LOW', 'MEDIUM', 'HIGH'], default=['LOW', 'MEDIUM', 'HIGH'])
    with col_f2:
        # Sliders for Loan Amount
        min_amt = float(active_loans_df['loan_amount'].min())
        max_amt = float(active_loans_df['loan_amount'].max())
        amount_range = st.slider("Loan Amount Range ($)", min_amt, max_amt, (min_amt, max_amt))
    with col_f3:
        # Sliders for Outstanding Balance
        min_out = float(active_loans_df['outstanding_balance'].min())
        max_out = float(active_loans_df['outstanding_balance'].max())
        outstanding_range = st.slider("Outstanding Balance Range ($)", min_out, max_out, (min_out, max_out))

    # Apply filters
    filtered_df = active_loans_df[
        (active_loans_df['risk_category'].isin(risk_filter)) &
        (active_loans_df['loan_amount'].between(amount_range[0], amount_range[1])) &
        (active_loans_df['outstanding_balance'].between(outstanding_range[0], outstanding_range[1]))
    ]
    
    # Sorting column and order selection
    st.markdown("---")
    col_s1, col_s2 = st.columns(2)
    with col_s1:
        sort_col = st.selectbox(
            "Sort Report By", 
            ['loan_id', 'loan_amount', 'total_paid', 'outstanding_balance', 'missed_payments', 'risk_score', 'repayment_rate']
        )
    with col_s2:
        sort_order = st.radio("Sorting Order", ["Ascending", "Descending"], horizontal=True)
    
    ascending_bool = (sort_order == "Ascending")
    filtered_df = filtered_df.sort_values(by=sort_col, ascending=ascending_bool)

    # Format values for display
    display_df = filtered_df.copy()
    display_df['loan_amount'] = display_df['loan_amount'].map(lambda x: f"${x:,.2f}")
    display_df['total_paid'] = display_df['total_paid'].map(lambda x: f"${x:,.2f}")
    display_df['outstanding_balance'] = display_df['outstanding_balance'].map(lambda x: f"${x:,.2f}")
    display_df['repayment_rate'] = display_df['repayment_rate'].map(lambda x: f"{x:.1f}%")

    st.write(f"Showing {len(display_df)} active loan records matching the criteria.")
    st.dataframe(display_df[['loan_id', 'customer_id', 'loan_amount', 'interest_rate', 'total_paid', 'outstanding_balance', 'missed_payments', 'risk_score', 'risk_category', 'repayment_rate']], hide_index=True)

    # Export control
    csv_data = filtered_df[['loan_id', 'customer_id', 'loan_amount', 'interest_rate', 'total_paid', 'outstanding_balance', 'missed_payments', 'risk_score', 'risk_category']].to_csv(index=False)
    st.download_button(
        label="📥 Export Report as CSV",
        data=csv_data,
        file_name="repayment_summary_filtered.csv",
        mime="text/csv"
    )

# -------------------------------------------------------------
# PAGE 6: PREDICTIVE INSIGHTS
# -------------------------------------------------------------
elif page == "🔮 Predictive Insights":
    st.markdown("### Default Forecasting & Portfolio Risk Projection")
    
    st.write("Using transaction delinquency states to calculate probability parameters:")
    st.write("- **0 Missed Payments**: Healthy state (Base 5% Default risk projection).")
    st.write("- **1 Missed Payment**: Early delinquency warning (25% Default risk projection).")
    st.write("- **2 Missed Payments**: Severe warning state (60% Default risk projection).")
    st.write("- **3+ Missed Payments**: High-risk / default-nearing state (95% default risk projection).")

    # Add default probability metric to active loans
    predicted_df = active_loans_df.copy()
    
    def calculate_default_prob(missed):
        if missed == 0: return 5.0
        elif missed == 1: return 25.0
        elif missed == 2: return 60.0
        else: return 95.0
        
    predicted_df['default_probability_pct'] = predicted_df['missed_payments'].apply(calculate_default_prob)
    predicted_df['expected_loss'] = (predicted_df['outstanding_balance'] * (predicted_df['default_probability_pct'] / 100.0))

    # Calculate portfolio values
    total_exp_loss = predicted_df['expected_loss'].sum()
    avg_default_prob = predicted_df['default_probability_pct'].mean()
    
    col_p1, col_p2 = st.columns(2)
    col_p1.metric("Projected Portfolio Expected Loss (EL)", f"${total_exp_loss:,.2f}")
    col_p2.metric("Average Portfolio Delinquency Risk", f"{avg_default_prob:.1f}%")

    # Visualizing high default risk list
    st.markdown("### Highest Expected Loss Accounts")
    top_el_df = predicted_df[predicted_df['expected_loss'] > 0].sort_values(by='expected_loss', ascending=False).head(10)
    
    if not top_el_df.empty:
        fig_el = px.bar(
            top_el_df,
            x='loan_id',
            y='expected_loss',
            color='risk_category',
            title='Top 10 Loans by Expected Loss (Outstanding Balance * Probability of Default)',
            color_discrete_map={'LOW': '#2ecc71', 'MEDIUM': '#e67e22', 'HIGH': '#e74c3c'},
            labels={'expected_loss': 'Expected Loss ($)', 'loan_id': 'Loan ID'}
        )
        st.plotly_chart(fig_el, use_container_width=True)
        
        # Table of top expected loss
        display_el = top_el_df.copy()
        display_el['loan_amount'] = display_el['loan_amount'].map(lambda x: f"${x:,.2f}")
        display_el['outstanding_balance'] = display_el['outstanding_balance'].map(lambda x: f"${x:,.2f}")
        display_el['expected_loss'] = display_el['expected_loss'].map(lambda x: f"${x:,.2f}")
        display_el['default_probability_pct'] = display_el['default_probability_pct'].map(lambda x: f"{x:.1f}%")
        
        st.dataframe(
            display_el[['loan_id', 'customer_id', 'loan_amount', 'outstanding_balance', 'missed_payments', 'default_probability_pct', 'expected_loss']],
            hide_index=True
        )
    else:
        st.success("All active accounts are fully paid or have no delinquency markers.")
