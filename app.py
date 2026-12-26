"""Zippto Night Owl: Streamlit dashboard (M5).  Run:  streamlit run app.py
Data: outputs/*.csv(.gz) built by analysis/run_sql.py, experiment_and_margin.py and bonus.py"""
import json
import pandas as pd, numpy as np, streamlit as st, plotly.express as px, plotly.graph_objects as go

st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    o = pd.read_csv("outputs/orders_final.csv.gz", parse_dates=["ts_ist"])
    o["promo"] = o.promo_code.fillna("none")
    users = pd.read_csv("data/customers.csv").merge(pd.read_csv("data/experiment_assignment.csv"), on="customer_id")
    return o, users
o, users = load()
BANDS = ["Night 00-04", "Early 04-06", "Day 06-22", "Late 22-24"]

st.title("Zippto Night Owl: do night deliveries pay?")
st.caption("Delivered, de-duplicated, IST-normalised orders. Night store cost (INR 2,300 per store-night) is allocated to each store-week's night orders, so empty store-nights stay in the cost base. Launch = week 9 (28 Sep 2026). Margin = 22% x (GMV - discount) + delivery fee - rider - packaging - night store cost.")

with st.sidebar:
    st.header("Filters")
    city = st.multiselect("City", sorted(o.city.unique()), default=sorted(o.city.unique()))
    band = st.multiselect("Hour band (IST)", BANDS, default=BANDS)
    wk = st.slider("Week (1-16, launch = 9)", 1, 16, (1, 16))
    grp = st.multiselect("Experiment group", ["control", "free_delivery"], default=["control", "free_delivery"])
    promo = st.multiselect("Promo code", sorted(o.promo.unique()), default=sorted(o.promo.unique()))
    st.caption("Experiment groups only differ after launch (week 9+). Use week 9-16 for the experiment tab.")

f = o[o.city.isin(city) & o.hour_band.isin(band) & o.week_no.between(*wk) & o.experiment_group.isin(grp) & o.promo.isin(promo)]
if f.empty: st.warning("No orders match the filters."); st.stop()

cust = f.groupby("customer_id").size()
c = st.columns(7)
c[0].metric("Orders", f"{len(f):,}"); c[1].metric("GMV (INR M)", f"{f.gmv.sum()/1e6:.2f}")
c[2].metric("AOV (INR)", f"{f.gmv.mean():.0f}"); c[3].metric("Margin / order (INR)", f"{f.contribution.mean():.1f}")
c[4].metric("Repeat rate (2+ orders)", f"{100*(cust>=2).mean():.1f}%"); c[5].metric("On-time vs promise", f"{100*f.on_time.mean():.1f}%")
c[6].metric("Avg delivery (min)", f"{f.delivered_minutes.mean():.1f}")
st.caption("On-time is measured against the promise: night promises 15 minutes, day 10, so compare delivery minutes (right-hand metric) across bands, not on-time % alone.")

tabs = st.tabs(["Trend", "Unit economics", "Drill-down", "Experiment", "Scenarios", "Retention", "Data quality"])
with tabs[0]:
    w = f.groupby(["week_no", "hour_band"]).agg(orders=("order_id", "size"), cm=("contribution", "mean"), mins=("delivered_minutes", "mean")).reset_index()
    a, b = st.columns(2)
    a.plotly_chart(px.bar(w, x="week_no", y="orders", color="hour_band", title="Orders per week"), width="stretch")
    b.plotly_chart(px.line(w, x="week_no", y="cm", color="hour_band", markers=True, title="Margin per order (INR)"), width="stretch")
    a.plotly_chart(px.line(w, x="week_no", y="mins", color="hour_band", markers=True, title="Average delivery minutes"), width="stretch")
    w2 = f.groupby("week_no").agg(aov=("gmv", "mean"), refund=("refund_gmv", "sum"), gmv=("gmv", "sum")).reset_index(); w2["refund_rate_pct"] = 100 * w2.refund / w2.gmv
    b.plotly_chart(px.line(w2, x="week_no", y="refund_rate_pct", markers=True, title="Refund rate (% of GMV)"), width="stretch")
