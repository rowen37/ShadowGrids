"""Seasonal/trend-adjusted robustness for the event-bump link (companion to analysis.py).

Why: permit issuance has a strong calendar shape (A3: Oct ~10.3% of the year's
permits, Apr ~5.6%), so a raw +/-90d pre/post comparison makes post windows
that land in the low season mechanically negative - a sign-cancellation channel
that dampens the event-magnitude <-> bump correlation.  Three checks:

  B1  same-calendar-window baseline (non-parametric)
      expected_post = mean permits in the SAME (+/-90d) calendar window in
      other years (-4..-1, +1..+4); every reference window must lie inside the
      county's permit-data span and not overlap any event's post window.
      adj_bump = post - expected.  Also gates events whose own pre/post
      windows are not fully observed (analysis.py keeps those, truncated).
      -> permutation correlation of peak_fraction against the raw bump
         (ungated, replicating analysis.py; and on the adj subsample) and
         against adj_bump, per state and pooled.

  B2  county-month exposure panel (regression twin of the bump)
      exposure = share of a month's days inside [0,90) days after an event;
      PPML permits ~ exposure | county FE + yearmonth FE, county-clustered.
      Seasonality and common shocks are absorbed by yearmonth FE.  Also a
      strong-event variant (peak >= 20%).

  B3  CA PSPS DiD with SCE-territory counties removed from the control pool
      (diagnostic only): LA / Orange / Riverside also saw PSPS shutoffs inside
      the post window, so they are contaminated controls.  Single drops, the
      all-three drop, and year-1 / year-2+ windows on the cleaned pool.

Outputs: outputs_correlation/seasonal_bump.csv (per-event B1 table),
seasonal_panel.csv (B2 fits), seasonal_did.csv (B3); everything also printed.

Run: .venv/bin/python analysis_seasonal.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pyfixest as pf

from analysis import OUTAGES, PERMITS, SEED, WINDOW_DAYS, find_events  # same dir

ROOT = Path(__file__).resolve().parents[2]
OUTDIR = ROOT / "output" / "analysis" / "all" / "tables"
OFFSET = pd.Timedelta(days=WINDOW_DAYS)
REF_YEARS = (-4, -3, -2, -1, 1, 2, 3, 4)
STRONG = 0.20          # "strong event" threshold for the B2 variant
STATE = {"06": "CA", "42": "PA", "48": "TX"}


def state_of(fips: str) -> str:
    return STATE.get(fips[:2], fips[:2])


def perm_p(x, y, n=10_000, seed=SEED):
    """Pearson r + vectorized two-sided permutation p."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return float("nan"), float("nan")
    xc = x - x.mean()
    r = float(np.corrcoef(x, y)[0, 1])
    rng = np.random.default_rng(seed)
    Y = rng.permuted(np.tile(y, (n, 1)), axis=1)
    Yc = Y - Y.mean(axis=1, keepdims=True)
    rs = Yc.dot(xc) / np.sqrt((xc ** 2).sum() * (Yc ** 2).sum(axis=1))
    p = (np.count_nonzero(np.abs(rs) >= abs(r)) + 1) / (n + 1)
    return r, float(p)


def cnt(s: pd.Series | None, t0, t1) -> int:
    """permits with issued in [t0, t1)."""
    if s is None or len(s) == 0:
        return 0
    return int(s.searchsorted(t1, side="left") - s.searchsorted(t0, side="left"))


# ---------------------------------------------------------------- B1
def b1_baseline(series, ev_dates, events) -> pd.DataFrame:
    rows = []
    for ev in events.itertuples():
        f, d, peak = ev.county_fips, ev.event_date, ev.peak_fraction
        s = series.get(f)
        pre, post = cnt(s, d - OFFSET, d), cnt(s, d, d + OFFSET)
        row = dict(county_fips=f, state=state_of(f), event_date=d.date(), month=d.month,
                   peak_fraction=peak, pre=pre, post=post, raw_bump=post - pre,
                   n_refs=0, expected=np.nan, adj_bump=np.nan)
        if s is not None and len(s) > 0:
            lo, hi = s.iloc[0], s.iloc[-1]
            if lo <= d - OFFSET and d + OFFSET <= hi:   # own windows fully observed
                refs = []
                for dy in REF_YEARS:
                    w0, w1 = d + pd.DateOffset(years=dy), d + pd.DateOffset(years=dy) + OFFSET
                    if w0 < lo or w1 > hi:
                        continue
                    if any(w0 < e + OFFSET and e < w1 for e in ev_dates[f]):
                        continue
                    refs.append(cnt(s, w0, w1))
                if refs:
                    row["n_refs"] = len(refs)
                    row["expected"] = float(np.mean(refs))
                    row["adj_bump"] = post - row["expected"]
        rows.append(row)
    return pd.DataFrame(rows)


