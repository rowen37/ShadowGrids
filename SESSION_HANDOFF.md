# SESSION HANDOFF — 项目状态快照

> 生成于 2026-09-22。目的:任何新会话/新人凭此文档 + frozen_config.json 即可无损接手。
> 本文档由研究设计会话产出,是会话状态在仓库里的持久化。

## 1 · 项目是什么

**一句话**:停电期间维持城市发光的隐性能源系统是什么——用卫星夜间灯光(VIIRS Black Marble)识别并量化城市电力系统的"中断持续照明层",并以独立发电机许可锚点检验其与 BTM(表后)自供电机制的一致性。

- **投稿目标**:IEEE BigData 2026 Special Session on Neo Urban Metabolism,**截稿 2026-10-12**(硬截止)
- **科学问题(唯一)**:见 README;测量模型三层(观测→潜变量→机制)与五问链(测量→现象→归因→分辨率→复现)是全部结构的骨架
- **仓库纪律**:零第三方代码执行;`practicum_night` 仓库(位于 `../practicum_night`,同级目录)仅作候选事件池与验证参照,其代码与衍生数据不入管线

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
| 自有 NTL 导出(20 事件 × pre/post 多波段 TIF + 逐夜云量清单) | `~/Downloads/penn_project/BTM-disaster-modeling/floor_study_ntl/` | 17/20 达标;3 个多云事件(Ian_CharlotteHarbor/Ian_FortMyers/Fiona_SanJuan)的 90 天 pre 重导出任务已提交,等用户从 Drive 拖回 `floor_*_pre90*` 6 个文件 |
| EAGLE-I | `floor_study 旧路径/data/raw/Outage_Dataset_R1/`(事件级 2014–2023)+ `data/raw/eaglei_official/`(官方 15 分钟版 2017/2020/2024/2025) | 可用;注意官方原始文件无县级总客户数,分母用 ACS 户数 |
| 县界 TIGER 2020(含 PR) | `data/raw/counties/` | ✅ |
| ACS 2022 县级户数 | `data/raw/acs_county_households_2022.json` | ✅(API key 在会话中,不进 git,用环境变量) |
| Miami-Dade 许可 / OSM 设施 / NLCD / 路网 | 未采集 | E5 前需要;仓内同名数据是他人产物,须自采 |

**验证协议已关闭**:自有导出 vs 参照 TIF,同网格事件(Irma_Miami)逐位一致(corr=1.0, rmse=0);
UTM 事件 ROI 均值差 0.9–2.1% = 网格采样差异非数据差异。自有导出为唯一权威。

## 4 · 代码与环境

- `code/stage1_screening.py` — 存量 26 事件资格筛选(→ `data/result/stage1_screening.csv`)
- `code/stage1_screening_2425.py` — 新候选筛选(→ `stage1_screening_new.csv`)
- `code/gee_export_ntl.py` — GEE 导出管线(project `btm-modeling`,已授权,凭据在 `~/.config/earthengine/`)
- `code/verify_own_vs_repo.py` — 验证协议(已执行,结论见 §3)
- venv:`/Users/rogerbqw/.zcode/workspace/default/floorstudy_venv`(已有 pandas/rasterio/geopandas/pyarrow/earthengine-api)
  **缺 scipy、scikit-learn、statsmodels**(G1 的 KS 检验、E5 逻辑回归需要)——接手后先 `pip install`
- 事件池 20 个名单在 frozen_config.json `final_pool_20`

## 5 · 下一步(按序)

1. 等 3 个 pre90 文件落地(或先用 17 事件开跑)→ **E3 测量层**:深中断日(EAGLE-I)∩ 可用影像夜 → 基线中位数 + SNR 门 → F + K=20 逐像元安慰剂伪窗口 → z_F
2. **G1 门**:深中断夜 z 分布 vs 安慰剂 z 分布(KS + z>1.645 超额份额 vs 5%)。失败 → 转 null-result 框架(预先声明)
3. G1 过 → E5 采集四件套(许可/OSM/NLCD/路网)→ 锚点可分性检验(H2)
4. E6 分辨率梯度 → E7 San Juan 秩稳定 → E8 韧性曲线分解 → 写作(IEEE 双栏,10 页)
5. 小尾巴:EAGLE-I 事件级 vs 官方原始文件的双格式深夜对照(一个重叠事件即可)

## 6 · 已知坑(踩过的)

- 参照仓 Stage3 事件 TIF 是 UTM(EPSG:326xx),直接取 bounds 与 4326 县界求交会静默全空 → 必须 `transform_bounds`
- `Maria` 目录无 `_SanJuan` 后缀;Earthquake_SanJuan 影像根本不在参照仓里
- EAGLE-I 无 PR(2014–2021);PR 分母失真(LUMA 账户 ≫ ACS 户数,峰值占比 2.7–7.5×)→ PR 只用县内相对模式
- GEE 导出:云筛 <30% 下飓风季 FL/PR 的 60 天窗口可能不足 25 夜 → 用 90 天窗口
- Census API 强制 key;OSTI purl 给的是 Globus 落地页,直下用 figshare API(`api.figshare.com/v2/articles/24237376`)