with tabs[1]:
    s = f.groupby("hour_band")[["net_revenue", "rider_cost", "packaging_cost", "night_store_cost", "contribution"]].mean().reindex(BANDS).dropna(how="all").round(2)
    st.subheader("Per-order margin build-up by hour band (INR)"); st.dataframe(s, width="stretch")
    h = f.groupby("hr").agg(orders=("order_id", "size"), cm=("contribution", "mean")).reset_index(); h["loss"] = h.cm < 0
    st.plotly_chart(px.bar(h, x="hr", y="cm", color="loss", title="Margin per order by hour (IST)", color_discrete_map={True: "#c0392b", False: "#2a9d8f"}), width="stretch")
    st.subheader("Margin per order: city x hour band"); st.dataframe(f.groupby(["city", "hour_band"]).contribution.mean().unstack().round(1), width="stretch")
    pn = f[f.is_night].groupby("promo").agg(orders=("order_id", "size"), aov=("gmv", "mean"), discount=("discount", "mean"), cm=("contribution", "mean")).round(2)
    st.subheader("Night orders by promo (NIGHT15 gives no AOV lift)"); st.dataframe(pn, width="stretch")
with tabs[2]:
    st.subheader("City -> store -> hour")
    st.dataframe(f.groupby("city").agg(orders=("order_id", "size"), aov=("gmv", "mean"), cm=("contribution", "mean"), on_time=("on_time", "mean"), minutes=("delivered_minutes", "mean")).round(2), width="stretch")
    pick = st.selectbox("Drill into city", sorted(f.city.unique())); fs = f[f.city == pick]
    st.dataframe(fs.groupby("store_id").agg(orders=("order_id", "size"), cm=("contribution", "mean"), on_time=("on_time", "mean"), night_enabled=("night_enabled", "first")).round(2), width="stretch")
    sp = st.selectbox("Drill into store", sorted(fs.store_id.unique()))
    hh = fs[fs.store_id == sp].groupby("hr").agg(orders=("order_id", "size"), cm=("contribution", "mean")).reset_index()
    st.plotly_chart(px.bar(hh, x="hr", y="orders", title=f"{sp}: orders by hour"), width="stretch")
    st.download_button("Download filtered orders (CSV)", f.drop(columns=["ts_ist"]).to_csv(index=False), "filtered_orders.csv")
