"""
make_report_figures.py — 汇报用流程图 + 阶段成果可视化(全部由数据文件驱动)
输出 docs/notes/figures/fig1..fig4 (300 dpi PNG)
"""
import os, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib import font_manager

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(WS, "docs", "notes", "figures")
os.makedirs(FIG, exist_ok=True)

cjk = None
for f in font_manager.fontManager.ttflist:
    if any(k in f.name for k in ("PingFang SC", "Hiragino Sans GB", "Arial Unicode MS", "Songti SC")):
        cjk = f.name; break
plt.rcParams["font.sans-serif"] = [cjk or "DejaVu Sans", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
print("CJK font:", cjk)

# ════════════════════════════════════════════════════════════════════
# fig1 科研流程图(现状准确版;经视觉审查修正布局)
# ════════════════════════════════════════════════════════════════════
fig, ax = plt.subplots(figsize=(12.5, 12.5))
ax.set_xlim(0, 12.6); ax.set_ylim(0, 13); ax.axis("off")

def box(x, y, w, h, text, fc="#dbe9f6", ec="#2e5e8c", fs=10.5, lw=1.4):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.12",
                 fc=fc, ec=ec, lw=lw))
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=fs)

def arrow(x1, y1, x2, y2, color="#444444"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2),
                 arrowstyle="-|>", mutation_scale=16, lw=1.4, color=color))

def line(x1, y1, x2, y2, color="#444444"):
    ax.plot([x1, x2], [y1, y2], color=color, lw=1.4, solid_capstyle="round")

CX, W = 4.3, 4.0            # 主纵列(中心 x=6.3)
box(CX, 11.9, W, 0.85, "冻结纪律:全部阈值/规则先于锚点数据\n(frozen_config, 2026-09)", fc="#fff3cd", ec="#b8860b", fs=10)
box(CX, 10.6, W, 0.85, "① 事件筛选:26 候选 → 20 场深停电\n(峰值≥0.20,深夜≥0.8×峰值且≥3天)")
box(CX, 9.3, W, 0.85, "② 卫星夜光导出:VIIRS Black Marble\n80 个 GEE 任务 + 逐位验证(自有导出=权威)")
box(CX, 8.0, W, 0.85, "③ E3 测量层:基线中位数 / F 比值 / 安慰剂\n18/20 完成(2 场深夜无影像出局)")
box(CX, 6.5, W, 1.1, "④ G1 现象门(预注册规则)", fc="#e8e8e8", ec="#555555", fs=11.5)
box(0.3, 6.6, 3.2, 0.9, "主检验 z>1.645\nFAIL(6/18 事件为正)", fc="#f8d7da", ec="#a71d2a", fs=10)
box(9.1, 6.6, 3.4, 0.9, "敏感性 z>2.33(预注册)\n稀疏尾部 16/18\nL>2 子集 10/10, p=0.001", fc="#d4edda", ec="#1b5e20", fs=9)
box(CX, 5.2, W, 0.85, "⑤ 锁定极端持续像元:2,229 个\n(18 事件,含坐标/F/z,已冻结)", fc="#d4edda", ec="#1b5e20")
ax.add_patch(FancyBboxPatch((9.4, 5.3), 1.9, 0.62, boxstyle="round,pad=0.1",
             fc="#ffd966", ec="#bf9000", lw=1.6))
ax.text(10.35, 5.61, "★ 现在在这里", ha="center", va="center", fontsize=10.5, weight="bold")
box(1.4, 3.4, 3.6, 1.05, "⑥A 归因分析 E5\n极端像元 vs 匹配对照\n(设施/路网/土地覆盖锚点)", fc="#dbe9f6")
box(7.6, 3.4, 3.6, 1.05, "⑥B 隐状态模型 M1(INLA)\n逐像元估计持续照明底座 θ\n(自带不确定度+前窗零点检验)", fc="#dbe9f6")
box(CX, 1.9, W, 0.85, "⑦ 产出:G1 双结论 + 归因 + θ 地图\nSan Juan 双事件复现(2022/2025)")
box(0.3, 0.4, 4.8, 1.0, "E5 数据采集状态\nOSM 设施+路网 18/18 已完成 · NLCD 16 任务已提交\n发电机许可不可用(公开库仅存两年,已记录)", fc="#fff3cd", ec="#b8860b", fs=9.5)
ax.text(1.9, 5.9, "失败即转 null-result 框架\n(预声明,已触发于主检验)", fontsize=8.8, color="#a71d2a", ha="center")

