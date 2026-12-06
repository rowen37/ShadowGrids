#!/usr/bin/env python3
"""A1+A3: PSPS event study + seasonality on the county-month panel (PPML).

Inputs : dynamic_map/output/permits_CA_features.csv  (permits, dated rows)
         data/eaglei_county_daily.csv               (daily customers_out; used only
                                                       to document that a continuous
                                                       dose spec is uninformative -
                                                       eaglei has NO rows for most
                                                       treated counties in Oct 2019)
Outputs: dynamic_map/output/analysis/
    panel.csv, season_shares.csv
    a1_event_study.png       event-study coefficients (+-24 and long-pre) + A3 shares
    a1a3_results.csv         all coefficients + window-average tests
    a1a3_log.txt             full run log

A1 (event study, PPML, county+month FE, county-clustered SE):
    permits ~ sum_k [ 1[event_k = k] x treated ]  | county_fe + yearmonth_fe
    treated = county on PG&E's official Oct 9-12 2019 PSPS *phase-1* list.
    Event windows: +-24 (headline) and [-48,+24] (long pre, shows that the Oct 2017
    North Bay fires sit inside the short window's pre-period).
    Inference: instead of a fragile 47-term joint Wald (numerically unstable under
    CRV1 with 16 clusters), run window-average regressions - ONE interaction
    coefficient each, robust t-test:
        pre-2017-fire avg  k in [-48,-26]  (true parallel-trends check)
        fire-era avg       k in [-25,-2]   (documents the 2017-fire elevation)
        post avg           k in [0,24]     (headline effect), plus year-1 / year-2+

A3 (seasonality): month SHARES within county-year (permits_im / permits_iy) -
    kills county-year level/trend differences entirely; compares the month shape
    pre (<=2019m10) vs post (>=2019m11), with a Welch t-test on the
    Nov+Dec+Jan ("fire-season aftermath") share.
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyfixest as pf

CODE = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.dirname(CODE)
REPO = os.path.dirname(PIPE)
OUTD = f"{PIPE}/output"
ANALYSIS = f"{OUTD}/analysis"
SRC = f"{OUTD}/permits_CA_features.csv"
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    print(s, flush=True)


import matplotlib.font_manager as fm
for _f in ("PingFang SC", "Heiti SC", "Arial Unicode MS"):
    if any(_f.lower() == f.name.lower() for f in fm.fontManager.ttflist):
        plt.rcParams["font.family"] = _f
        break
plt.rcParams["axes.unicode_minus"] = False

os.makedirs(ANALYSIS, exist_ok=True)

# ---------------------------------------------------------------- 1. panel
df = pd.read_csv(SRC, dtype=str).fillna("")
ym = df.issued_date.str.extract(r"^(\d{4})-(\d{2})", expand=True)
df["y"] = pd.to_numeric(ym[0], errors="coerce")
df["m"] = pd.to_numeric(ym[1], errors="coerce")
d = df[df.y.notna() & df.m.notna()].copy()
d["y"] = d.y.astype(int)
d["m"] = d.m.astype(int)

# gates: data starts <= 2018-06 and ends >= 2019-12 (late entrants and early
# quitters would manufacture fake zeros)
first = d.groupby("place_name").apply(lambda g: g.y.min() * 100 + g.m.min(),
                                      include_groups=False).rename("firstym").reset_index()
last = d.groupby("place_name").apply(lambda g: g.y.max() * 100 + g.m.max(),
                                     include_groups=False).rename("lastym").reset_index()
gates = first.merge(last, on="place_name")
late = set(gates.loc[gates.firstym > 201806, "place_name"])
early_end = set(gates.loc[gates.lastym < 201912, "place_name"])
log(f"places dropped (start after 2018-06): {sorted(late)}")
log(f"places dropped (end before 2019-12): {sorted(early_end)}")

counts = d[~d.place_name.isin(late | early_end)].groupby(
    ["county_fips", "y", "m"]).size().reset_index(name="permits")

fips_all = sorted(counts.county_fips.unique())
grid = [(f, y, m) for f in fips_all for y in range(2000, 2027) for m in range(1, 13)
        if not (y == 2026 and m > 11)]
panel = pd.DataFrame(grid, columns=["county_fips", "y", "m"]).merge(
    counts, on=["county_fips", "y", "m"], how="left").fillna({"permits": 0})
panel["permits"] = panel.permits.astype(int)
panel["yearmonth"] = panel.y * 100 + panel.m

# trim to each county's observed data window (no fake leading/trailing zeros)
f2 = counts.groupby("county_fips").apply(
    lambda g: pd.Series({
        "firstym": int(g.y.min()) * 100 + int(g.loc[g.y == g.y.min(), "m"].min()),
        "lastym": int(g.y.max()) * 100 + int(g.loc[g.y == g.y.max(), "m"].max())}),
    include_groups=False).reset_index()
panel = panel.merge(f2, on="county_fips")
panel = panel[(panel.yearmonth >= panel.firstym) & (panel.yearmonth <= panel.lastym)].copy()
panel["place_fe"] = panel.county_fips
panel["year"] = panel.y

# ---------------------------------------------------------------- 2. treatment
# PG&E Oct 9-12 2019 PSPS, PHASE 1 (Oct 9) official notification list (29 counties)
PGE_PSPS_OCT2019 = {
    "06003", "06005", "06007", "06009", "06011", "06013", "06017", "06021", "06023",
    "06033", "06035", "06041", "06043", "06045", "06047", "06055", "06057",
    "06061", "06063", "06089", "06091", "06093", "06095", "06097",
    "06099", "06103", "06105", "06113", "06115",
}
# county population (Census 2020 vintage) for per-capita rate normalization
COUNTY_POP_2020 = {
    "06001": 1682235, "06009": 45897,  "06019": 999101, "06021": 28580,
    "06037": 9829603, "06041": 262321, "06045": 87677,  "06051": 13764,
    "06053": 434061,  "06055": 138019, "06059": 3186989, "06065": 1542858,
    "06067": 1584224, "06075": 808437, "06077": 779233, "06085": 1936529,
}
panel["pop"] = panel.county_fips.map(COUNTY_POP_2020).astype(float)
panel["treated"] = panel.county_fips.isin(PGE_PSPS_OCT2019).astype(int)
tr = sorted(panel.loc[panel.treated == 1, "county_fips"].unique())
ct = sorted(panel.loc[panel.treated == 0, "county_fips"].unique())
log(f"treated (PG&E phase-1 list, in panel): {tr}")
log(f"control: {ct}")

# eaglei dose - documented, NOT used (measurement gaps disqualify it for this event)
eg = pd.read_csv(f"{REPO}/data/eaglei_county_daily.csv", dtype={"fips": str}).fillna("")
eg = eg[eg.fips.str.startswith("06")]
eg["day"] = pd.to_datetime(eg.day)
eg["co"] = pd.to_numeric(eg.customers_out, errors="coerce").fillna(0)
w = eg[(eg.day >= "2019-10-01") & (eg.day <= "2019-11-30")]
measured = set(w.loc[w.co > 0, "fips"])
log(f"eaglei measured outage in Oct-Nov 2019: {sorted(measured)}")
log(f"treated counties MISSING from eaglei in event window: {sorted(set(tr) - measured)}"
    "  -> continuous-dose spec uninformative; binary official-list spec is primary")

# ---------------------------------------------------------------- 3. A1 event study
panel["event_k"] = (panel.y - 2019) * 12 + (panel.m - 10)   # months from 2019m10


def event_fit(win_lo, win_hi, tag, omit=(-1,)):
    """PPML event study, k clipped to [win_lo, win_hi]; k in *omit* form the
    normalized baseline (default single month k=-1)."""
    p = panel[(panel.event_k >= win_lo - 1) & (panel.event_k <= win_hi)].copy()
    p["k_bin"] = p.event_k.clip(win_lo, win_hi)
    ks = [k for k in sorted(p.k_bin.unique()) if k not in omit]
    for k in ks:                                   # formulaic-safe names: km24 / kp8
        p[f"{'km' if k < 0 else 'kp'}{abs(k)}"] = (p.k_bin == k).astype(float)
    knames = [f"{'km' if k < 0 else 'kp'}{abs(k)}" for k in ks]
    form = "permits ~ " + " + ".join(f"{kn}:treated" for kn in knames) + \
           " | place_fe + yearmonth"
    fit = pf.fepois(form, data=p, vcov={"CRV1": "county_fips"})
    coefs = fit.coef().to_frame("beta").join(fit.se().to_frame("se"))
    log(f"{tag}: converged, {len(coefs)} terms, n={fit._N} (baseline k={omit})")
    return fit, coefs, ks


def coef_k(coefs, k):
    t = f"{'km' if k < 0 else 'kp'}{abs(k)}:treated"
    if t in coefs.index:
        return float(coefs.loc[t, "beta"]), float(coefs.loc[t, "se"])
    return np.nan, np.nan


# staircase spec: everything relative to the PRE-2017-FIRE era average
# (a single-month k=-1 baseline is fragile: Sep-2019 was itself elevated for
# treated counties, dragging all pre-coefficients negative)
BASE = tuple(range(-48, -25))          # k in [-48,-26] = the omitted baseline
fitS, cS, ksS = event_fit(-48, 24, "A1 staircase (baseline = pre-fire era)",
                          omit=BASE)
# long-pre spec with k=-1 baseline: only to VISUALIZE pre-fire flatness
fitL, cL, ksL = event_fit(-48, 24, "A1 long-pre (k=-1 baseline)")


def window_avg(sample_lo, sample_hi, win_lo, win_hi, tag, allow_extra=None):
    """ONE-coefficient window-average test on a RESTRICTED sample: months inside
    [win_lo,win_hi] vs the rest of the sample period (robust alternative to a
    fragile many-term joint Wald under CRV1 with 16 clusters).  Restricting the
    sample keeps the reference period clean (e.g. post vs pre-fire only)."""
    p = panel.copy()
    m = (p.event_k >= sample_lo) & (p.event_k <= sample_hi)
    if allow_extra is not None:
        extra_lo, extra_hi = allow_extra
        m |= (p.event_k >= extra_lo) & (p.event_k <= extra_hi)
    p = p[m]
    p["inwin"] = ((p.event_k >= win_lo) & (p.event_k <= win_hi)).astype(float)
    fit = pf.fepois("permits ~ inwin:treated | place_fe + yearmonth",
                    data=p, vcov={"CRV1": "county_fips"})
    b = float(fit.coef().iloc[0]); se = float(fit.se().iloc[0])
    pv = float(fit.pvalue().iloc[0])
    log(f"window-avg {tag:34s} k in [{win_lo},{win_hi}] vs sample "
        f"[{sample_lo},{sample_hi}]: beta={b:8.4f}  se={se:7.4f}  p={pv:.4f}  "
        f"-> {(np.exp(b)-1)*100:+.1f}%")
    return dict(spec="A1_window_avg", term=f"avg_k[{win_lo},{win_hi}]", beta=b, se=se, p=pv)


log("\nwindow-average effects (restricted-sample single-coefficient tests):")
res_rows = []
# parallel trends: drift WITHIN the pre-fire era (first half vs second half)
res_rows.append(window_avg(-48, -26, -36, -26, "pre-fire era drift (late vs early half)"))
# fire era vs pre-fire baseline
res_rows.append(window_avg(-48, -2, -25, -2, "2017-fire era vs pre-fire"))
# post vs pre-fire (headline)
res_rows.append(window_avg(-48, -26, 0, 24, "post-PSPS vs pre-fire (headline)",
                            allow_extra=(0, 24)))
res_rows.append(window_avg(-48, -26, 0, 11, "post-PSPS yr1 vs pre-fire",
                            allow_extra=(0, 11)))
res_rows.append(window_avg(-48, -26, 12, 24, "post-PSPS yr2+ vs pre-fire",
                            allow_extra=(12, 24)))
# post vs fire era (incremental effect of the PSPS on top of the fire-era level)
res_rows.append(window_avg(-25, 24, 0, 24, "post-PSPS vs fire era (incremental)"))

for k in ksS:
    b, se = coef_k(cS, k)
    res_rows.append(dict(spec="A1_staircase", term=f"k={k}", beta=b, se=se, p=np.nan))


def pairs_cluster_bootstrap(sample_lo, sample_hi, win_lo, win_hi, tag, n_boot=300, seed=42):
    """Pairs cluster bootstrap (resample the 16 county-groups with replacement,
    re-estimate the window-average PPML) - reliable inference when CRV1 with
    few clusters is fragile.  Returns (point beta, bootstrap SE, two-sided p)."""
    rng = np.random.default_rng(seed)
    p = panel.copy()
    m = (p.event_k >= sample_lo) & (p.event_k <= sample_hi)
    if win_lo >= 0:                    # headline-style restricted sample
        m |= (p.event_k >= win_lo) & (p.event_k <= win_hi)
    p = p[m].copy()
    p["inwin"] = ((p.event_k >= win_lo) & (p.event_k <= win_hi)).astype(float)
    groups = p.county_fips.unique()
    betas = []
    for b_ in range(n_boot):
        draw = rng.choice(groups, size=len(groups), replace=True)
        parts = []
        for j, g in enumerate(draw):
            q = p[p.county_fips == g].copy()
            q["bcl"] = j          # bootstrap cluster id (duplicates share an id)
            parts.append(q)
        bdf = pd.concat(parts, ignore_index=True)
        try:
            f = pf.fepois("permits ~ inwin:treated | place_fe + yearmonth",
                          data=bdf, vcov={"CRV1": "bcl"})
            betas.append(float(f.coef().iloc[0]))
        except Exception:
            continue
    betas = np.array(betas)
    base = p.copy()
    f0 = pf.fepois("permits ~ inwin:treated | place_fe + yearmonth",
                   data=base, vcov={"CRV1": "county_fips"})
    b0 = float(f0.coef().iloc[0])
    se_b = float(betas.std(ddof=1))
    # bootstrap-t would need per-rep SEs; percentile p is fine for a report
    p_two = float(2 * min((betas <= 0).mean(), (betas >= 0).mean()))
    log(f"bootstrap {tag:34s}: beta={b0:8.4f}  boot-SE={se_b:7.4f}  "
        f"pct-p={p_two:.4f}  (n_boot ok={len(betas)})  "
        f"-> {(np.exp(b0)-1)*100:+.1f}%  [CI5,95: {(np.exp(np.percentile(betas,5))-1)*100:+.0f}%, "
        f"{(np.exp(np.percentile(betas,95))-1)*100:+.0f}%]")
    return dict(spec="A1_boot", term=f"boot_avg_k[{win_lo},{win_hi}]", beta=b0,
                se=se_b, p=p_two)


log("\npairs-cluster bootstrap (300 draws, resampled county-groups):")
res_rows.append(pairs_cluster_bootstrap(-48, -2, -25, -2, "2017-fire era vs pre-fire"))
res_rows.append(pairs_cluster_bootstrap(-48, -26, 0, 24, "post-PSPS vs pre-fire"))
res_rows.append(pairs_cluster_bootstrap(-48, -26, 0, 11, "post-PSPS yr1 vs pre-fire"))
res_rows.append(pairs_cluster_bootstrap(-25, 24, 0, 24, "post vs fire era (incremental)"))
for k in ksL:
    b, se = coef_k(cL, k)
    res_rows.append(dict(spec="A1_longpre_k-1base", term=f"k={k}", beta=b, se=se, p=np.nan))

# ---------------------------------------------------------------- 4. A3 seasonality (shares)
# month share within county-year: s_iym = permits_iym / permits_iy. Kills county-year
# levels/trends entirely -> pure month-shape comparison, pre vs post.
cy = panel.groupby(["county_fips", "y"]).agg(
    year_total=("permits", "sum"), n_months=("m", "count")).reset_index()
sh = panel.merge(cy, on=["county_fips", "y"])
# partial county-years (<12 observed months, e.g. everyone's 2026, a county's
# entry/exit year) mechanically distort month shares -> drop them
n_partial = len(sh[sh.n_months < 12])
sh = sh[(sh.n_months == 12) & (sh.year_total > 0)].copy()
log(f"A3: dropped {n_partial} partial county-year month rows "
    f"({(sh.n_months < 12).sum()} kept partial)")
sh["share"] = sh.permits / sh.year_total
sh["post"] = (sh.yearmonth >= 201911).astype(int)

log("\nA3 seasonality: mean month-share, pre (<=2019m10) vs post (>=2019m11):")
prof = sh.groupby(["m", "post"]).share.mean().unstack()
prof.columns = ["pre", "post"]
prof["diff"] = prof.post - prof.pre
log(prof.round(4).to_string())

sh["month_c"] = sh.m.astype(str)
fit_a3 = pf.fepois("share ~ C(month_c) * post | place_fe + year",
                   data=sh, vcov={"CRV1": "county_fips"})
g = fit_a3.coef().to_frame("beta").join(fit_a3.se().to_frame("se"))
log("\ngamma'_m (post x month, share spec):")
for t, r in g.iterrows():
    if ":post" in t and t.startswith("C(month_c)"):
        log(f"   {t:24s} {r.beta:8.4f} (se {r.se:.4f})")
        res_rows.append(dict(spec="A3_share", term=t, beta=float(r.beta),
                             se=float(r.se), p=float(fit_a3.pvalue().loc[t])))

# Nov+Dec+Jan ("fire-season aftermath") share: pre vs post, Welch t-test
ndj = sh[sh.m.isin([11, 12, 1])].groupby(["county_fips", "y", "post"]).share.sum().reset_index()
pre_ndj = ndj.loc[ndj.post == 0, "share"]
post_ndj = ndj.loc[ndj.post == 1, "share"]
from scipy import stats as _stats
t_ndj, p_ndj = _stats.ttest_ind(post_ndj, pre_ndj, equal_var=False)
log(f"\nNov+Dec+Jan share: pre mean={pre_ndj.mean():.4f} (n={len(pre_ndj)} county-years) "
    f"vs post mean={post_ndj.mean():.4f} (n={len(post_ndj)}); Welch t={t_ndj:.3f}, p={p_ndj:.4f}")

# ---------------------------------------------------------------- 5. figures
fig = plt.figure(figsize=(13.5, 8.4))
# ---- separate figure 2: raw monthly counts + per-100k rate (stacked) ----
fig2, (ax3, ax4) = plt.subplots(2, 1, figsize=(13.5, 8.2), sharex=True)
ms = panel.groupby(["y", "m", "treated"]).permits.sum().reset_index()
for tv, color, lbl in ((1, "#c0392b", "处理组（PG&E phase-1 PSPS 县）"),
                       (0, "#2a7ab0", "对照组")):
    q = ms[ms.treated == tv].copy()
    q["date"] = q.y + (q.m - 1) / 12
    ax3.plot(q.date, q.permits, lw=0.9 if tv else 0.9,
             color=color, label=lbl, alpha=0.9)
    # 12-month centered rolling mean for readability
    q = q.sort_values("date")
    ax3.plot(q.date, q.permits.rolling(12, center=True, min_periods=6).mean(),
             lw=2.2, color=color)
ax3.axvline(2019 + 9 / 12, color="#e07b2a", lw=1.1, ls="--", label="2019m10 PSPS")
ax3.axvline(2017 + 9 / 12, color="#c0392b", lw=1.0, ls=":", label="2017m10 北湾大火")
ax3.set_title("月度签发总量（原始 + 12 月滚动均值）：处理组 vs 对照组", fontsize=11)
ax3.set_ylabel("当月签发数"); ax3.set_xlabel("年")
ax3.set_ylim(0, None)
ax3.margins(y=0.12)
ax3.legend(fontsize=9, loc="upper left")

# per-100k-residents monthly rate - the two groups differ 40x in population
# (562k vs 22.8M), so raw counts leave the treated line flat at the bottom;
# the rate panel puts both on a comparable scale
rs = panel.groupby(["y", "m", "treated"]).agg(
    permits=("permits", "sum"), pop=("pop", "max")).reset_index()
rs["date"] = rs.y + (rs.m - 1) / 12
for tv, color, lbl in ((1, "#c0392b", "处理组（PG&E phase-1 PSPS 县）"),
                       (0, "#2a7ab0", "对照组")):
    q = rs[rs.treated == tv].sort_values("date").copy()
    q["rate"] = q.permits / q["pop"] * 1e5          # permits per 100k residents / month
    ax4.plot(q.date, q.rate, lw=0.8, color=color, alpha=0.45)
    ax4.plot(q.date, q.rate.rolling(12, center=True, min_periods=6).mean(),
             lw=2.2, color=color, label=lbl)
ax4.axvline(2019 + 9 / 12, color="#e07b2a", lw=1.1, ls="--", label="2019m10 PSPS")
ax4.axvline(2017 + 9 / 12, color="#c0392b", lw=1.0, ls=":", label="2017m10 北湾大火")
ax4.set_title("每 10 万居民月均签发率（原始 + 12 月滚动均值）——两组规模标准化后可直接比较",
              fontsize=11)
ax4.set_ylabel("签发数 / 10万居民 / 月"); ax4.set_xlabel("年")
ax4.margins(y=0.12)
ax4.legend(fontsize=9, loc="upper left")

# panel 1: staircase, baseline = pre-2017-fire era average
ax1 = fig.add_subplot(2, 1, 1)
xsS = [k for k in range(-25, 25)]
bsS = [coef_k(cS, k)[0] for k in xsS]
sesS = [coef_k(cS, k)[1] for k in xsS]
ptsS = [(k, b, se) for k, b, se in zip(xsS, bsS, sesS) if np.isfinite(b)]
xsS_, bsS_, sesS_ = zip(*ptsS)
ax1.errorbar(xsS_, bsS_, yerr=np.array(sesS_) * 1.96,
             fmt="o", ms=3.2, lw=1, color="#2a7ab0", ecolor="#9fb6cd", capsize=1.5)
ax1.axhline(0, color="#666", lw=0.8)
ax1.axvline(0, color="#e07b2a", lw=1.1, ls="--", label="2019m10 PSPS")
ax1.axvspan(-25, -1, color="#c0392b", alpha=0.06)
ax1.text(-12, ax1.get_ylim()[1] * 0.85, "2017 火灾—2019 PSPS 之间", fontsize=8.5,
         ha="center", color="#c0392b")
ax1.set_title("阶梯效应：基准 = 2017 火灾前时代平均（k∈[-48,-26]）", fontsize=11)
ax1.set_ylabel("βk"); ax1.legend(fontsize=9)

# panel 2: k=-1 baseline, full window - shows pre-fire flatness + fire-era lift
ax2 = fig.add_subplot(2, 1, 2, sharex=ax1)
xsL = [k for k in range(-48, 25) if k != -1]
bsL = [coef_k(cL, k)[0] for k in xsL]
sesL = [coef_k(cL, k)[1] for k in xsL]
ptsL = [(k, b, se) for k, b, se in zip(xsL, bsL, sesL) if np.isfinite(b)]
xsL_, bsL_, sesL_ = zip(*ptsL)
big = [(k, b) for k, b in zip(xsL_, bsL_) if abs(b) > 4]   # separation outliers
ax2.errorbar(xsL_, bsL_, yerr=np.array(sesL_) * 1.96,
             fmt="o", ms=3.0, lw=1, color="#2a7ab0", ecolor="#9fb6cd", capsize=1.4)
ax2.axhline(0, color="#666", lw=0.8)
ax2.axvline(0, color="#e07b2a", lw=1.1, ls="--", label="2019m10 PSPS")
ax2.axvline(-24, color="#c0392b", lw=1.0, ls=":",
            label="2017m10 北湾大火（Tubbs/Redwood Valley）")
if big:
    ax2.annotate(f"分离伪值 k={big[0][0]} 已截断显示（原始值 {big[0][1]:.0f}）",
                 xy=(big[0][0] + 2, 3.0), fontsize=8, color="#c0392b",
                 ha="left", va="top")
ax2.set_ylim(-4, 4)
ax2.set_yticks([-4, -2, 0, 2, 4])
ax2.set_title("基准 = k=-1（2019m9）：2017 火灾前基本贴零（平行趋势），火灾后抬升，"
             "PSPS 后再上移", fontsize=11)
ax2.set_ylabel("βk"); ax2.set_xlabel("事件时间（月）", fontsize=10)
ax2.legend(fontsize=9)
# share x between event panels only

fig.suptitle("A1 事件研究（PPML，县聚类 SE）", fontsize=13)
fig.tight_layout()
fig.savefig(f"{ANALYSIS}/a1_event_study.png", dpi=160)

fig2.suptitle("月度签发动态：处理组 vs 对照组", fontsize=13)
fig2.tight_layout()
fig2.savefig(f"{ANALYSIS}/a1_monthly_series.png", dpi=160)

# ---------------------------------------------------------------- 6. outputs
res = pd.DataFrame(res_rows)
res.to_csv(f"{ANALYSIS}/a1_results.csv", index=False)
panel.to_csv(f"{ANALYSIS}/panel.csv", index=False)
with open(f"{ANALYSIS}/a1_log.txt", "w") as f:
    f.write("\n".join(LOG))
log(f"\nwrote: {ANALYSIS}/a1_event_study.png, a1_monthly_series.png, "
    f"a1_results.csv, panel.csv, a1_log.txt")

b_post = [r for r in res_rows if r["term"] == "boot_avg_k[0,24]"][0]
log(f"\nHEADLINE (post-PSPS vs pre-fire era, pairs-cluster bootstrap): "
    f"{(np.exp(b_post['beta'])-1)*100:+.1f}% permits in treated vs control counties "
    f"(boot-SE {b_post['se']:.3f}, pct-p {b_post['p']:.3f})")