def b1_report(b: pd.DataFrame) -> pd.DataFrame:
    out = []
    for label, mask in [("CA", b.state == "CA"), ("PA", b.state == "PA"),
                        ("TX", b.state == "TX"), ("CA+PA", b.state != "TX"),
                        ("pooled", pd.Series(True, index=b.index))]:
        sub = b[mask]
        adj = sub.dropna(subset=["adj_bump"])
        r_u, p_u = perm_p(sub.peak_fraction, sub.raw_bump)          # analysis.py口径(未设门槛)
        r_r, p_r = perm_p(adj.peak_fraction, adj.raw_bump)         # 同一子样本的raw
        r_a, p_a = perm_p(adj.peak_fraction, adj.adj_bump)         # 季节调整后
        out.append(dict(scope=label, n_events=len(sub), r_raw_ungated=r_u, p_raw_ungated=p_u,
                        n_adj=len(adj), r_raw_on_adj=r_r, p_raw_on_adj=p_r,
                        r_adj=r_a, p_adj=p_a))
    return pd.DataFrame(out)


# ---------------------------------------------------------------- B2
def b2_panel(series, daily, events) -> pd.DataFrame:
    ev_map = {f: [(r.event_date, r.peak_fraction) for r in g.itertuples()]
              for f, g in events.groupby("county_fips")}
    dd = daily.copy()
    dd["day"] = pd.to_datetime(dd["day"])
    eag = dd.groupby("county_fips")["day"].agg(lo="min", hi="max")

    prows = []
    for f, s in series.items():
        if f not in ev_map or len(s) == 0:
            continue
        m0 = max(s.iloc[0], eag.loc[f, "lo"]).to_period("M")
        m1 = min(s.iloc[-1], eag.loc[f, "hi"]).to_period("M")
        for per in pd.period_range(m0, m1, freq="M"):
            a0 = per.to_timestamp(how="start")
            a1 = (per + 1).to_timestamp(how="start")
            covered, strong = set(), set()
            for e, peak in ev_map[f]:
                w0, w1 = max(e, a0), min(e + OFFSET, a1)
                tgt = strong if peak >= STRONG else covered
                cur = w0.normalize()
                while cur < w1:
                    tgt.add(cur)
                    cur += pd.Timedelta(days=1)
            prows.append(dict(county_fips=f, state=state_of(f),
                              yearmonth=per.year * 100 + per.month,
                              permits=cnt(s, a0, a1),
                              exposure=len(covered) / per.days_in_month,
                              strong_exposure=len(strong) / per.days_in_month))
    panel = pd.DataFrame(prows)
    panel["place_fe"] = panel["county_fips"]
    return panel


