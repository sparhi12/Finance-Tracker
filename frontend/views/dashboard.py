"""
Dashboard View: Clean Google-style financial overview, cached analytics, and Sky Blue charts.
"""
import datetime
import streamlit as st
from app.engine import reconstruct_time_series
from app.price_service import startup_price_sync
from frontend.utils.formatters import format_currency, format_percent
from frontend.utils.charts import (
    create_net_worth_chart,
    create_asset_allocation_chart,
    create_attribution_chart
)

PLOTLY_CONFIG = {"displayModeBar": False}

@st.cache_data(ttl=60, show_spinner=False)
def _cached_analytics(calc_range: str, start_date_str, end_date_str):
    return reconstruct_time_series(calc_range, start_date_str, end_date_str)

def render_dashboard():
    st.markdown("## Net Worth Overview")

    # 1. Controls Bar
    c1, c2, c3 = st.columns([2.2, 1.2, 1])

    with c1:
        range_options = ["1M", "3M", "YTD", "1Y", "ALL", "Custom"]
        selected_range = st.segmented_control(
            "Time Range",
            options=range_options,
            default="3M",
            label_visibility="collapsed"
        ) if hasattr(st, "segmented_control") else st.radio(
            "Time Range",
            options=range_options,
            index=1,
            horizontal=True,
            label_visibility="collapsed"
        )
        if not selected_range:
            selected_range = "3M"

    start_date_str = None
    end_date_str = None
    if selected_range == "Custom":
        col_s, col_e = st.columns(2)
        with col_s:
            s_date = st.date_input("Start Date", value=datetime.date.today() - datetime.timedelta(days=90))
            start_date_str = s_date.isoformat()
        with col_e:
            e_date = st.date_input("End Date", value=datetime.date.today())
            end_date_str = e_date.isoformat()
        calc_range = "custom"
    else:
        calc_range = selected_range

    with c2:
        chart_metric = st.selectbox(
            "Chart Metric",
            options=["Net Worth", "Assets vs Liabilities"],
            index=0,
            label_visibility="collapsed"
        )

    with c3:
        if st.button("🔄 Sync Prices", width="stretch", help="Fetch latest ticker closing prices"):
            with st.spinner("Syncing market prices..."):
                try:
                    startup_price_sync()
                    st.cache_data.clear()
                    st.toast("Market prices updated!", icon="✅")
                    st.rerun()
                except Exception as e:
                    st.warning(f"Price sync warning: {e}")

    # Fetch cached analytics
    analytics = _cached_analytics(calc_range, start_date_str, end_date_str)
    summary = analytics.get("summary", {})
    daily_history = analytics.get("daily_history", [])
    attribution = analytics.get("attribution", {})
    accounts = analytics.get("accounts", [])

    current_nw = summary.get("current_net_worth", 0.0)
    start_nw = summary.get("start_net_worth", 0.0)
    chg_dollars = summary.get("period_change_dollars", 0.0)
    chg_pct = summary.get("period_change_percent", 0.0)
    total_assets = summary.get("total_assets", 0.0)
    total_liabilities = summary.get("total_liabilities", 0.0)
    asset_allocation = summary.get("asset_allocation", {})

    # 2. Key Metrics Row
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric(
            label="Net Worth",
            value=format_currency(current_nw, 0),
            delta=f"{format_currency(chg_dollars, 0)} ({format_percent(chg_pct)})"
        )
    with m2:
        st.metric(
            label="Total Assets",
            value=format_currency(total_assets, 0)
        )
    with m3:
        st.metric(
            label="Total Liabilities",
            value=format_currency(total_liabilities, 0)
        )
    with m4:
        st.metric(
            label=f"Period Start ({calc_range})",
            value=format_currency(start_nw, 0)
        )

    # 3. Main Interactive Chart Card
    with st.container(border=True):
        metric_key = "net_worth" if chart_metric == "Net Worth" else "assets_liabilities"
        fig_nw = create_net_worth_chart(daily_history, metric=metric_key)
        st.plotly_chart(fig_nw, width="stretch", config=PLOTLY_CONFIG)

    # 4. Asset Allocation & Attribution Cards
    col_alloc, col_attr = st.columns(2)

    with col_alloc:
        with st.container(border=True):
            st.markdown("#### Asset Allocation")
            fig_pie = create_asset_allocation_chart(asset_allocation)
            st.plotly_chart(fig_pie, width="stretch", config=PLOTLY_CONFIG)

            cash_info = asset_allocation.get("cash", {})
            eq_info = asset_allocation.get("equities", {})
            debt_info = asset_allocation.get("debt", {})

            a1, a2, a3 = st.columns(3)
            a1.caption(f"🩵 **Cash**\n{format_currency(cash_info.get('amount', 0))} ({cash_info.get('percent', 0):.0f}%)")
            a2.caption(f"💙 **Equities**\n{format_currency(eq_info.get('amount', 0))} ({eq_info.get('percent', 0):.0f}%)")
            a3.caption(f"🩷 **Debt**\n{format_currency(abs(debt_info.get('amount', 0)))} ({debt_info.get('percent', 0):.0f}%)")

    with col_attr:
        with st.container(border=True):
            st.markdown("#### Period Change Drivers")
            fig_attr = create_attribution_chart(attribution)
            st.plotly_chart(fig_attr, width="stretch", config=PLOTLY_CONFIG)

            mkt = attribution.get("market_movement_dollars", 0.0)
            inf = attribution.get("net_share_additions_dollars", 0.0)
            cfl = attribution.get("cash_flow_dollars", 0.0)
            crd = attribution.get("credit_debt_change_dollars", 0.0)
            st.caption(f"Market `{format_currency(mkt)}` • Inflows `{format_currency(inf)}` • Cash `{format_currency(cfl)}` • Debt `{format_currency(crd)}`")

    # 5. Accounts Breakdown
    st.markdown("#### Accounts")
    latest_acc_balances = daily_history[-1].get("account_balances", {}) if daily_history else {}
    cash_accs = [a for a in accounts if a["type"] == "CASH"]
    brok_accs = [a for a in accounts if a["type"] == "BROKERAGE"]
    cred_accs = [a for a in accounts if a["type"] == "CREDIT"]

    acc_tab1, acc_tab2, acc_tab3 = st.tabs([
        f"Cash ({len(cash_accs)})",
        f"Brokerage ({len(brok_accs)})",
        f"Credit ({len(cred_accs)})"
    ])

    def _render_account_rows(acc_list, btn_label, prefix, is_debt=False):
        if not acc_list:
            st.info("No accounts in this category yet. Add one in the Accounts tab.")
            return
        for a in acc_list:
            bal = latest_acc_balances.get(a["id"], 0.0)
            with st.container(border=True):
                ac1, ac2, ac3 = st.columns([3, 2, 1.5])
                with ac1:
                    st.markdown(f"**{a['name']}**")
                    st.caption(a["institution"])
                with ac2:
                    color = "#e11d48" if is_debt and bal < 0 else "#0f172a"
                    st.markdown(f"<div style='font-size:1.25rem; font-weight:700; color:{color}; padding-top:4px;'>{format_currency(bal, 2)}</div>", unsafe_allow_html=True)
                with ac3:
                    if st.button(btn_label, key=f"{prefix}_{a['id']}", width="stretch"):
                        st.session_state["pending_nav"] = "✍️ Data Entry"
                        st.session_state["target_account_id"] = a["id"]
                        st.rerun()

    with acc_tab1:
        _render_account_rows(cash_accs, "Update Balance", "btn_cash")
    with acc_tab2:
        _render_account_rows(brok_accs, "Update Holdings", "btn_brok")
    with acc_tab3:
        _render_account_rows(cred_accs, "Update Balance", "btn_cred", is_debt=True)
