"""
Backups & Database View: Storage health, automated WAL snapshot management, and restore.
"""
import os
from pathlib import Path
import pandas as pd
import streamlit as st
from app.config import DB_PATH, BACKUP_DIR, MAX_BACKUPS
from app.database import get_db
from app.backup_service import create_backup, list_backups, restore_backup

try:
    from backend.seed_demo_data import seed_demo_data
except ImportError:
    from seed_demo_data import seed_demo_data

def render_backups():
    st.markdown("## Backups & Database")

    with get_db(is_write=False) as conn:
        wal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        acc_count = conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
        snap_count = conn.execute("SELECT COUNT(*) FROM balance_snapshots").fetchone()[0]
        tx_count = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]

    db_size = os.path.getsize(DB_PATH) if os.path.exists(DB_PATH) else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("DB Size", f"{db_size / 1024:.1f} KB")
    c2.metric("Journal Mode", wal_mode.upper())
    c3.metric("Accounts", acc_count)
    c4.metric("Snapshots / Txs", f"{snap_count} / {tx_count}")

    with st.container(border=True):
        st.caption(f"**Database:** `{DB_PATH}`  •  **Backups:** `{BACKUP_DIR}` (retains last {MAX_BACKUPS})")
        col_act1, col_act2 = st.columns(2)
        with col_act1:
            if st.button("💾 Create Backup Now", type="primary", width="stretch"):
                bf = create_backup(force=True)
                if bf:
                    st.toast(f"Created backup: {Path(bf).name}", icon="✅")
                    st.rerun()
                else:
                    st.error("Could not create backup.")
        with col_act2:
            if st.button("🌱 Seed Demo Data", width="stretch"):
                try:
                    seed_demo_data()
                    st.cache_data.clear()
                    st.toast("Seeded demo accounts!", icon="✅")
                    st.rerun()
                except Exception as e:
                    st.error(f"Seeder failed: {e}")

    st.markdown("##### Available Snapshots")
    backups = list_backups()

    if not backups:
        st.info("No backups found yet. Backups are created automatically before writes.")
    else:
        backup_df = pd.DataFrame([
            {
                "Filename": b["filename"],
                "Created At": b["created_at"],
                "Size": f"{b['size_bytes'] / 1024:.1f} KB",
            }
            for b in backups
        ])
        st.dataframe(backup_df, width="stretch", hide_index=True)

        with st.container(border=True):
            c_res1, c_res2 = st.columns([2, 1])
            with c_res1:
                restore_file = st.selectbox(
                    "Select Snapshot to Restore",
                    options=[b["path"] for b in backups],
                    format_func=lambda x: Path(x).name
                )
            with c_res2:
                st.write("")
                st.write("")
                if st.button("⚠️ Restore Backup", type="secondary", width="stretch"):
                    if restore_backup(restore_file):
                        st.cache_data.clear()
                        st.toast("Database restored!", icon="✅")
                        st.rerun()
                    else:
                        st.error("Failed to restore backup.")
