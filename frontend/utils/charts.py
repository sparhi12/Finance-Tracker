"""
Interactive Plotly chart builders for Finance Tracker (Sky Blue Google-clean palette).
"""
from typing import List, Dict, Any
import pandas as pd
import plotly.graph_objects as go

def create_net_worth_chart(daily_history: List[Dict[str, Any]], metric: str = "net_worth") -> go.Figure:
    if not daily_history:
        fig = go.Figure()
        fig.add_annotation(
            text="No historical data yet — add an account or snapshot to see your chart",
            showarrow=False,
            font=dict(color="#64748b", size=13)
        )
        fig.update_layout(
            height=340,
            margin=dict(l=16, r=16, t=16, b=16),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(visible=False),
            yaxis=dict(visible=False)
        )
        return fig

    df = pd.DataFrame(daily_history)
    df["date"] = pd.to_datetime(df["date"])

    fig = go.Figure()

    if metric == "net_worth":
        fig.add_trace(go.Scatter(
            x=df["date"],
            y=df["net_worth"],
            mode="lines",
            name="Net Worth",
            line=dict(color="#0284c7", width=2.5, shape="spline"),
            fill="tozeroy",
            fillcolor="rgba(56, 189, 248, 0.14)",
            hovertemplate="<b>%{x|%b %d, %Y}</b><br>Net Worth: <b>$%{y:,.2f}</b><extra></extra>"
        ))
    else:
        fig.add_trace(go.Scatter(
            x=df["date"],
            y=df["total_assets"],
            mode="lines",
            name="Assets",
            line=dict(color="#0284c7", width=2.5, shape="spline"),
            hovertemplate="<b>%{x|%b %d, %Y}</b><br>Assets: <b>$%{y:,.2f}</b><extra></extra>"
        ))
        fig.add_trace(go.Scatter(
            x=df["date"],
            y=df["total_liabilities"],
            mode="lines",
            name="Liabilities",
            line=dict(color="#fb7185", width=2.5, shape="spline"),
            hovertemplate="<b>%{x|%b %d, %Y}</b><br>Liabilities: <b>$%{y:,.2f}</b><extra></extra>"
        ))

    fig.update_layout(
        height=350,
        margin=dict(l=8, r=8, t=18, b=12),
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#0f172a", font_color="#f8fafc", font_size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(
            showgrid=False,
            tickformat="%b %d",
            zeroline=False,
            tickfont=dict(color="#64748b", size=11)
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor="rgba(148, 163, 184, 0.18)",
            tickprefix="$",
            zeroline=False,
            tickfont=dict(color="#64748b", size=11)
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)"
    )
    return fig

def create_asset_allocation_chart(asset_allocation: Dict[str, Any]) -> go.Figure:
    cash_amt = asset_allocation.get("cash", {}).get("amount", 0)
    eq_amt = asset_allocation.get("equities", {}).get("amount", 0)
    debt_amt = abs(asset_allocation.get("debt", {}).get("amount", 0))

    labels = ["Cash", "Equities", "Debt"]
    values = [cash_amt, eq_amt, debt_amt]
    colors = ["#7dd3fc", "#0284c7", "#fb7185"]

    filtered_labels = [l for l, v in zip(labels, values) if v > 0]
    filtered_values = [v for v in values if v > 0]
    filtered_colors = [c for c, v in zip(colors, values) if v > 0]

    if not filtered_values:
        fig = go.Figure()
        fig.add_annotation(text="No allocation data", showarrow=False, font=dict(color="#64748b", size=13))
        fig.update_layout(
            height=240,
            margin=dict(l=10, r=10, t=10, b=10),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(visible=False),
            yaxis=dict(visible=False)
        )
        return fig

    fig = go.Figure(data=[go.Pie(
        labels=filtered_labels,
        values=filtered_values,
        hole=0.66,
        marker=dict(colors=filtered_colors, line=dict(color="#ffffff", width=2)),
        textinfo="percent",
        textfont=dict(size=12),
        hovertemplate="<b>%{label}</b><br>$%{value:,.2f} (%{percent})<extra></extra>"
    )])

    fig.update_layout(
        height=240,
        margin=dict(l=8, r=8, t=8, b=8),
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)"
    )
    return fig

def create_attribution_chart(attribution: Dict[str, Any]) -> go.Figure:
    components = [
        ("Market Growth", attribution.get("market_movement_dollars", 0)),
        ("Net Additions", attribution.get("net_share_additions_dollars", 0)),
        ("Cash Flow", attribution.get("cash_flow_dollars", 0)),
        ("Debt Change", attribution.get("credit_debt_change_dollars", 0)),
    ]

    labels = [c[0] for c in components]
    values = [c[1] for c in components]
    colors = ["#0ea5e9" if v >= 0 else "#fb7185" for v in values]

    fig = go.Figure(data=[go.Bar(
        x=values,
        y=labels,
        orientation="h",
        marker=dict(color=colors, cornerradius=4),
        hovertemplate="<b>%{y}</b>: $%{x:,.2f}<extra></extra>"
    )])

    fig.update_layout(
        height=240,
        margin=dict(l=8, r=16, t=8, b=12),
        xaxis=dict(
            showgrid=True,
            gridcolor="rgba(148, 163, 184, 0.18)",
            tickprefix="$",
            zeroline=True,
            zerolinecolor="rgba(148, 163, 184, 0.4)",
            tickfont=dict(color="#64748b", size=11)
        ),
        yaxis=dict(autorange="reversed", tickfont=dict(color="#334155", size=12)),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)"
    )
    return fig

def create_account_history_chart(dates: List[str], balances: List[float], account_name: str, color: str = "#0284c7") -> go.Figure:
    if not dates:
        fig = go.Figure()
        fig.add_annotation(text="No snapshot history yet", showarrow=False, font=dict(color="#64748b", size=13))
        fig.update_layout(
            height=260,
            margin=dict(l=10, r=10, t=10, b=10),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(visible=False),
            yaxis=dict(visible=False)
        )
        return fig

    fig = go.Figure(data=[go.Scatter(
        x=pd.to_datetime(dates),
        y=balances,
        mode="lines+markers",
        name=account_name,
        line=dict(color=color, width=2.5, shape="spline"),
        marker=dict(size=5, color=color),
        fill="tozeroy",
        fillcolor="rgba(56, 189, 248, 0.14)",
        hovertemplate="<b>%{x|%b %d, %Y}</b><br>Balance: <b>$%{y:,.2f}</b><extra></extra>"
    )])

    fig.update_layout(
        height=270,
        margin=dict(l=8, r=8, t=16, b=12),
        hovermode="x unified",
        xaxis=dict(showgrid=False, tickformat="%b %d", tickfont=dict(color="#64748b", size=11)),
        yaxis=dict(showgrid=True, gridcolor="rgba(148, 163, 184, 0.18)", tickprefix="$", tickfont=dict(color="#64748b", size=11)),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)"
    )
    return fig
