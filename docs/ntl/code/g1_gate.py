"""
g1_gate.py
==========
G1 phenomenon gate (pre-registered in SESSION_HANDOFF §5 / frozen_config):

  Can the outage-persistent illumination layer be distinguished from the
  placebo null at the pixel level?  Deep-interruption-night z_F distribution
  vs placebo z distribution.

Primary tests (pre-specified):
  T1  two-sample KS, pooled observed z vs pooled placebo z (all gated
      pixels, 18 measurable events)
  T2  excess share: share(z_obs > 1.645) vs the placebo-calibrated null
      rate (empirical share of placebo z > 1.645; nominal 5% reported too),
      one-sided binomial on pooled pixels
  T3  event-level paired Wilcoxon signed-rank: per-event observed excess
      share vs that event's own placebo excess share (n=18 events) --
      the inferential unit that is robust to spatial autocorrelation

Robustness (pre-declared): z* in {1.28, 1.645, 2.33}; drop events with
deep∩img <= 2 nights; drop snow-sensitivity events (IceStorm_OKC, Uri_Houston).

Placebo draws are reproduced EXACTLY as in e3_measurement.py (recorded
seeds 1000+pool index, same window length L, same pre stack) and verified
against the saved E3 arrays before testing.

PASS rule (one-sided, in the excess direction):
  G1 PASS  iff  T2 p < 0.05  AND  T3 p < 0.05   (T1 reported as supporting
  evidence on distributional shape; a PASS with T1 p >= 0.05 is flagged).

Outputs:
  data/result/g1_gate_summary.csv    per-event shares/p-values
  data/result/g1_gate_verdict.json   pooled tests + verdict
  data/result/g1_pooled_z.npz        pooled z vectors (for the paper figure)
"""

import os, json
import numpy as np
import pandas as pd
from scipy import stats

from e3_measurement import (POOL, NTL, SEEDS, K_PLACEBO, OUTD, WS,
                            load_aligned)

Z_SENS = [1.28, 1.645, 2.33]
Z_STAR = 1.645
SNOW_EVENTS = {'IceStorm_OKC', 'Uri_Houston'}


def reproduce_event(ev, npz):
    """Recompute placebo draws exactly as E3 did; verify against saved arrays."""
    pre_stack, pre_dates, post_stack, post_dates, _, _ = load_aligned(ev)
    baseline = np.nanmedian(pre_stack, axis=0)

    ok = np.allclose(baseline, npz['baseline'], atol=1e-4, rtol=1e-5)
    deep_avail = pd.DatetimeIndex(npz['deep_avail'].astype('datetime64[ns]'))
    L = len(deep_avail)
    rng = np.random.default_rng(SEEDS[ev])
    Lsamp = min(L, len(pre_dates))
    Fp = np.full((K_PLACEBO,) + baseline.shape, np.nan)
    for _ in range(K_PLACEBO):
        sel = rng.choice(len(pre_dates), Lsamp, replace=False)
        with np.errstate(divide='ignore', invalid='ignore'):
            Fp[_] = np.nanmedian(pre_stack[sel], axis=0) / baseline
    pl_mean, pl_std = np.nanmean(Fp, axis=0), np.nanstd(Fp, axis=0, ddof=1)
    ok &= np.allclose(pl_mean, npz['placebo_mean'], atol=1e-4, rtol=1e-4)
    if not ok:
        raise AssertionError(f'{ev}: placebo reproduction mismatch vs E3 arrays')

    didx = np.array([np.where(post_dates == d)[0][0] for d in deep_avail])
    with np.errstate(divide='ignore', invalid='ignore'):
        F = np.nanmedian(post_stack[didx], axis=0) / baseline
    var = np.where(pl_std > 1e-12, pl_std, 1.0)
    z_obs = np.where(pl_std > 1e-12, (F - pl_mean) / var, 0.0)
    z_pl = (Fp - pl_mean[None]) / np.where(pl_std[None] > 1e-12, pl_std[None], 1.0)
    ok &= np.allclose(z_obs, npz['z'], atol=1e-3, rtol=1e-3)
    if not ok:
        raise AssertionError(f'{ev}: z reproduction mismatch vs E3 arrays')
    return z_obs, z_pl


def binom_p(shares_ok, n, p0):
    """One-sided binomial p for observed count vs null rate p0 (excess)."""
    k = int(round(shares_ok * n))
    return stats.binomtest(k, n, p0, alternative='greater').pvalue