arrow(6.3, 11.9, 6.3, 11.45); arrow(6.3, 10.6, 6.3, 10.15)
arrow(6.3, 9.3, 6.3, 8.85);   arrow(6.3, 8.0, 6.3, 7.6)
arrow(4.3, 7.05, 3.5, 7.05);  arrow(8.3, 7.05, 9.1, 7.05)
arrow(6.3, 6.5, 6.3, 6.05)
arrow(6.3, 5.2, 6.3, 4.85); line(3.2, 4.85, 9.4, 4.85)
arrow(3.2, 4.85, 3.2, 4.45); arrow(9.4, 4.85, 9.4, 4.45)
line(3.2, 3.4, 3.2, 3.05); line(9.4, 3.4, 9.4, 3.05); line(3.2, 3.05, 9.4, 3.05)
arrow(6.3, 3.05, 6.3, 2.75)
arrow(2.7, 1.4, 2.7, 3.4, "#b8860b")
ax.set_title("停电期持续照明研究:管线现状图(2026-09)", fontsize=14, pad=14)
fig.savefig(os.path.join(FIG, "fig1_pipeline_v2.png"), dpi=300, bbox_inches="tight")
plt.close(fig)

# ════════════════════════════════════════════════════════════════════
# fig2 G1:三阈值逐事件超额(数据:g1_gate_summary.csv)
# ════════════════════════════════════════════════════════════════════
df = pd.read_csv(os.path.join(WS, "data/result/g1_gate_summary.csv"))
df["d233"] = (df["obs_share_z2.33"] - df["pl_share_z2.33"]) * 100
df = df.sort_values("d233")
labels = [e.replace("_", "\n") for e in df.event]
fig, axes = plt.subplots(1, 3, figsize=(12.5, 8.5), sharey=True)
meta = [("z*>1.28", "obs_share_z1.28", "pl_share_z1.28", "6/18 为正 · Wilcoxon p=0.976"),
        ("z*>1.645(主检验)", "obs_share_z1.645", "pl_share_z1.645", "6/18 为正 · p=0.617 → FAIL"),
        ("z*>2.33(敏感性)", "obs_share_z2.33", "pl_share_z2.33", "16/18 为正 · p=0.0001")]
for ax, (t, oc, pc, note) in zip(axes, meta):
    d = (df[oc] - df[pc]) * 100
    deep = df.n_deep_avail > 2
    ax.hlines(np.arange(len(df)), 0, d, color="#bbb", lw=0.8)
    ax.scatter(d[~deep], np.arange(len(df))[~deep], marker="o", s=42,
               fc="#ffffff", ec="#a71d2a", lw=1.6, label="深夜≤2 的事件")
    ax.scatter(d[deep], np.arange(len(df))[deep], marker="o", s=46,
               fc="#1b5e20", ec="none", label="深夜>2 的事件")
    ax.axvline(0, color="k", lw=1)
    ax.set_title(f"{t}\n{note}", fontsize=10.5)
    ax.set_xlabel("真实−安慰剂 超额份额(百分点)", fontsize=9.5)
axes[0].set_yticks(np.arange(len(df))); axes[0].set_yticklabels(labels, fontsize=8)
axes[0].legend(loc="lower right", fontsize=8.5, framealpha=0.9)
fig.suptitle("G1 门逐事件结果:中低阈值无一致信号,极端阈值(2.33)方向高度一致", fontsize=13, y=0.995)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig2_g1_thresholds.png"), dpi=300, bbox_inches="tight")
plt.close(fig)