def b2_report(panel: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for label, mask in [("pooled", pd.Series(True, index=panel.index)),
                        ("CA", panel.state == "CA"), ("PA", panel.state == "PA"),
                        ("TX", panel.state == "TX")]:
        p = panel[mask]
        for col, tag in [("exposure", "any event"), ("strong_exposure", f"peak>={STRONG:.0%}")]:
            if p[col].std() == 0 or p.county_fips.nunique() < 3:
                rows.append(dict(scope=label, variant=tag, beta=np.nan, pct=np.nan, se=np.nan,
                                 p=np.nan, n=len(p), clusters=p.county_fips.nunique(),
                                 exposed_months=int((p[col] > 0).sum()),
                                 note="insufficient variation/clusters"))
                continue
            fit = pf.fepois(f"permits ~ {col} | place_fe + yearmonth", data=p,
                             vcov={"CRV1": "county_fips"})
            b = float(fit.coef().iloc[0])
            rows.append(dict(scope=label, variant=tag, beta=b,
                             pct=float(np.expm1(b) * 100), se=float(fit.se().iloc[0]),
                             p=float(fit.pvalue().iloc[0]), n=fit._N,
                             clusters=p.county_fips.nunique(),
                             exposed_months=int((p[col] > 0).sum()), note=""))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- B3
def b3_report() -> pd.DataFrame:
    panel = pd.read_csv(ROOT / "output/analysis/CA/tables/panel.csv",
                        dtype={"county_fips": str, "place_fe": str})

    def did(p, lo=0, hi=24):
        q = p[p.event_k.between(-48, -26) | p.event_k.between(lo, hi)].copy()
        q["inwin"] = q.event_k.between(lo, hi).astype(float)
        fit = pf.fepois("permits ~ inwin:treated | place_fe + yearmonth", data=q,
                        vcov={"CRV1": "county_fips"})
        b = float(fit.coef().iloc[0])
        return b, float(fit.se().iloc[0]), float(fit.pvalue().iloc[0])

    SCE = {"06037": "LA", "06059": "Orange", "06065": "Riverside"}
    rows = []
    for tag, p in [("full panel (16 counties)", panel)] + \
                  [(f"drop {SCE[f]} ({f})", panel[panel.county_fips != f]) for f in SCE] + \
                  [("drop all three (SCE territory)",
                    panel[~panel.county_fips.isin(SCE)])]:
        b, se, pv = did(p)
        rows.append(dict(spec=tag, window="k[0,24] vs pre-fire", beta=b,
                         pct=float(np.expm1(b) * 100), se=se, p=pv))
    clean = panel[~panel.county_fips.isin(SCE)]
    for lo, hi, tag in [(0, 11, "yr1"), (12, 24, "yr2+")]:
        b, se, pv = did(clean, lo, hi)
        rows.append(dict(spec=f"SCE-clean ({tag})", window=f"k[{lo},{hi}] vs pre-fire",
                         beta=b, pct=float(np.expm1(b) * 100), se=se, p=pv))
    return pd.DataFrame(rows)


def main() -> None:
    permits = pd.read_csv(PERMITS, dtype={"county_fips": str})
    dated = permits.loc[permits["issued_date"].astype(str).str.len() == 10].copy()
    dated["issued"] = pd.to_datetime(dated["issued_date"])
    daily = pd.read_csv(OUTAGES, dtype={"fips": str}).rename(columns={"fips": "county_fips"})
    events = find_events(daily)

    series = {f: g["issued"].sort_values().reset_index(drop=True)
              for f, g in dated.groupby("county_fips")}
    ev_dates = {f: sorted(g["event_date"]) for f, g in events.groupby("county_fips")}

    # ---- B1
    b1df = b1_baseline(series, ev_dates, events)
    print("== B1 同比日历窗基线（季节+县内趋势调整后的 bump）==")
    rep = b1_report(b1df)
    print(rep.round(4).to_string(index=False))
    no_permits = b1df[b1df.county_fips.map(lambda f: f not in series or len(series.get(f, [])) == 0)]
    in_span = b1df[b1df.adj_bump.isna() & (b1df.n_refs == 0) & (b1df.county_fips.isin(series)) &
                   b1df.county_fips.map(lambda f: len(series.get(f, [])) > 0)]
    print(f"\n事件总数 {len(b1df)}；无许可数据的县(如Montgomery PA) {len(no_permits)} 个事件；"
          f"自身窗口不完整或无干净参照年 {len(in_span)} 个事件(adj 置空)")
    print("\n按事件月份的均值(样本: adj 可用行)——检验火季机械负号是否消失:")
    adj = b1df.dropna(subset=["adj_bump"])
    mo = adj.groupby("month")[["raw_bump", "adj_bump"]].mean().round(2)
    print(mo.to_string())

    # ---- B2
    panel = b2_panel(series, daily, events)
    print(f"\n== B2 县-月暴露面板（PPML, 县FE+年月FE, 县聚类SE）==")
    print(f"panel: {len(panel)} county-months, {panel.county_fips.nunique()} counties, "
          f"{int((panel.exposure > 0).sum())} exposed months")
    rep2 = b2_report(panel)
    print(rep2.round(4).to_string(index=False))

    # ---- B3
    print("\n== B3 CA PSPS DiD：剔除 SCE 供电区对照（诊断）==")
    rep3 = b3_report()
    print(rep3.round(4).to_string(index=False))

    OUTDIR.mkdir(exist_ok=True)
    b1df.to_csv(OUTDIR / "seasonal_bump.csv", index=False)
    rep.to_csv(OUTDIR / "seasonal_bump_summary.csv", index=False)
    rep2.to_csv(OUTDIR / "seasonal_panel.csv", index=False)
    rep3.to_csv(OUTDIR / "seasonal_did.csv", index=False)
    print(f"\nsaved: {OUTDIR}/seasonal_bump.csv, seasonal_bump_summary.csv, "
          f"seasonal_panel.csv, seasonal_did.csv")


if __name__ == "__main__":
    main()
