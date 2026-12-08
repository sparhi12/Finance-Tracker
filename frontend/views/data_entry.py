"""
Data Entry View: Fast, zero-lag balance entry, st.data_editor stock holdings, and CSV import.
"""
import datetime
import threading
import pandas as pd
import streamlit as st
from app.database import get_db
from app.price_service import lookup_cached_price, fetch_and_cache_ticker_prices
from frontend.utils.formatters import format_currency

def _bg_fetch_prices(tickers):
    try:
        fetch_and_cache_ticker_prices(tickers)
    except Exception:
        pass

def render_data_entry():
    st.markdown("## Data Entry")

    with get_db(is_write=False) as conn:
        accounts = conn.execute(
            "SELECT id, name, type, institution FROM accounts WHERE is_active = 1 ORDER BY type ASC, name ASC"
        ).fetchall()

    if not accounts:
        st.info("No active accounts yet. Create one in **Accounts** first.")
        return

    acc_options = {a["id"]: f"{a['name']} ({a['institution']} • {a['type']})" for a in accounts}
    default_id = st.session_state.get("target_account_id", accounts[0]["id"])
    if default_id not in acc_options:
        default_id = accounts[0]["id"]

    selected_acc_id = st.selectbox(
        "Account",
        options=list(acc_options.keys()),
        format_func=lambda x: acc_options[x],
        index=list(acc_options.keys()).index(default_id)
    )
    if "target_account_id" in st.session_state:
        del st.session_state["target_account_id"]

    account = next((a for a in accounts if a["id"] == selected_acc_id), None)
    if not account:
        return

    acc_type = account["type"]
    tab1, tab2 = st.tabs(["📝 Balance / Holdings", "💳 Transactions & CSV"])

    # =========================================================================
    # TAB 1: BALANCE / HOLDINGS ENTRY
    # =========================================================================
    with tab1:
        if acc_type in ("CASH", "CREDIT"):
            with get_db(is_write=False) as conn:
                latest = conn.execute(
                    "SELECT as_of_date, balance, note FROM balance_snapshots WHERE account_id = ? ORDER BY as_of_date DESC LIMIT 1",
                    (selected_acc_id,)
                ).fetchone()

            prev_balance = float(latest["balance"]) if latest else 0.0
            prev_date = latest["as_of_date"] if latest else "None"

            with st.container(border=True):
                st.caption(f"Latest Balance: **{format_currency(prev_balance, 2)}** (as of {prev_date})")
                if acc_type == "CREDIT":
                    st.caption("Enter amount owed as a positive number (e.g. `450.00`). It is automatically stored as a liability.")

                with st.form("form_balance_entry"):
                    col_date, col_bal = st.columns([1, 2])
                    with col_date:
                        as_of_date = st.date_input("As of Date", value=datetime.date.today())
                    with col_bal:
                        bal_val = abs(prev_balance) if acc_type == "CREDIT" else prev_balance
                        balance_input = st.number_input(
                            "Balance ($)",
                            value=float(bal_val),
                            step=50.0,
                            format="%.2f"
                        )

                    note_input = st.text_input("Note (optional)", placeholder="e.g. Monthly statement")
                    submitted = st.form_submit_button("💾 Save Balance", type="primary", width="stretch")

                    if submitted:
                        final_bal = -abs(balance_input) if acc_type == "CREDIT" else balance_input
                        with get_db(is_write=True) as conn:
                            conn.execute("""
                                INSERT INTO balance_snapshots (account_id, as_of_date, balance, note)
                                VALUES (?, ?, ?, ?)
                                ON CONFLICT(account_id, as_of_date)
                                DO UPDATE SET balance = excluded.balance, note = excluded.note
                            """, (selected_acc_id, as_of_date.isoformat(), final_bal, note_input))

                        st.cache_data.clear()
                        st.toast(f"Saved balance for {account['name']}!", icon="✅")
                        st.rerun()

            st.markdown("##### Snapshot History")
            with get_db(is_write=False) as conn:
                snaps = conn.execute(
                    "SELECT as_of_date, balance, note FROM balance_snapshots WHERE account_id = ? ORDER BY as_of_date DESC LIMIT 30",
                    (selected_acc_id,)
                ).fetchall()

            if snaps:
                snap_df = pd.DataFrame([
                    {
                        "Date": s["as_of_date"],
                        "Balance": format_currency(s["balance"], 2),
                        "Note": s["note"] or ""
                    }
                    for s in snaps
                ])
                st.dataframe(snap_df, width="stretch", hide_index=True)
            else:
                st.caption("No snapshots recorded yet.")

        elif acc_type == "BROKERAGE":
            with get_db(is_write=False) as conn:
                latest_holdings = conn.execute("""
                    SELECT asset_type, ticker, shares
                    FROM brokerage_holdings
                    WHERE account_id = ? AND as_of_date = (
                        SELECT MAX(as_of_date) FROM brokerage_holdings WHERE account_id = ?
                    )
                    ORDER BY asset_type DESC, ticker ASC
                """, (selected_acc_id, selected_acc_id)).fetchall()

            today_iso = datetime.date.today().isoformat()
            if latest_holdings:
                with st.container(border=True):
                    st.markdown("##### Current Holdings")
                    portfolio_rows = []
                    total_val = 0.0
                    for h in latest_holdings:
                        t = h["ticker"].upper()
                        sh = float(h["shares"])
                        pr = 1.0 if (h["asset_type"] == "CASH" or t == "CASH") else lookup_cached_price(t, today_iso)
                        mv = sh * pr
                        total_val += mv
                        portfolio_rows.append({
                            "Ticker": t,
                            "Type": h["asset_type"],
                            "Shares": round(sh, 4),
                            "Price": format_currency(pr, 2),
                            "Market Value": format_currency(mv, 2)
                        })
                    st.dataframe(pd.DataFrame(portfolio_rows), width="stretch", hide_index=True)
                    st.markdown(f"**Total Portfolio Value:** `{format_currency(total_val, 2)}`")

            with st.container(border=True):
                st.markdown("##### Update Stocks & Cash Holdings")
                st.caption("Edit cells directly, or click `+` at the bottom of the table to add a new ticker (e.g. `VTI`, `AAPL`, `NVDA`).")

                if latest_holdings:
                    initial_rows = [
                        {"Ticker": h["ticker"].upper(), "Type": h["asset_type"], "Shares": float(h["shares"])}
                        for h in latest_holdings
                    ]
                else:
                    initial_rows = [
                        {"Ticker": "CASH", "Type": "CASH", "Shares": 0.0},
                        {"Ticker": "VTI", "Type": "EQUITY", "Shares": 10.0}
                    ]

                with st.form(f"form_holdings_{selected_acc_id}"):
                    holdings_date = st.date_input("Snapshot Date", value=datetime.date.today())
                    edited_df = st.data_editor(
                        pd.DataFrame(initial_rows),
                        num_rows="dynamic",
                        width="stretch",
                        hide_index=True,
                        column_config={
                            "Ticker": st.column_config.TextColumn("Ticker", help="Stock/ETF symbol or CASH", required=True),
                            "Type": st.column_config.SelectboxColumn("Type", options=["EQUITY", "CASH"], default="EQUITY", required=True),
                            "Shares": st.column_config.NumberColumn("Shares / Cash $", min_value=0.0, format="%.4f", required=True),
                        },
                        key=f"editor_{selected_acc_id}"
                    )

                    save_holdings = st.form_submit_button("💾 Save Holdings Snapshot", type="primary", width="stretch")

                    if save_holdings:
                        clean_items = []
                        for _, row in edited_df.iterrows():
                            t_raw = str(row.get("Ticker") or "").strip().upper()
                            if not t_raw or t_raw == "NAN":
                                continue
                            try:
                                sh_val = float(row.get("Shares") or 0.0)
                            except (ValueError, TypeError):
                                continue
                            if sh_val < 0:
                                continue
                            a_type = "CASH" if t_raw == "CASH" else str(row.get("Type") or "EQUITY").upper()
                            if a_type not in ("CASH", "EQUITY"):
                                a_type = "EQUITY"
                            clean_items.append({"ticker": t_raw, "type": a_type, "shares": sh_val})

                        if not clean_items:
                            st.error("Please include at least one valid ticker and share count.")
                        else:
                            with get_db(is_write=True) as conn:
                                conn.execute(
                                    "DELETE FROM brokerage_holdings WHERE account_id = ? AND as_of_date = ?",
                                    (selected_acc_id, holdings_date.isoformat())
                                )
                                for it in clean_items:
                                    conn.execute("""
                                        INSERT INTO brokerage_holdings (account_id, as_of_date, asset_type, ticker, shares)
                                        VALUES (?, ?, ?, ?, ?)
                                    """, (selected_acc_id, holdings_date.isoformat(), it["type"], it["ticker"], it["shares"]))

                            equity_tickers = [it["ticker"] for it in clean_items if it["type"] == "EQUITY" and it["ticker"] != "CASH"]
                            if equity_tickers:
                                threading.Thread(target=_bg_fetch_prices, args=(equity_tickers,), daemon=True).start()

                            st.cache_data.clear()
                            st.toast(f"Holdings saved for {holdings_date.isoformat()}!", icon="✅")
                            st.rerun()

    # =========================================================================
    # TAB 2: TRANSACTIONS & CSV IMPORT
    # =========================================================================
    with tab2:
        col_t1, col_t2 = st.columns(2)

        with col_t1:
            with st.container(border=True):
                st.markdown("##### Add Transaction")
                with st.form("form_add_transaction"):
                    tx_date = st.date_input("Date", value=datetime.date.today(), key="tx_date_input")
                    tx_merchant = st.text_input("Merchant / Description", placeholder="e.g. Trader Joe's, Salary")
                    tx_amount = st.number_input("Amount ($) (negative = expense)", value=-50.0, step=10.0, format="%.2f")
                    tx_category = st.selectbox(
                        "Category",
                        options=[
                            "Income", "Groceries", "Dining", "Shopping",
                            "Housing", "Utilities", "Transportation", "Entertainment",
                            "Healthcare", "Investments", "Transfer", "Other"
                        ]
                    )
                    tx_is_transfer = st.checkbox("Transfer between accounts")
                    tx_note = st.text_input("Note (optional)")

                    if st.form_submit_button("Record Transaction", type="primary", width="stretch"):
                        if not tx_merchant:
                            st.error("Please enter a merchant or description.")
                        else:
                            with get_db(is_write=True) as conn:
                                conn.execute("""
                                    INSERT INTO transactions (account_id, date, merchant, amount, category, is_transfer, note)
                                    VALUES (?, ?, ?, ?, ?, ?, ?)
                                """, (selected_acc_id, tx_date.isoformat(), tx_merchant, tx_amount, tx_category, 1 if tx_is_transfer else 0, tx_note))
                            st.toast("Transaction recorded!", icon="✅")
                            st.rerun()

        with col_t2:
            with st.container(border=True):
                st.markdown("##### Import Bank CSV")
                uploaded_file = st.file_uploader("Upload CSV", type=["csv"])

                if uploaded_file is not None:
                    try:
                        df = pd.read_csv(uploaded_file)
                        st.caption(f"Loaded {len(df)} rows.")
                        cols = list(df.columns)
                        c_date = st.selectbox("Date Column", options=cols, index=0)
                        desc_idx = next((i for i, c in enumerate(cols) if any(k in c.lower() for k in ["desc", "name", "merchant", "payee"])), 1 if len(cols) > 1 else 0)
                        c_desc = st.selectbox("Merchant Column", options=cols, index=desc_idx)
                        amt_idx = next((i for i, c in enumerate(cols) if "amount" in c.lower()), 2 if len(cols) > 2 else 0)
                        c_amt = st.selectbox("Amount Column", options=cols, index=amt_idx)

                        if st.button("Import CSV", type="primary", width="stretch"):
                            imported_count = 0
                            with get_db(is_write=True) as conn:
                                for _, row in df.iterrows():
                                    try:
                                        parsed_date = pd.to_datetime(str(row[c_date]).strip()).strftime("%Y-%m-%d")
                                        desc = str(row[c_desc]).strip()
                                        amt_float = float(str(row[c_amt]).replace("$", "").replace(",", "").strip())
                                        conn.execute("""
                                            INSERT INTO transactions (account_id, date, merchant, amount, category, is_transfer, note)
                                            VALUES (?, ?, ?, ?, 'Imported', 0, 'CSV Import')
                                        """, (selected_acc_id, parsed_date, desc, amt_float))
                                        imported_count += 1
                                    except Exception:
                                        continue
                            st.toast(f"Imported {imported_count} transactions!", icon="✅")
                            st.rerun()
                    except Exception as e:
                        st.error(f"Error parsing CSV: {e}")

        st.markdown("##### Recent Transactions")
        search_query = st.text_input("Search transactions", placeholder="Filter by merchant or note...", label_visibility="collapsed")

        with get_db(is_write=False) as conn:
            query = "SELECT date, merchant, amount, category, is_transfer, note FROM transactions WHERE account_id = ?"
            params = [selected_acc_id]
            if search_query:
                query += " AND (merchant LIKE ? OR note LIKE ?)"
                params.extend([f"%{search_query}%", f"%{search_query}%"])
            query += " ORDER BY date DESC, id DESC LIMIT 100"
            tx_rows = conn.execute(query, params).fetchall()

        if tx_rows:
            tx_data = [
                {
                    "Date": r["date"],
                    "Merchant": r["merchant"],
                    "Amount": format_currency(r["amount"], 2),
                    "Category": r["category"] or "Uncategorized",
                    "Transfer": "Yes" if r["is_transfer"] else "No",
                    "Note": r["note"] or ""
                }
                for r in tx_rows
            ]
            st.dataframe(pd.DataFrame(tx_data), width="stretch", hide_index=True)
        else:
            st.caption("No transactions found for this account.")
