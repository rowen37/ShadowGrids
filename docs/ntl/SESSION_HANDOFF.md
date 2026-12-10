# SESSION HANDOFF — 项目状态快照

> 生成于 2026-09-22。目的:任何新会话/新人凭此文档 + frozen_config.json 即可无损接手。
> 本文档由研究设计会话产出,是会话状态在仓库里的持久化。

## 1 · 项目是什么

**一句话**:停电期间维持城市发光的隐性能源系统是什么——用卫星夜间灯光(VIIRS Black Marble)识别并量化城市电力系统的"中断持续照明层",并以独立发电机许可锚点检验其与 BTM(表后)自供电机制的一致性。

- **投稿目标**:IEEE BigData 2026 Special Session on Neo Urban Metabolism,**截稿 2026-10-12**(硬截止)
- **科学问题(唯一)**:见 README;测量模型三层(观测→潜变量→机制)与五问链(测量→现象→归因→分辨率→复现)是全部结构的骨架
- **仓库纪律**:零第三方代码执行;`practicum_night` 参照仓(现位于 `~/.zcode/workspace/default/practicum_night`,可用环境变量 `PRACTICUM_NIGHT` 覆盖)仅作候选事件池与验证参照,其代码与衍生数据不入管线

## 2 · 冻结决策(不可回改)

全部在 `frozen_config.json`:事件选择规则(峰值≥0.20、深夜≥0.8×峰值且≥3天)、F 定义、
z*=1.645(placebo 校准)、分型三规则、归因模型单调先验、out-of-scope 清单。
**纪律:所有阈值冻结于锚点数据接触之前;E1–E4 完成前不使用锚点。**

关键设计决定(两轮外评审后的收敛):
- 估计量 = revealed floor(显现层),不是安装容量;量化单位 = 相对照度,不做 MW 换算
- 成图无标签;逻辑回归降格为"锚点 vs 匹配对照"的可分性检验统计量(H2)
- H3 是衰减假设(商用>机构>住宅),不是二值的传感器边界证明
- San Juan 复现对 = Fiona 2022 + 2025-04 全岛停电(EAGLE-I 在 2022 前无 PR,Maria/地震2020 出局)

## 3 · 数据状态(截至快照时)

| 数据 | 位置 | 状态 |
|---|---|---|
| 自有 NTL 导出(20 事件 × pre/post 多波段 TIF + 逐夜云量清单) | `~/Downloads/penn_project/BTM-disaster-modeling/floor_study_ntl/` | **20/20 就绪**(2026-09-22):3 个多云事件的 pre90 已从 Drive 落地并校验(波段数=云筛夜数,全过 R3 门:CharlotteHarbor 38 / FortMyers 36 / Fiona_SanJuan 35);错拼 CharletteHarbor 已改名 CharlotteHarbor。Drive 下载通道已自动化:rclone remote `floorstudy`(drive.readonly) |
| EAGLE-I | `data/raw/Outage_Dataset_R1/`(事件级 2014–2023,**2026-09-22 已拷贝为项目自带副本,约 90MB**)+ `data/raw/eaglei_official/`(官方 15 分钟版 2017/2020/2024/2025) | 可用且自包含;代码本地副本优先、参照仓仅作回退。官方原始文件无县级总客户数,分母用 ACS 户数 |
| 县界 TIGER 2020(含 PR) | `data/raw/counties/` | ✅ |
| ACS 2022 县级户数 | `data/raw/acs_county_households_2022.json` | ✅(API key 在会话中,不进 git,用环境变量) |
| Miami-Dade 许可 / OSM 设施 / NLCD / 路网 | 未采集 | E5 前需要;仓内同名数据是他人产物,须自采 |

**验证协议已关闭**:自有导出 vs 参照 TIF,同网格事件(Irma_Miami)逐位一致(corr=1.0, rmse=0);
UTM 事件 ROI 均值差 0.9–2.1% = 网格采样差异非数据差异。自有导出为唯一权威。

## 4 · 代码与环境