# ════════════════════════════════════════════════════════════════════
# fig3 Laura 调试件:前窗 y 分布 vs 深夜像元中位分布(数据:inla_input)
# ════════════════════════════════════════════════════════════════════
obs = pd.read_csv(os.path.join(WS, "data/result/inla_input/Laura_LakeCharles/obs.csv.gz"))
pre = obs[obs.side == "pre"].y.values
deep_med = obs[obs.D == 1].groupby("pixel_id").y.median().values
fig, ax = plt.subplots(figsize=(10, 5.6))
bins = np.linspace(-3, 2, 90)
ax.hist(pre, bins=bins, density=True, alpha=0.55, color="#8c8c8c", label="灾前窗口 y(应围绕 0,即零假设锚)")
ax.hist(deep_med, bins=bins, density=True, alpha=0.65, color="#e07b39", label="深停电夜·逐像元中位 y")
ax.axvline(0, color="k", lw=1.2)
ax.axvline(np.log(2), color="#a71d2a", lw=1.4, ls="--")
ax.text(np.log(2)+0.05, ax.get_ylim()[1]*0.9, "保留≥2×基线\n(像元的 0.49%)", fontsize=9.5, color="#a71d2a")
ax.set_xlabel("y = log(亮度+0.1) − log(基线+0.1)", fontsize=10.5)
ax.set_ylabel("密度", fontsize=10.5)
p10, p50, p90 = np.percentile(deep_med, [10, 50, 90])
ax.set_title(f"Laura(2020,飓风):深停电夜像元分布左移为主(中位 {p50:+.2f}),\n"
             f"但存在右尾(p90={p90:+.2f})——与 G1 的“稀疏极端尾部”互洽\n"
             f"前窗 mean={pre.mean():+.3f}, sd={pre.std():.2f}(噪声标定输入)",
             fontsize=11.5)
ax.legend(fontsize=10, loc="upper left")
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig3_laura_dist.png"), dpi=300, bbox_inches="tight")
plt.close(fig)

# ════════════════════════════════════════════════════════════════════
# fig4 Laura 极端像元空间分布(数据:extreme_pixels_z233 + OSM 路网 + obs 像元)
# ════════════════════════════════════════════════════════════════════
roads = json.load(open(os.path.join(WS, "data/raw/e5/osm/Laura_LakeCharles_roads.json")))
ext = pd.read_csv(os.path.join(WS, "data/result/e3/extreme_pixels_z233.csv"))
ext_l = ext[ext.event == "Laura_LakeCharles"]
pix = obs.drop_duplicates("pixel_id")
fig, ax = plt.subplots(figsize=(9.5, 7))
for el in roads["elements"]:
    g = el.get("geometry")
    if g:
        xs = [p["lon"] for p in g]; ys = [p["lat"] for p in g]
        ax.plot(xs, ys, color="#d9d9d9", lw=0.35, zorder=1)
ax.scatter(pix.lon, pix.lat, s=2.5, c="#999999", zorder=2, label=f"全部有效像元({len(pix)})")
ax.scatter(ext_l.lon, ext_l.lat, s=14, c="#c1272d", zorder=3,
           label=f"极端持续像元 z>2.33({len(ext_l)})")
ax.set_xlabel("经度", fontsize=10.5); ax.set_ylabel("纬度", fontsize=10.5)
ax.set_title(f"Laura 湖区城(Charlotte/Calcasieu):极端持续像元的空间分布\n"
             f"{len(ext_l)}/{len(pix)} = {len(ext_l)/len(pix)*100:.1f}% 的像元,灰线为主要道路", fontsize=11.5)
ax.legend(fontsize=10, loc="upper right")
ax.tick_params(labelsize=9)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig4_laura_extreme_map.png"), dpi=300, bbox_inches="tight")
plt.close(fig)

print("saved:", sorted(os.listdir(FIG)))
