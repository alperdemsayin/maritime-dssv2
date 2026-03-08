"""
app.py  —  Streamlit dashboard for the Maritime Fuel Route Optimizer (MIRP DSS)
Run with:  streamlit run app.py
"""

import math
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from structers import Plant, Ship
from solver import run_solver

# ──────────────────────────────────────────────────────────────────────────────
# Page config
# ──────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Maritime Route Optimizer",
    page_icon="⚓",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Syne:wght@400;600;700;800&display=swap');

html, body, [class*="css"] { font-family: 'Syne', sans-serif; }
.stApp { background: #0a0e1a; color: #e2e8f0; }

section[data-testid="stSidebar"] {
    background: #111827 !important;
    border-right: 1px solid #1e2d45;
}
[data-testid="stMetric"] {
    background: #111827;
    border: 1px solid #1e2d45;
    border-radius: 12px;
    padding: 16px !important;
}
[data-testid="stMetricValue"] {
    font-family: 'Space Mono', monospace !important;
    color: #00d4aa !important;
    font-size: 1.4rem !important;
}
[data-testid="stMetricLabel"] { color: #64748b !important; }
.section-hdr {
    font-size: 10px; font-weight: 700; letter-spacing: 3px;
    color: #64748b; text-transform: uppercase;
    margin: 18px 0 8px;
}
.badge-ok {
    background: #00d4aa22; color: #00d4aa;
    border: 1px solid #00d4aa55; padding: 4px 14px;
    border-radius: 99px; font-size: 12px; font-weight: 700;
}
.badge-warn {
    background: #ef444422; color: #ef4444;
    border: 1px solid #ef444455; padding: 4px 14px;
    border-radius: 99px; font-size: 12px; font-weight: 700;
}
.route-pill {
    display: inline-block;
    background: #0d1520; border: 1px solid #1e2d45;
    border-radius: 8px; padding: 10px 18px;
    font-family: 'Space Mono', monospace;
    font-size: 13px; color: #00d4aa; letter-spacing: 1px;
}
div[data-testid="stDataFrame"] { border: 1px solid #1e2d45; border-radius: 8px; }
</style>
""", unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────────────────────
# SIDEBAR — all inputs
# ──────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚓ MIRP Optimizer")
    st.markdown("---")

    # ── Vessel ────────────────────────────────────────────────────────────────
    st.markdown('<p class="section-hdr">🚢 Vessel Parameters</p>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        empty_weight = st.number_input("Empty Wt (T)",     value=2000,  step=100)
        pump_rate    = st.number_input("Pump Rate (T/hr)", value=50,    step=5)
        prep_time    = st.number_input("Prep Time (hr)",   value=0.5,   step=0.1, format="%.1f")
    with c2:
        charter_rate = st.number_input("Charter ($/hr)",   value=500,   step=50)
        fuel_cost    = st.number_input("Fuel ($/T·NM)",    value=0.02,  step=0.001, format="%.3f")
        speed        = st.number_input("Speed (NM/hr)",    value=15.0,  step=0.5,   format="%.1f")

    SHIP = Ship(
        empty_weight=empty_weight, pump_rate=pump_rate,   prep_time=prep_time,
        charter_rate=charter_rate, fuel_cost=fuel_cost,   speed=speed,
    )

    st.markdown("---")

    # ── Plants ────────────────────────────────────────────────────────────────
    st.markdown('<p class="section-hdr">🏭 Plants</p>', unsafe_allow_html=True)
    n_plants = st.number_input("Number of plants", min_value=1, max_value=8, value=4, step=1)

    # Default values — using real demo coordinates (Mediterranean area)
    DEFAULTS = [
        ("Depot",    41.0082,  28.9784, None,  None, None,  None),   # Istanbul
        ("Plant-1",  36.8969,  30.7133, 500,   400,  5.0,   40.0),   # Antalya
        ("Plant-2",  37.0660,  37.3781, 400,   350,  4.0,   40.0),   # Gaziantep coast
        ("Plant-3",  36.2021,  33.2750, 600,   500,  6.0,   40.0),   # Mersin
        ("Plant-4",  40.1828,  26.4065, 350,   300,  3.0,   40.0),   # Canakkale
    ]

    plant_list  = []
    depot_lat   = 41.0082
    depot_lon   = 28.9784
    depot_name  = "Depot"

    # Depot coordinates
    with st.expander("⚓ Depot", expanded=True):
        depot_name = st.text_input("Depot Name", value=DEFAULTS[0][0], key="depot_nm")
        dc1, dc2   = st.columns(2)
        depot_lat  = dc1.number_input("Latitude",  value=DEFAULTS[0][1], step=0.01, format="%.4f", key="dlat")
        depot_lon  = dc2.number_input("Longitude", value=DEFAULTS[0][2], step=0.01, format="%.4f", key="dlon")

    for i in range(n_plants):
        d = DEFAULTS[i + 1] if i + 1 < len(DEFAULTS) else (f"Plant-{i+1}", 37.0, 35.0, 400, 300, 4.0, 40.0)
        with st.expander(f"✦ Plant {i+1}", expanded=(i == 0)):
            name  = st.text_input("Name",               value=d[0],  key=f"nm{i}")
            lc1, lc2 = st.columns(2)
            plat  = lc1.number_input("Latitude",        value=d[1],  step=0.01, format="%.4f", key=f"plat{i}")
            plon  = lc2.number_input("Longitude",       value=d[2],  step=0.01, format="%.4f", key=f"plon{i}")
            cap   = st.number_input("Capacity (T)",     value=d[3],  step=50,   key=f"cap{i}")
            ini   = st.number_input("Init Stock (T)",   value=d[4],  step=50,   key=f"ini{i}")
            cr    = st.number_input("Cons Rate (T/hr)", value=d[5],  step=0.5,  key=f"cr{i}",  format="%.1f")
            dl    = st.number_input("Deadline (hr)",    value=d[6],  step=1.0,  key=f"dl{i}",  format="%.1f")
            nat   = ini / cr if cr > 0 else 9999
            eff   = min(dl, nat)
            st.caption(f"Natural dl: **{nat:.1f} hr** | Effective dl: **{eff:.1f} hr**")
        plant_list.append({
            "plant": Plant(name, cap, ini, cr, dl),
            "lat":   plat,
            "lon":   plon,
        })

    st.markdown("---")

    # ── Distance matrix — auto-computed from coordinates OR manual ────────────
    st.markdown('<p class="section-hdr">📏 Distance Matrix (NM)</p>', unsafe_allow_html=True)
    use_auto = st.toggle("Auto-compute from coordinates", value=True)

    def haversine_nm(lat1, lon1, lat2, lon2):
        """Great-circle distance in nautical miles."""
        R = 3440.065  # Earth radius in NM
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        dphi  = math.radians(lat2 - lat1)
        dlam  = math.radians(lon2 - lon1)
        a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlam/2)**2
        return R * 2 * math.asin(math.sqrt(a))

    size = n_plants + 2
    DIST = [[0.0]*size for _ in range(size)]

    all_lats = [depot_lat] + [p["lat"] for p in plant_list]
    all_lons = [depot_lon] + [p["lon"] for p in plant_list]

    if use_auto:
        for r in range(n_plants + 1):
            for c in range(n_plants + 1):
                if r != c:
                    d = haversine_nm(all_lats[r], all_lons[r], all_lats[c], all_lons[c])
                    DIST[r][c] = round(d, 1)
        st.caption("Distances computed from lat/lon (great-circle, NM).")
        node_labels = [depot_name] + [p["plant"].name for p in plant_list]
        dist_df = pd.DataFrame(
            [[DIST[r][c] for c in range(n_plants+1)] for r in range(n_plants+1)],
            index=node_labels, columns=node_labels,
        )
        st.dataframe(dist_df.style.format("{:.1f}"), use_container_width=True)
    else:
        st.caption("Enter upper triangle — symmetric.")
        DEFAULT_DIST = [
            [0,  30, 40, 35, 45, 0],
            [30,  0, 20, 25, 30, 0],
            [40, 20,  0, 15, 25, 0],
            [35, 25, 15,  0, 20, 0],
            [45, 30, 25, 20,  0, 0],
            [ 0,  0,  0,  0,  0, 0],
        ]
        node_labels = [depot_name] + [p["plant"].name for p in plant_list]
        hcols = st.columns([1.2] + [1]*n_plants)
        hcols[0].markdown("**↓ \\ →**")
        for j in range(n_plants):
            hcols[j+1].markdown(f"**{node_labels[j+1]}**")
        for r in range(n_plants+1):
            rcols = st.columns([1.2] + [1]*n_plants)
            rcols[0].markdown(f"*{node_labels[r]}*")
            for c in range(1, n_plants+1):
                if c <= r:
                    rcols[c].markdown("—")
                else:
                    dv = DEFAULT_DIST[r][c] if r < len(DEFAULT_DIST) and c < len(DEFAULT_DIST[0]) else 30.0
                    val = rcols[c].number_input("", value=float(dv), step=5.0, min_value=0.0,
                                                key=f"d_{r}_{c}", label_visibility="collapsed")
                    DIST[r][c] = val
                    DIST[c][r] = val

    st.markdown("---")
    run_btn = st.button("▶  RUN OPTIMIZER", type="primary", use_container_width=True)


# ──────────────────────────────────────────────────────────────────────────────
# MAIN AREA
# ──────────────────────────────────────────────────────────────────────────────
st.markdown("# Maritime Fuel Route Optimizer")
st.markdown("##### Decision Support System — MIRP · OR-Tools SCIP · Load-Dependent Fuel Cost")
st.markdown("---")

if "result" not in st.session_state:
    st.session_state.result = None

plants_only = [p["plant"] for p in plant_list]

if run_btn:
    with st.spinner("⟳  Solving MILP with OR-Tools SCIP …"):
        st.session_state.result = run_solver(plants_only, SHIP, DIST)

result = st.session_state.result

if result is None:
    st.info("👈  Set your parameters in the sidebar and click **▶ RUN OPTIMIZER**.")
    st.stop()

if isinstance(result, str):
    st.error(f"**Solver error:** {result}")
    st.stop()

# ── Status banner ─────────────────────────────────────────────────────────────
optimal   = "OPTIMAL" in result["status"]
badge_cls = "badge-ok" if optimal else "badge-warn"
st.markdown(
    f'<span class="{badge_cls}">{"✓" if optimal else "⚠"} {result["status"]}</span>'
    f'&nbsp;&nbsp;<span style="color:#64748b;font-size:12px">'
    f'Solved in {result["elapsed"]} s &nbsp;|&nbsp; '
    f'{result["n_vars"]} variables &nbsp;|&nbsp; '
    f'{result["n_cons"]} constraints</span>',
    unsafe_allow_html=True,
)
st.markdown(" ")

# ── KPI row ───────────────────────────────────────────────────────────────────
k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Cost",    f"${result['total_cost']:,.0f}")
k2.metric("Voyage Time",   f"{result['voyage_time']:.2f} hr")
k3.metric("Charter Cost",  f"${result['charter']:,.0f}")
k4.metric("Plants Served", f"{sum(1 for d in result['deliveries'] if d['On Time'])}/{n_plants}")
st.markdown(" ")

# ──────────────────────────────────────────────────────────────────────────────
# TABS
# ──────────────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs([
    "🗺️ Route Map", "📦 Deliveries", "💰 Cost Breakdown", "🔩 Technical"
])

# ══════════════════════════════════════════════════════════════ TAB 1 — MAP
with tab1:
    route_str = " → ".join(result["route_labels"])
    st.markdown(f'<div class="route-pill">{route_str}</div>', unsafe_allow_html=True)
    st.markdown(" ")

    # Build coordinate lookup
    coord_map = {depot_name: (depot_lat, depot_lon)}
    for p in plant_list:
        coord_map[p["plant"].name] = (p["lat"], p["lon"])
    coord_map["End"] = (depot_lat, depot_lon)   # End snaps back to depot visually

    labels      = result["route_labels"]
    route_lats  = [coord_map[lbl][0] for lbl in labels if lbl in coord_map]
    route_lons  = [coord_map[lbl][1] for lbl in labels if lbl in coord_map]

    fig_map = go.Figure()

    # ── Route line ────────────────────────────────────────────────────────────
    fig_map.add_trace(go.Scattermapbox(
        lat=route_lats,
        lon=route_lons,
        mode="lines",
        line=dict(width=3, color="#00d4aa"),
        opacity=0.8,
        hoverinfo="skip",
        name="Route",
    ))

    # ── Depot marker ─────────────────────────────────────────────────────────
    fig_map.add_trace(go.Scattermapbox(
        lat=[depot_lat],
        lon=[depot_lon],
        mode="markers+text",
        marker=dict(size=18, color="#0088ff", symbol="harbor"),
        text=[depot_name],
        textposition="top right",
        textfont=dict(size=13, color="#e2e8f0"),
        hovertemplate=f"<b>{depot_name}</b><br>Depot / Start<extra></extra>",
        name="Depot",
    ))

    # ── Plant markers ─────────────────────────────────────────────────────────
    for idx, p in enumerate(plant_list):
        name = p["plant"].name
        lat, lon = p["lat"], p["lon"]
        delivery = next((d for d in result["deliveries"] if d["Plant"] == name), None)
        on_time  = delivery["On Time"] if delivery else True
        color    = "#00d4aa" if on_time else "#ef4444"
        order    = result["route_labels"].index(name) if name in result["route_labels"] else "—"

        hover = (
            f"<b>{name}</b><br>"
            f"Stop #{order}<br>"
            f"Arrival: {delivery['Arrival (hr)']} hr<br>"
            f"Delivered: {delivery['Delivered (T)']} T<br>"
            f"Stock at arrival: {round(delivery['Init Stock (T)'] - delivery['Consumed (T)'], 1)} T<br>"
            f"{'✓ On Time' if on_time else '✗ Late'}"
            if delivery else f"<b>{name}</b>"
        )

        fig_map.add_trace(go.Scattermapbox(
            lat=[lat], lon=[lon],
            mode="markers+text",
            marker=dict(size=16, color=color),
            text=[f"{order}. {name}"],
            textposition="top right",
            textfont=dict(size=12, color="#e2e8f0"),
            hovertemplate=hover + "<extra></extra>",
            name=name,
        ))

    # ── Direction arrows (midpoints) ──────────────────────────────────────────
    for i in range(len(route_lats) - 1):
        mid_lat = (route_lats[i] + route_lats[i+1]) / 2
        mid_lon = (route_lons[i] + route_lons[i+1]) / 2
        fig_map.add_trace(go.Scattermapbox(
            lat=[mid_lat], lon=[mid_lon],
            mode="markers",
            marker=dict(size=8, color="#00d4aa", opacity=0.6),
            hoverinfo="skip",
            showlegend=False,
        ))

    # Centre map on route
    centre_lat = sum(route_lats) / len(route_lats)
    centre_lon = sum(route_lons) / len(route_lons)

    fig_map.update_layout(
        mapbox=dict(
            style="open-street-map",
            center=dict(lat=centre_lat, lon=centre_lon),
            zoom=5,
        ),
        paper_bgcolor="#111827",
        margin=dict(l=0, r=0, t=0, b=0),
        height=540,
        legend=dict(
            bgcolor="#0d1520", bordercolor="#1e2d45",
            font=dict(color="#e2e8f0", size=11),
            x=0.01, y=0.99,
        ),
        showlegend=True,
    )
    st.plotly_chart(fig_map, use_container_width=True)

    # Legend note
    st.markdown(
        "<span style='color:#00d4aa;font-size:12px'>● On Time &nbsp;&nbsp;</span>"
        "<span style='color:#ef4444;font-size:12px'>● Late &nbsp;&nbsp;</span>"
        "<span style='color:#0088ff;font-size:12px'>● Depot</span>",
        unsafe_allow_html=True,
    )

    st.markdown(" ")
    st.markdown("**Active arcs**")
    st.dataframe(pd.DataFrame(result["arcs"]), use_container_width=True, hide_index=True)


# ══════════════════════════════════════════════════════════ TAB 2 — Deliveries
with tab2:
    df = pd.DataFrame(result["deliveries"])

    def style_on_time(val):
        if val is True:  return "color: #00d4aa; font-weight: bold"
        if val is False: return "color: #ef4444; font-weight: bold"
        return ""

    st.dataframe(df.style.applymap(style_on_time, subset=["On Time"]),
                 use_container_width=True, hide_index=True)

    st.markdown("#### Inventory Level at Time of Arrival")
    plants_bar   = [d["Plant"]                               for d in result["deliveries"]]
    stock_before = [d["Init Stock (T)"] - d["Consumed (T)"] for d in result["deliveries"]]
    stock_after  = [d["Final Stock (T)"]                     for d in result["deliveries"]]

    fig_bar = go.Figure()
    fig_bar.add_trace(go.Bar(name="Stock at arrival",    x=plants_bar, y=stock_before, marker_color="#f59e0b"))
    fig_bar.add_trace(go.Bar(name="Stock after delivery",x=plants_bar, y=stock_after,  marker_color="#00d4aa"))
    fig_bar.update_layout(
        barmode="group",
        paper_bgcolor="#111827", plot_bgcolor="#111827",
        font=dict(color="#e2e8f0", family="Syne"),
        legend=dict(bgcolor="#0a0e1a", bordercolor="#1e2d45"),
        xaxis=dict(gridcolor="#1e2d45"),
        yaxis=dict(gridcolor="#1e2d45", title="Tons"),
        margin=dict(l=0, r=0, t=10, b=0), height=320,
    )
    st.plotly_chart(fig_bar, use_container_width=True)


# ═══════════════════════════════════════════════════════ TAB 3 — Cost Breakdown
with tab3:
    col_l, col_r = st.columns(2)
    cost_labels = ["Charter / Operations", "Empty-Ship Fuel", "Cargo Fuel"]
    cost_values = [result["charter"], result["empty_fuel"], result["cargo_fuel"]]
    cost_colors = ["#0088ff", "#00d4aa", "#f59e0b"]

    with col_l:
        fig_pie = go.Figure(go.Pie(
            labels=cost_labels, values=cost_values,
            marker=dict(colors=cost_colors, line=dict(color="#0a0e1a", width=2)),
            hole=0.55,
            textfont=dict(family="Syne", size=12),
            hovertemplate="<b>%{label}</b><br>$%{value:,.0f} (%{percent})<extra></extra>",
        ))
        fig_pie.add_annotation(
            text=f"<b>${result['total_cost']:,.0f}</b>",
            x=0.5, y=0.5, showarrow=False,
            font=dict(size=17, color="#00d4aa", family="Space Mono"),
        )
        fig_pie.update_layout(
            paper_bgcolor="#111827", font=dict(color="#e2e8f0"),
            legend=dict(bgcolor="#0a0e1a"),
            margin=dict(l=0, r=0, t=10, b=0), height=320,
        )
        st.plotly_chart(fig_pie, use_container_width=True)

    with col_r:
        st.markdown("#### Cost Breakdown")
        total = result["total_cost"]
        for lbl, val, col in zip(cost_labels, cost_values, cost_colors):
            pct = val / total * 100 if total else 0
            st.markdown(
                f"<div style='display:flex;justify-content:space-between;margin-bottom:8px'>"
                f"<span style='color:#94a3b8'>{lbl}</span>"
                f"<span style='font-family:Space Mono;color:{col}'>${val:,.0f} &nbsp;({pct:.0f}%)</span></div>",
                unsafe_allow_html=True,
            )
        st.markdown("<hr style='border-color:#1e2d45'>", unsafe_allow_html=True)
        st.markdown(
            f"<div style='display:flex;justify-content:space-between;font-weight:800'>"
            f"<span>TOTAL</span>"
            f"<span style='font-family:Space Mono;color:#00d4aa'>${total:,.0f}</span></div>",
            unsafe_allow_html=True,
        )
        st.markdown(" ")
        st.metric("Total Voyage Time", f"{result['voyage_time']:.3f} hr",
                  help="u_dummy — clock value when the ship finishes its last delivery")


# ═══════════════════════════════════════════════════════════ TAB 4 — Technical
with tab4:
    pre = result["pre"]
    st.markdown("#### Model Coefficients")
    ca, cb = st.columns(2)
    with ca:
        st.metric("Worst-case cargo Q", f"{result['Q']:.2f} T")
        st.markdown("**α — fixed service time per plant (hr)**")
        st.dataframe(
            pd.DataFrame([{"Plant": plants_only[i-1].name, "α (hr)": round(pre["alpha"][i], 4)}
                          for i in pre["C"]]),
            hide_index=True, use_container_width=True,
        )
    with cb:
        st.metric("Big-M", pre["M"])
        st.markdown("**β — arrival-dependent service growth**")
        st.dataframe(
            pd.DataFrame([{"Plant": plants_only[i-1].name, "β": round(pre["beta"][i], 5)}
                          for i in pre["C"]]),
            hide_index=True, use_container_width=True,
        )

    st.markdown("#### Effective Deadlines")
    st.dataframe(
        pd.DataFrame([{
            "Plant":             plants_only[i-1].name,
            "Natural dl (hr)":   round(plants_only[i-1].init_stock / plants_only[i-1].cons_rate, 2),
            "Set dl (hr)":       plants_only[i-1].deadline,
            "Effective dl (hr)": round(pre["eff_l"][i], 2),
        } for i in pre["C"]]),
        hide_index=True, use_container_width=True,
    )

    st.markdown("#### Solver Info")
    st.json({
        "status":        result["status"],
        "elapsed_s":     result["elapsed"],
        "n_variables":   result["n_vars"],
        "n_constraints": result["n_cons"],
        "solver":        "OR-Tools SCIP (fallback: CBC)",
    })
