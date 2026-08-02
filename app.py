import streamlit as st
import pandas as pd
import sqlite3
import json

# Page Configuration
st.set_page_config(
    page_title="Veritas Claims - Operational UI",
    page_icon="🏥",
    layout="wide"
)

DB_PATH = "veritas_claims.db"

def get_db_connection():
    return sqlite3.connect(DB_PATH)

# =====================================================================
# DATA LOADING HELPERS
# =====================================================================
@st.cache_data(ttl=5)
def load_data():
    conn = get_db_connection()
    try:
        claims_df = pd.read_sql_query("SELECT * FROM canonical_claims", conn)
    except Exception:
        claims_df = pd.DataFrame()

    try:
        errors_df = pd.read_sql_query("SELECT * FROM error_logs", conn)
    except Exception:
        errors_df = pd.DataFrame()

    try:
        demographics_df = pd.read_sql_query("SELECT * FROM patient_demographics", conn)
    except Exception:
        demographics_df = pd.DataFrame()

    conn.close()
    return claims_df, errors_df, demographics_df

claims_df, errors_df, demographics_df = load_data()

# Header
st.title("🏥 Veritas Claims - Operational Management Dashboard")
st.markdown("Real-time monitoring, clinical review queue, and data quality analytics.")
st.divider()

# Navigation Tabs
tab1, tab2, tab3, tab4 = st.tabs([
    "📊 Pipeline Dashboard (FR-5.1)",
    "🚩 Flagged Records Review (FR-5.3)",
    "🔍 Record Inspector (FR-5.2)",
    "📈 Clinic-Level Summary (FR-5.4)"
])


# =====================================================================
# FR-5.1: PIPELINE DASHBOARD
# =====================================================================
with tab1:
    st.header("Daily Ingestion & Operational Stats")

    # High-level KPIs
    total_processed_tests = len(claims_df) if not claims_df.empty else 0
    total_failed_files = len(errors_df) if not errors_df.empty else 0
    
    if not claims_df.empty:
        total_unique_files = claims_df['source_file'].nunique()
        flagged_records = claims_df[claims_df['Test_Name_Analytics'].isin(['Outlier', 'Above Range', 'Below Range', 'Invalid'])]
        total_flagged = len(flagged_records)
        outlier_count = len(claims_df[claims_df['Test_Name_Analytics'] == 'Outlier'])
    else:
        total_unique_files = 0
        total_flagged = 0
        outlier_count = 0

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("📁 Total Files Ingested", total_unique_files)
    col2.metric("✅ Processed Test Records", total_processed_tests)
    col3.metric("⚠️ Total Flagged Records", total_flagged)
    col4.metric("🚨 Critical Outliers", outlier_count)
    col5.metric("❌ Failed Files (Dead-Letter)", total_failed_files)

    st.subheader("Analytics Classification Breakdown")
    if not claims_df.empty:
        analytics_counts = claims_df['Test_Name_Analytics'].value_counts().reset_index()
        analytics_counts.columns = ['Analytics Flag', 'Record Count']
        
        col_chart, col_table = st.columns([2, 1])
        with col_chart:
            st.bar_chart(analytics_counts.set_index('Analytics Flag'))
        with col_table:
            st.dataframe(analytics_counts, use_container_width=True)
    else:
        st.info("No claim records found in database. Please run `python pipeline.py` first.")


# =====================================================================
# FR-5.3: FLAGGED RECORDS REVIEW QUEUE
# =====================================================================
with tab2:
    st.header("Ops Team Review Queue")
    st.markdown("Filter and inspect lab tests that triggered validation warnings or clinical outliers.")

    if not claims_df.empty:
        # Filter options
        flag_options = ["All Flagged", "Outlier", "Above Range", "Below Range", "Invalid"]
        selected_flag = st.selectbox("Filter Queue by Status:", flag_options)

        if selected_flag == "All Flagged":
            queue_df = claims_df[claims_df['Test_Name_Analytics'].isin(['Outlier', 'Above Range', 'Below Range', 'Invalid'])]
        else:
            queue_df = claims_df[claims_df['Test_Name_Analytics'] == selected_flag]

        st.warning(f"Total Action Items in Queue: {len(queue_df)}")
        
        display_cols = [
            "id", "source_file", "traceId", "Test_Name", 
            "Test_Name_Result", "Test_Name_Unit", "Test_Name_Range", "Test_Name_Analytics"
        ]
        
        st.dataframe(
            queue_df[display_cols],
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("Queue is empty.")


# =====================================================================
# FR-5.2: RECORD INSPECTOR (RAW vs. STANDARDISED)
# =====================================================================
with tab3:
    st.header("Patient Record Inspector")
    st.markdown("Inspect standardized outputs side-by-side with original audit raw JSON data.")

    if not claims_df.empty:
        # Search controls
        search_file = st.selectbox(
            "Select Source File to Inspect:", 
            options=claims_df['source_file'].unique()
        )

        selected_records = claims_df[claims_df['source_file'] == search_file]
        
        st.subheader(f"Inspecting File: `{search_file}`")
        
        col_left, col_right = st.columns(2)

        with col_left:
            st.subheader("📋 Standardized Canonical Outputs")
            st.dataframe(
                selected_records[[
                    "Test_Name", "Test_Name_Result", "Test_Name_Unit", 
                    "Test_Name_Range", "Test_Name_Analytics"
                ]],
                use_container_width=True,
                hide_index=True
            )

        with col_right:
            st.subheader("📄 Raw Audit JSON")
            if not selected_records.empty and "raw_json" in selected_records.columns:
                raw_json_str = selected_records.iloc[0]["raw_json"]
                try:
                    parsed_json = json.loads(raw_json_str)
                    st.json(parsed_json)
                except Exception:
                    st.code(raw_json_str, language="json")
            else:
                st.info("No raw JSON found for this record.")
    else:
        st.info("No records available to inspect.")


# =====================================================================
# FR-5.4: CLINIC-LEVEL SUMMARY & QUALITY METRICS
# =====================================================================
with tab4:
    st.header("Clinic Data Quality Metrics")
    st.markdown("Quality metrics categorized per clinic source file.")

    if not claims_df.empty:
        clinic_stats = []

        for source_file, group in claims_df.groupby("source_file"):
            total_tests = len(group)
            outliers = len(group[group['Test_Name_Analytics'] == 'Outlier'])
            invalid_count = len(group[group['Test_Name_Analytics'] == 'Invalid'])
            out_of_range = len(group[group['Test_Name_Analytics'].isin(['Above Range', 'Below Range'])])
            
            error_rate = ((outliers + invalid_count) / total_tests) * 100 if total_tests > 0 else 0

            clinic_stats.append({
                "Clinic / Source File": source_file,
                "Total Tests": total_tests,
                "Outliers": outliers,
                "Invalid/Non-Numeric": invalid_count,
                "Out of Range": out_of_range,
                "Error/Outlier Rate (%)": f"{error_rate:.2f}%"
            })

        metrics_df = pd.DataFrame(clinic_stats)
        st.dataframe(metrics_df, use_container_width=True, hide_index=True)

        # Dead-Letter store review
        if not errors_df.empty:
            st.subheader("❌ Dead-Letter Store / Failed Ingestion Files")
            st.dataframe(errors_df, use_container_width=True, hide_index=True)
    else:
        st.info("No clinic quality metrics available.")