def main():
    print('=' * 92)
    print('G1 phenomenon gate · observed z vs placebo z · pre-specified tests')
    print('=' * 92)

    rows, obs_pool, pl_pool = [], [], []
    evs_ok = []
    for ev in POOL:
        f = os.path.join(OUTD, f'{ev}.npz')
        if not os.path.exists(f):
            print(f'  {ev:24s} skipped (E3 FAIL, no measurement)')
            continue
        npz = np.load(f)
        z_obs, z_pl = reproduce_event(ev, npz)
        gate = npz['gate']
        n_deep = len(npz['deep_avail'])
        o, p = z_obs[gate], z_pl[:, gate].ravel()
        obs_pool.append(o); pl_pool.append(p); evs_ok.append(ev)
        row = {'event': ev, 'n_deep_avail': n_deep, 'n_pix': int(gate.sum())}
        for zs in Z_SENS:
            row[f'obs_share_z{zs}'] = float((o > zs).mean())
            row[f'pl_share_z{zs}'] = float((p > zs).mean())
        rows.append(row)

    obs = np.concatenate(obs_pool); pl = np.concatenate(pl_pool)
    df = pd.DataFrame(rows)

    # T1 pooled KS
    ks_D, ks_p = stats.ks_2samp(obs, pl)
    # T2 pooled excess share at z*
    pl_rate = float((pl > Z_STAR).mean())
    obs_rate = float((obs > Z_STAR).mean())
    t2_p_emp = binom_p(obs_rate, len(obs), pl_rate)
    t2_p_nom = binom_p(obs_rate, len(obs), 0.05)
    # T3 event-level paired Wilcoxon (obs share vs own placebo share)
    d = df[f'obs_share_z{Z_STAR}'] - df[f'pl_share_z{Z_STAR}']
    w_p = stats.wilcoxon(df[f'obs_share_z{Z_STAR}'], df[f'pl_share_z{Z_STAR}'],
                         alternative='greater', zero_method='wilcox').pvalue
    n_pos = int((d > 0).sum())

    verdict = 'PASS' if (t2_p_emp < 0.05 and w_p < 0.05) else 'FAIL'
    if verdict == 'PASS' and ks_p >= 0.05:
        verdict = 'PASS* (KS not significant -- excess is tail-only, see shares)'

    # robustness: 3 subsets x 3 thresholds, each with pooled shares and
    # event-level paired Wilcoxon (patch 2026-09-23: drop-subsets previously
    # ran at Z_STAR only; full-sample per-threshold event-level test added)
    rob = {}
    subsets = (('full', np.ones(len(df), dtype=bool)),
               ('drop L<=2', (df.n_deep_avail > 2).values),
               ('drop snow', (~df.event.isin(SNOW_EVENTS)).values))
    for zs in Z_SENS:
        r0 = float((pl > zs).mean()); r1 = float((obs > zs).mean())
        rob[f'z*={zs}'] = {'obs': round(r1, 4), 'placebo': round(r0, 4),
                           'p': binom_p(r1, len(obs), r0)}
    for name, keep in subsets:
        idx = np.where(keep)[0]
        sub = df.iloc[idx]
        o2 = np.concatenate([obs_pool[i] for i in idx])
        p2 = np.concatenate([pl_pool[i] for i in idx])
        rob[name] = {'n_ev': int(keep.sum())}
        for zs in Z_SENS:
            r0, r1 = float((p2 > zs).mean()), float((o2 > zs).mean())
            w2 = stats.wilcoxon(sub[f'obs_share_z{zs}'], sub[f'pl_share_z{zs}'],
                                alternative='greater', zero_method='wilcox').pvalue
            npos2 = int((sub[f'obs_share_z{zs}'] > sub[f'pl_share_z{zs}']).sum())
            rob[name][f'z*={zs}'] = {'obs': round(r1, 4), 'placebo': round(r0, 4),
                                     'p_binom': binom_p(r1, len(o2), r0),
                                     'p_wilcoxon': round(w2, 5), 'n_ev_pos': npos2}

    print(df[['event', 'n_deep_avail', 'n_pix', f'obs_share_z{Z_STAR}',
              f'pl_share_z{Z_STAR}']].to_string(index=False,
        formatters={f'obs_share_z{Z_STAR}': '{:.3f}'.format,
                    f'pl_share_z{Z_STAR}': '{:.3f}'.format}))
    print('-' * 92)
    print(f'T1  pooled KS (n_obs={len(obs):,}, n_plc={len(pl):,}): '
          f'D={ks_D:.4f}, p={ks_p:.3e}')
    print(f'T2  excess share @z*={Z_STAR}: obs={obs_rate*100:.2f}% vs '
          f'placebo={pl_rate*100:.2f}% (nominal 5%)  '
          f'p_binom(emp)={t2_p_emp:.3e}  p_binom(nom)={t2_p_nom:.3e}')
    print(f'T3  event-level paired Wilcoxon (n={len(df)}): {n_pos}/{len(df)} '
          f'events above own placebo  p={w_p:.4f}')
    for k, v in rob.items():
        print(f'  robustness {k:12s}: {v}')
    print('-' * 92)
    print(f'*** G1 VERDICT: {verdict} ***')

    df.to_csv(os.path.join(WS, 'data', 'result', 'g1_gate_summary.csv'), index=False)
    json.dump({'verdict': verdict,
               'T1_KS': {'D': float(ks_D), 'p': float(ks_p)},
               'T2_excess': {'obs_rate': obs_rate, 'placebo_rate': pl_rate,
                             'p_binom_empirical': float(t2_p_emp),
                             'p_binom_nominal': float(t2_p_nom)},
               'T3_wilcoxon': {'p': float(w_p), 'n_events': len(df),
                               'n_above_placebo': n_pos},
               'robustness': rob},
              open(os.path.join(WS, 'data', 'result', 'g1_gate_verdict.json'),
                   'w'), indent=2)
    np.savez_compressed(os.path.join(WS, 'data', 'result', 'g1_pooled_z.npz'),
                        obs_z=obs.astype(np.float32),
                        pl_z=pl.astype(np.float32),
                        events=np.array(evs_ok))
    print('saved -> data/result/g1_gate_summary.csv / g1_gate_verdict.json / '
          'g1_pooled_z.npz')


if __name__ == '__main__':
    main()