with tabs[3]:
    st.subheader("Free delivery vs control: night orders since launch (cities and weeks from the sidebar; group and promo filters are ignored here)")
    lo = max(wk[0], 9); n = o[o.is_night & o.since_launch & o.city.isin(city) & o.week_no.between(lo, wk[1])]
    u = users[users.city.isin(city)].set_index("customer_id")
    u["night"] = n.groupby("customer_id").size(); u["varm"] = (n.net_revenue - n.rider_cost - n.packaging_cost).groupby(n.customer_id).sum()
    u = u.fillna({"night": 0, "varm": 0}); F, C = u[u.experiment_group == "free_delivery"], u[u.experiment_group == "control"]
    if wk[1] < 9 or len(F) < 100 or len(C) < 100: st.info("Pick weeks that include 9-16.")
    else:
        def diff(m):
            d = F[m].mean() - C[m].mean(); se = np.sqrt(F[m].var() / len(F) + C[m].var() / len(C)); return d, d - 1.96 * se, d + 1.96 * se
        r = pd.DataFrame({"assigned_users": [len(F), len(C)], "night_orders": [F.night.sum(), C.night.sum()], "night_orders_per_user": [F.night.mean(), C.night.mean()],
                          "conversion_pct": [100 * (F.night > 0).mean(), 100 * (C.night > 0).mean()], "var_margin_per_user": [F.varm.mean(), C.varm.mean()]}, index=["free_delivery", "control"]).round(3)
        st.dataframe(r, width="stretch")
        d1, l1, h1 = diff("night"); d2, l2, h2 = diff("varm")
        m = st.columns(3)
        m[0].metric("Lift: night orders per user", f"{100 * d1 / C.night.mean():+.1f}%", f"95% CI {100 * l1 / C.night.mean():+.1f}% to {100 * h1 / C.night.mean():+.1f}%", delta_color="off")
        m[1].metric("Margin per user, free minus control", f"{d2:+.2f} INR", f"95% CI {l2:+.2f} to {h2:+.2f}", delta_color="off")
        m[2].metric("Break-even lift needed", f"{100 * (C.varm.sum() / C.night.sum() / (F.varm.sum() / F.night.sum()) - 1):+.0f}%")
    wl = pd.read_csv("outputs/m4_weekly_lift.csv")
    fig = go.Figure([go.Scatter(x=wl.week_since_launch, y=wl.lift_pct, mode="lines+markers", error_y=dict(type="data", symmetric=False, array=wl.lift_hi - wl.lift_pct, arrayminus=wl.lift_pct - wl.lift_lo), name="lift")])
    fig.add_hline(y=0, line_dash="dot"); fig.update_layout(title="Weekly lift in night orders per user, all cities (95% CI): novelty fades", xaxis_title="Week since launch", yaxis_title="Lift %")
    st.plotly_chart(fig, width="stretch")
    st.subheader("Does the margin loss hold in every segment?"); st.dataframe(pd.read_csv("outputs/bonus_heterogeneity.csv"), width="stretch")
with tabs[4]:
    st.subheader("What-if: night policy (fee restored to INR 25, volumes from the control group)")
    sc = pd.read_csv("outputs/bonus_window_scenarios.csv")
    rule = st.radio("How does night store cost scale with the window?", sorted(sc.cost_rule.unique()), horizontal=True)
    cols = st.columns(4); picks = {}
    for i, cty in enumerate(sorted(sc.city.unique())):
        picks[cty] = cols[i].selectbox(f"{cty}: night window", ["paused", 1, 2, 3, 4], index=4, format_func=lambda x: x if x == "paused" else f"{x} h")
    tot = 0; rows = []
    for cty, hrs in picks.items():
        v = 0 if hrs == "paused" else sc[(sc.city == cty) & (sc.window_hours == hrs) & (sc.cost_rule == rule)].cm_8wk.iloc[0]; tot += v; rows.append((cty, hrs, round(v)))
    st.dataframe(pd.DataFrame(rows, columns=["city", "window", "night contribution, INR per 8 weeks"]), width="stretch")
    st.metric("Total night contribution per 8 weeks", f"INR {tot:,.0f}", f"vs status quo INR {o[o.is_night & o.since_launch].contribution.sum():,.0f}", delta_color="off")
    st.caption("Assumes demand outside a shortened window is lost. Whether the INR 2,300 store cost shrinks with fewer hours is not in the data: confirm with operations before acting.")
    st.dataframe(sc.pivot_table(index=["cost_rule", "city"], columns="window_hours", values="cm_8wk").round(0), width="stretch")
with tabs[5]:
    ret = pd.read_csv("outputs/bonus_retention_curve.csv"); rr = ret[ret.k > 0].melt(id_vars="k", var_name="group", value_name="retained"); rr = rr[rr.group != "all"]; rr["retained_pct"] = 100 * rr.retained
    st.plotly_chart(px.line(rr, x="k", y="retained_pct", color="group", markers=True, title="% of night customers ordering at night k weeks after their first night order"), width="stretch")
    st.caption("A habit would show retention climbing with time. It is flat at about 32% and the free-delivery edge disappears by week 6-7.")
with tabs[6]:
    st.subheader("Data-quality log (counts before and after)"); st.dataframe(pd.read_csv("outputs/dq_log.csv"), width="stretch")
