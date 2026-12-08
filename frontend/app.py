"""
Finance Tracker - Streamlit Application Entrypoint
100% Python Frontend for Local-First Personal Finance Tracking.
"""
import hmac
import sys
from pathlib import Path

# Ensure project root and backend dir are in sys.path
root_dir = Path(__file__).resolve().parent.parent
backend_dir = root_dir / "backend"
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

import streamlit as st
from app.database import init_db
from app.price_service import ensure_cash_price
from frontend.views.dashboard import render_dashboard
from frontend.views.data_entry import render_data_entry
from frontend.views.accounts import render_accounts
from frontend.views.backups import render_backups
from app.config import DB_PATH, APP_PASSWORD

# 1. Page Configuration
st.set_page_config(
    page_title="Finance Tracker",
    page_icon="💠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 2. Initialize Database & Cash Price (cached once per server lifecycle)
@st.cache_resource
def _bootstrap_db():
    init_db()
    ensure_cash_price()
    return True

_bootstrap_db()

# 3. Custom Google-Clean Sky Blue CSS
st.markdown("""
<style>
    /* Typography & Canvas */
    html, body, [class*="css"] {
        font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    }

    .stApp {
        background-color: #f8fafc;
    }

    /* Clean spacing below top header */
    .block-container {
        padding-top: 3.6rem;
        padding-bottom: 2.5rem;
        max-width: 1200px;
    }

    /* Elevated White Cards for Metrics */
    [data-testid="stMetric"] {
        background-color: #ffffff;
        border: 1px solid #e2e8f0;
        border-top: 3px solid #38bdf8;
        padding: 16px 20px;
        border-radius: 14px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
    }

    [data-testid="stMetricLabel"] {
        font-size: 0.82rem;
        font-weight: 600;
        color: #64748b;
        text-transform: uppercase;
        letter-spacing: 0.03em;
    }

    [data-testid="stMetricValue"] {
        font-size: 1.75rem;
        font-weight: 700;
        color: #0f172a;
    }

    /* Sky Blue Sidebar */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #f0f9ff 0%, #f8fafc 100%);
        border-right: 1px solid #bae6fd;
    }

    /* Primary Buttons in Sky Blue */
    .stButton > button[kind="primary"] {
        background-color: #0284c7;
        border-color: #0284c7;
        color: #ffffff;
        border-radius: 10px;
        font-weight: 600;
        transition: all 0.15s ease;
    }
    .stButton > button[kind="primary"]:hover {
        background-color: #0369a1;
        border-color: #0369a1;
    }

    .stButton > button[kind="secondary"] {
        background-color: #ffffff;
        border: 1px solid #cbd5e1;
        color: #0f172a;
        border-radius: 10px;
        font-weight: 500;
    }
    .stButton > button[kind="secondary"]:hover {
        border-color: #38bdf8;
        background-color: #f0f9ff;
    }

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        border-bottom: 1px solid #e2e8f0;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px 8px 0 0;
        padding: 8px 16px;
        font-weight: 500;
        color: #475569;
    }
    .stTabs [aria-selected="true"] {
        color: #0284c7 !important;
        border-bottom-color: #0284c7 !important;
    }

    /* Clean Containers / Expanders */
    [data-testid="stExpander"] {
        background-color: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
    }

    /* Reduce stale-element ghosting fade */
    [data-stale="true"] {
        opacity: 0.92 !important;
        transition: none !important;
    }
</style>
""", unsafe_allow_html=True)

# 4. Optional Password / PIN Gate (enabled when APP_PASSWORD is set in .env)
if APP_PASSWORD and not st.session_state.get("authenticated", False):
    _, col_mid, _ = st.columns([1, 1.3, 1])
    with col_mid:
        st.markdown("<div style='height: 2.5rem;'></div>", unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown("### 💠 Finance Tracker")
            st.caption("Enter your password or PIN to unlock your dashboard.")
            with st.form("login_form", clear_on_submit=False):
                entered_pw = st.text_input("Password / PIN", type="password", placeholder="Enter password...")
                submitted = st.form_submit_button("Unlock", type="primary", width="stretch")
                if submitted:
                    if hmac.compare_digest(entered_pw, APP_PASSWORD):
                        st.session_state["authenticated"] = True
                        st.rerun()
                    else:
                        st.error("Incorrect password. Please try again.")
    st.stop()

# 5. Sidebar Navigation
with st.sidebar:
    st.markdown("### 💠 Finance Tracker")
    st.caption("Personal Net Worth & Portfolio")
    st.markdown("---")

    nav_options = [
        "📊 Dashboard",
        "✍️ Data Entry",
        "🏦 Accounts",
        "💾 Backups"
    ]

    if "pending_nav" in st.session_state:
        st.session_state["nav_page"] = st.session_state.pop("pending_nav")
    if "nav_page" not in st.session_state or st.session_state["nav_page"] not in nav_options:
        st.session_state["nav_page"] = nav_options[0]

    selected_page = st.radio(
        "Navigation",
        options=nav_options,
        key="nav_page",
        label_visibility="collapsed"
    )

    st.markdown("---")
    st.caption(f"🗄️ `{DB_PATH.name}` (SQLite WAL)")

    if APP_PASSWORD:
        if st.button("🔒 Lock App", width="stretch"):
            st.session_state["authenticated"] = False
            st.rerun()

# 6. Route to Active View
if selected_page == "📊 Dashboard":
    render_dashboard()
elif selected_page == "✍️ Data Entry":
    render_data_entry()
elif selected_page == "🏦 Accounts":
    render_accounts()
elif selected_page == "💾 Backups":
    render_backups()