- **项目根目录 = 本目录 `/Users/rogerbqw/Downloads/penn_project/BTM-disaster-modeling/`**(git 仓库)。2026-09-22 从 `~/.zcode/workspace/default/BTM-disaster-modeling` 迁移至此,迁移后 E3 重跑结果与迁移前逐字节一致;原位置已清空删除
- `code/g1_gate.py` — **G1 现象门(2026-09-23 已跑,判定 FAIL→按预声明转 null-result 框架)**:主判 z*=1.645 超额份额 obs 5.81% vs 安慰剂 5.57%,像元级 p=0.002 但**事件级配对仅 6/18 超额,Wilcoxon p=0.617 不显著**;KS D=0.32(p≈0)由多数像元变暗主导(停电物理)。**预登记敏感性 z*=2.33:事件级 16/18 超额,Wilcoxon p=1e-4**(尾部稀疏持续照明层存在且近乎普适;Laura 10.9% vs 1.1% 最强)。z*=1.28 方向反向(6/18)。产出:`g1_gate_summary.csv`/`g1_gate_verdict.json`/`g1_pooled_z.npz`(论文图素材)
- `code/e3_measurement.py` — **E3 测量层(2026-09-22 完成)**:18/20 事件测得 F/z_F(→ `data/result/e3/{event}.npz` + `e3_measurement_summary.csv`)。2 事件 FAIL=深期全云(Florence_MyrtleBeach 4 深夜全 >0.6 云量;Helene_Asheville 深夜云 0.93–1.0,首个可用夜 10/2)。R3/R4 全过;安慰剂种子=1000+池序(确定性)
- `code/stage1_screening.py` — 存量 26 事件资格筛选(→ `data/result/stage1_screening.csv`)
- `code/stage1_screening_2425.py` — 新候选筛选(→ `stage1_screening_new.csv`)
- `code/gee_export_ntl.py` — GEE 导出管线(project `btm-modeling`,已授权,凭据在 `~/.config/earthengine/`)
- `code/verify_own_vs_repo.py` — 验证协议(已执行,结论见 §3)
- venv:`/Users/rogerbqw/.zcode/workspace/default/floorstudy_venv`(pandas/rasterio/geopandas/pyarrow/earthengine-api
  **+ scipy 1.18 / scikit-learn 1.9 / statsmodels 0.15,2026-09-22 已补装**)
- 事件池 20 个名单在 frozen_config.json `final_pool_20`

## 5 · 下一步(按序)

1. ~~E3 测量层~~ ✅ → ~~G1 门~~ ✅ 2026-09-23 **FAIL**(主判不显著,详见 §4)→ **已按预声明转入 null-result 框架**。叙事核心:无整体增亮(1.645 门失败本身是结论),但 z*>2.33 的稀疏持续照明尾部在 16/18 事件中显著存在(预登记敏感性)——"稀疏尾部"结构是论文主线。下一步:①null-result 框架下 E5 四件套仍要采(作为尾部像元的解释性素材/机制讨论);②E4 分型在 L≥4 的 9 个事件上做;③开始写作(IEEE 双栏)
2. G1 过 → E5 采集四件套(许可/OSM/NLCD/路网)→ 锚点可分性检验(H2)
3. E6 分辨率梯度 → E7 San Juan 秩稳定 → E8 韧性曲线分解 → 写作(IEEE 双栏,10 页)
4. 小尾巴:EAGLE-I 事件级 vs 官方原始文件的双格式深夜对照(一个重叠事件即可)

## 6 · 已知坑(踩过的)

- 参照仓 Stage3 事件 TIF 是 UTM(EPSG:326xx),直接取 bounds 与 4326 县界求交会静默全空 → 必须 `transform_bounds`
- `Maria` 目录无 `_SanJuan` 后缀;Earthquake_SanJuan 影像根本不在参照仓里
- EAGLE-I 无 PR(2014–2021);PR 分母失真(LUMA 账户 ≫ ACS 户数,峰值占比 2.7–7.5×)→ PR 只用县内相对模式
- GEE 导出:云筛 <30% 下飓风季 FL/PR 的 60 天窗口可能不足 25 夜 → 用 90 天窗口
- Census API 强制 key;OSTI purl 给的是 Globus 落地页,直下用 figshare API(`api.figshare.com/v2/articles/24237376`)
- pre90 重导出的 ROI 与原批不同(Ian 两事件网格更大),但原点差为**精确整数像素**(已验证偏差 0.000000px)→ 取公共窗口无损裁剪,禁重采样;Florence_MyrtleBeach/Helene_Asheville 深期全云属真实数据限制,不是 bug
- venv 不可随项目搬移(内部路径硬编码),故 `floorstudy_venv` 留在 `~/.zcode/workspace/default/`,用绝对路径调用即可;若那个目录将来被清理,用 `python3.14 -m venv` 重建并装齐包(清单见 §4)
