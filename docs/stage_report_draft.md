# ShadowGrid 阶段成果（草稿 v0.1）

**项目**：家庭备用发电机许可与停电（EAGLE-I）关系研究
**数据快照**：2026-12-09，commit `98e2f68`；所有数字直接取自 `output/` 下当前产物，可回溯到对应表。
**范围**：本稿为两章草稿——第 1 章结果、第 2 章方法。引言、文献与后续章节暂缺。

---

# 第 1 章 阶段结果（Results）

## 1.1 数据资产与覆盖概况

本阶段建成了跨五州（CA/TX/PA 为主，FL/LA 已建扩展表）的"停电—许可"配对数据资产：

| 数据集 | 行数 | 空间单元 | 时间跨度 | 备注 |
|---|---|---|---|---|
| `permits_unified.csv`（九字段基表） | 48,028 | 51 个来源辖区（region） | 1995–2026（12 行无完整日期） | 州分布：CA 13,554 / TX 15,581 / LA 12,832 / PA 3,762 / FL 2,299 |
| `permits_CA.csv`（34 列扩展表） | 10,601 | 39 个 city/county place | 1995–2026 | 有坐标 10,474/10,601 |
| `permits_TX.csv`（34 列扩展表） | 15,581 | 5 城市 | 1997–2026 | 坐标 0（geocode 队列未消费） |
| `permits_PA.csv`（34 列扩展表） | 3,762 | 3 place（含 1 个 township） | 2007–2026 | native 坐标 3,462 |
| `permits_FL.csv`（34 列扩展表） | 2,299 | 1 place（Miami-Dade） | ~2021–2026 | 坐标 0（geocode 队列待消费） |
| `permits_LA.csv`（34 列扩展表） | 12,832 | 2 place（East Baton Rouge Parish、New Orleans） | ~2012–2026 | 坐标 7,745 |
| `eaglei_county_daily.csv` | 52,024 | 19 个县（CA 11 / PA 3 / TX 5） | 2014-11-01 → 2025-12-31 | 县-日停电比例；另有分州副本 |

**快照口径说明（分析所用的数据版本）**：
1. **CA 分析口径**：`permits_unified.csv` 已含 Nevada County（06057，2,953 行），但该县尚未加入 `build_permits_CA.py` 的 `REGION_INFO`，不在 `permits_CA.csv` 中。**本报告全部 CA 结果（面板、事件研究、敏感性、图件）均基于现行 `permits_CA.csv`（10,601 行、39 place）的原始产物，不随 unified 表的后续新增重算**；Nevada County 纳入属后续工作（见 §1.7）。
2. **测试状态**：`tests/test_structure.py` 的行数 pin（unified 48,028 行 / 51 region / CA 10,601）与当前数据一致，结构测试全部通过。
3. **FL/LA**：两州 34 列扩展表于本快照当日生成（FL 2,299 行 / LA 12,832 行），本报告仅作数据资产登记，两州尚未进入停电配对（EAGLE-I 只覆盖 CA/PA/TX 19 县）与任何统计结果。

**CA 覆盖面**：许可数据覆盖 29 个县的来源，按 2020 Census 住户数折算约占加州住户的 **66.7%**（9,358,072 / 14,022,711）。39 个 place × 32 年（1995–2026）的逐年计数矩阵见 `coverage_matrix.csv` / 热图 `coverage_matrix.png`。

**Tract 分配与坐标质量（CA）**：10,473 条获唯一 2020 tract 匹配（127 无坐标、1 多匹配）；按坐标质量分层后，**exploratory usable 9,823 条、precision verified 6,502 条**（ROOFTOP 6,141 / RANGE_INTERPOLATED 367 / GEOMETRIC_CENTER 432 / APPROXIMATE 213 / 无精度元数据 3,321）。37 条唯一匹配的空间县与来源县不一致（Kern 23、LA County 4、Napa 4 等），全部进入人工复核清单。PA 因坐标为源文件 native（无精度元数据），precision verified 按定义为 0；TX 15,581 行全部为 `missing_or_invalid_coordinate`（地理编码未执行）。

**覆盖审计结论**：`tract2020_source_inventory.csv`（174 个源文件）对每个源标注状态范围（如 Placer `active_only`、Kern `finaled_only`、San Jose `expired_only`）与声明年份；空间范围与时间完整性一律标 `unverified`。项目守则是"**零记录 ≠ 观察到的真零**"：tract×年覆盖网格（CA 292,128 行）中 `zero_permits_confirmed` 恒为 False，覆盖完整性永不由"有无许可"推断。

## 1.2 停电事件—许可 bump：描述性证据（A，三州）

以"县-日停电比例 ≥ 5% 且与上一事件间隔 ≥ 30 天的峰值日"为停电事件（§2.6），共识别 **204 个事件**（CA 138 / PA 37 / TX 29）。对每个事件比较其后 [0, +90d) 与前 [−90d, 0) 的许可签发数（bump = post − pre，无季节调整）。

**事件强度与 bump 的相关**（Pearson r，seeded permutation 检验，10,000 次）：

| 范围 | n | raw r | p | 季节调整后 r_adj | p | 备注 |
|---|---|---|---|---|---|---|
| pooled | 204 | 0.174 | 0.025 | 0.205 | 0.040 | adj 子样本 n=105（gated，§2.6） |
| CA | 138 | 0.215 | 0.023 | **−0.114** | 0.39 | 调整后消失 |
| PA | 37 | 0.161 | 0.33 | 0.261 | 0.18 | PA 单州专项分析 raw r=0.672（p=0.0008）、Spearman 0.432、mean bump +11.3 |
| TX | 29 | 0.463 | 0.009 | **0.461** | 0.019 | 调整后稳健 |

**强度分位桶（pooled，peak_fraction 四分位）**：最强桶 (0.171, 1.0] 的 mean bump 为 **+34.3 张**（正 bump 率 47%），其余三桶为 −0.1 / +5.8 / −1.3（正率 27–37%）——效应集中在强事件，线性形状弱（各桶中位数均为 0，主要由多数县在事件窗口内无任何许可记录所致）。

**幅度最大的单个事件 bump**（raw ±90d）：

| 县（FIPS） | 事件日 | 峰值停电比例 | pre→post | bump |
|---|---|---|---|---|
| Dallas, TX (48113) | 2024-05-28 | 40.8% | 98 → 613 | **+515** |
| Fort Bend, TX (48157) | 2024-07-08 | 34.0% | 132 → 486 | +354 |
| Travis, TX (48453) | 2021-05-29 | 7.0% | 94 → 289 | +195 |
| Montgomery, PA (42091) | 2020-06-03 | 42.5% | 20 → 193 | +173 |
| Fort Bend, TX (48157) | 2024-05-17 | 7.2% | 101 → 251 | +150 |
| Travis, TX (48453) | 2023-02-01 | 28.8% | 204 → 352 | +148 |

（事件日与已知灾害时间吻合——2024-05 Dallas 强对流、2024-07 Beryl 飓风、2021-02 冬季风暴 Uri 等——事件命名仅为标注，不参与识别。LA 县 2025-01-08 停电峰值 45.2%（山火季），raw bump +37。）分州均值 bump：TX +51.7、PA +11.3、CA +0.4；pooled 正 bump 事件占比 35.3%。

## 1.3 强事件的暴露面板：剂量—反应主要来自 ≥20% 事件（B2）

将事件层 bump 回归化为县-月暴露面板（exposure = 当月落在事件后 [0, +90d) 窗口内的天数占比；PPML，县 + 年月 FE，县级聚类）：

| 口径 | β | 效应 | p | n（county-months）/ clusters |
|---|---|---|---|---|
| pooled，任何事件 | −0.111 | −10.5% | 0.179 | 1,590 / 17 |
| pooled，peak ≥ 20% | **0.623** | **+86.5%** | **0.007** | 暴露月 91 个 |
| TX，peak ≥ 20% | 1.024 | +178% | ≈0 | 强事件高度集中 |
| CA，两档 | — | 不显著 | — | — |
| PA | — | 不可估（cluster < 3） | — | — |

结合 1.2 的季节调整结果：**许可对停电的响应集中在高强度事件**（peak ≥ 20%），中等事件淹没在噪声与日历结构中；CA 县层原始相关经季节调整后不再显著，TX 则稳健。

## 1.4 PG&E 2019-10 PSPS 事件研究（A1，CA 16 县月面板）

**设定**：处理组 = PG&E 2019-10-09~12 PSPS phase-1 官方通知名单（29 县）∩ 数据面板 = **5 县**（Calaveras、Mariposa、Marin、Mendocino、Napa）；对照组 = 面板内其余 **11 县**（Alameda、Fresno、LA、Mono、Monterey、Orange、Riverside、Sacramento、San Francisco、San Joaquin、Santa Clara）。PPML 事件研究（县 + 年月 FE，CRV1 县聚类），基线 = k∈[−48,−26]（2015m10–2017m9，即 2017 北湾大火前），n=1,123 county-months。

**窗口平均效应**（pct = (e^β−1)×100）：

| 比较 | 效应 | p (CRV1) | pairs-bootstrap 5–95% CI |
|---|---|---|---|
| pre-fire era 内部漂移（平行趋势检查，[−36,−26] vs [−48,−37]） | +4.6% | 0.84 | — |
| 2017 火灾 era（k∈[−25,−2]）vs pre-fire | +53.3% | 0.27 | [−32%, +212%] |
| **post-PSPS 24 个月（k∈[0,24]）vs pre-fire** | **+109.3%** | **0.26** | [−40%, +636%] |
| post 第 1 年（k∈[0,11]） | +229.1% | 0.061 | [+2%, +916%] |
| post 第 2 年起（k∈[12,24]） | +42.6% | 0.60 | — |
| post-PSPS vs 2017 火灾 era（PSPS 增量） | +33.9% | 0.31 | [−16%, +177%] |

**诚实读法**：方向一致为正、首年最大（+229%），但在 16 个聚类下常规推断与 bootstrap 推断均**不显著**；仅第 1 年效应的 bootstrap 区间下界略大于 0（pct-p = 0.10）。事件研究阶梯图（`a1_event_study.png`）显示 pre-fire 期处理/对照贴零平行，2017 火灾 era 起抬升、2019 PSPS 后进一步上移。

**季节形状检验（A3）**：county-year 内月份份额规格中，post × 月份系数除 4 月（−0.567，p=0.036，方向为负）外均不显著；火季后 11–1 月份额 Welch 检验 p=0.61（pre 0.250 vs post 0.262）→ **PSPS 后签发的季节分布无系统改变**，post 抬升不是季节再分配的机械产物。

**对照污染诊断（B3，diagnostic only）**：对照组中 LA / Orange / Riverside 属 SCE 供电区，post 窗内自身亦发生 PSPS 类停电。剔除三者后：全样本 +104.9%（p=0.16）；**SCE-clean 面板第 1 年 +222.9%（p=0.028）**、第 2 年起 +39.2%（p=0.53）。单剔 LA（最大对照县）时 +285.8%（p=0.024）。说明 headline +109% 存在向下偏（对照被"处理"），但该诊断按纪律仅作参考，不取代主规格。

**描述性对照**（千户月度率，2020 Census 住户分母，12 个月居中均值）：处理组 2015-10 约 0.040/千户 → 2019-09（PSPS 前夕）0.171 → 2020-10 峰值附近 0.247 → 2026-10 回落至 0.087；对照组同期从 0.0015 升至 0.004（2019-09）并稳定在 0.005–0.008。期末组间差距约 **16 倍**（0.087 vs 0.0054）。注意：组内县数随观察窗变化（处理组 5 县后期剩 3–4 个），该序列仅作方向性描述。

## 1.5 坐标/tract 质量敏感性：不改变结论

用同一县队列、同一 FE 与聚类，只收紧许可记录的坐标质量过滤（4 个样本层 × 4 个事件窗，PPML）：

| 样本层 | post24 vs pre-fire | post12 vs pre-fire |
|---|---|---|
| previous_county_panel（复现 A1） | +109.3%（p=0.26） | +229.1%（p=0.061） |
| unique_2020_tract_match | +109.4%（p=0.26） | +229.5%（p=0.063） |
| county-consistent 非粗坐标 | +98.9%（p=0.30） | +214.9%（p=0.071） |
| verified coordinate precision | +115.7%（p=0.35） | +228.3%（p=0.140） |

点估计在四个层上稳定（最严层 SE 变大）：**坐标质量与 tract 过滤不是结论的驱动因素**。

## 1.6 空间产品

- **Tract choropleth**（`tract2020_counts_population_choropleth.png`，另 cap100 版）：Panel A 累计许可记录（exploratory usable 级，9,816 条、1,496 个正 tract）；Panel B 每千居民率（原始最大 466.7/千，cap100 版截断显示）。县界按处理（红）/对照（蓝）标色，明示不编码线路级暴露；极端率 tract（Disneyland、LAWA 停车场、LA-RICS）已人工核记。
- **TX 覆盖图**（`tx_coverage_map.png`）：5 个批量数据城市的住户覆盖率（San Antonio 74%、Austin 79%、Dallas 54%、Fort Worth 43%、Sugar Land 14%，ACS 2022 B11001）+ "仅可检索无批量导出"层 + Harris County 剖面线（批量需 Texas Public Information Act 申请）。
- **Web demo**（`output/map/web/`）：CA 许可时间演化交互地图（`python -m http.server 8899 -d output/map/web`）。

## 1.7 阶段小结、局限与下一步

**小结**（按证据强度排序）：
1. 建成可复现的三州许可-停电配对资产与全套覆盖审计（零≠真零纪律）；
2. **强事件证据稳健**：peak ≥ 20% 事件后 90 天许可 +86.5%（p=0.007）；TX 在原始与季节调整两口径下均显著（r_adj=0.461, p=0.019；暴露面板 +178%）；
3. CA PSPS 事件研究方向为正（post 24 个月 +109%、首年 +229%）、对坐标质量与季节形状稳健，但受 16 聚类功效限制，常规推断不显著；SCE 诊断提示 headline 偏保守；
4. 处理/对照的千户率差距在 PSPS 后维持一个数量级（期末约 16 倍）；
5. 空间产品（choropleth、覆盖图、web demo）齐备。

**主要局限**：
- 处理组仅 5 县、16 聚类 → 功效不足；Sonoma、El Dorado 等 PSPS 重灾县因许可源晚进入（firstym > 2018-06）被面板门槛排除；
- 处理只能取 binary（官方名单）：EAGLE-I 在 2019-10/11 窗口对处理组 5 县中 4 县无任何 `customers_out` 记录，连续 dose 不可用（测量缺口）；
- 许可记录数 ≠ 安装台数（Sugar Land 约 3 张许可/台；LA city 按 APN 一行）；分母口径为 2022 建模客户数，`outage_fraction` 可 >1；
- 覆盖完整性未验证（county 源范围、状态子集），事件层跨县比较受此约束；
- 2017 火灾 era 既是"处理前"基线之后的混杂抬升，也是 PSPS 估计的 pre 期的一部分（增量口径 +33.9% 已单列）。

**下一步**：SCE-clean 面板升格为主规格候选；执行 TX geocode 队列（9,537 条，估 ~$65）解锁 TX tract 层，随后 FL/LA 队列（1,267 / 4,978 条）与 tract 富化；把 Nevada County（06057，unified 中 2,953 行）补入 `build_permits_CA.py` 的 `REGION_INFO` 并重跑 CA 下游；扩大处理组定义（PG&E 后续 phase 名单）与合成控制对照。

---

# 第 2 章 方法（Methods）

## 2.1 停电数据：EAGLE-I

**来源与抓取**（`code/fetch/fetch_eaglei.py`）：ORNL EAGLE-I "Recorded Electricity Outages 2014–2025"（figshare article 24237376.v4）。全国县级 **15 分钟**级 `customers_out` 快照，逐年 0.1–1.4 GB CSV。脚本按 4 MiB chunk 流式下载并以 FIPS 前缀快速过滤，只落盘项目县（原始行存 `data/raw/eaglei/<ST>/`）；下载幂等、3 次退避重试，并对 figshare 偶发的 HTML 节流页做首行校验。

**县-日汇总**（`--build`）：按 (fips, day) 取 `customers_out` 的**当日最大值**；分母 `total_customers` = EAGLE-I 自带 DQI 补充文件的 **2022 建模县客户数**；`outage_fraction = customers_out / total_customers`。已知 caveat：分子分母口径错配使比例可 >1。合并时仅保留有许可行的县（Potter/TX 停电数据照抓但不并表，避免"零许可噪声事件"），按州幂等替换。输出 `data/processed/eaglei_county_daily.csv`（52,024 行，19 县，2014-11-01 → 2025-12-31）。

## 2.2 许可数据来源

投放夹 `data/raw/permits/{CA,PA,TX,FL,LA}/`，parser manifest 登记共 **174 个源文件**（CA 163 / TX 5 / PA 3 / LA 2 / FL 1）。

| 州 | 来源（保留行数 / 首末观测日期） |
|---|---|
| TX | Austin（5,609 / 1997-05→2026-11，手动投放 JSON）；Dallas（4,739 / 2018-01→2026-12，Socrata 服务端 `like '%generator%'`）；San Antonio（1,166 / 2020-12→2026-12，CKAN 两文件）；Sugar Land（3,831 / 2022-06→2026-11，CKAN，显式 GENERATOR 工类）；Fort Worth（236 / 2001-11→2026-11，ArcGIS FeatureServer） |
| PA | Lower Merion Township（2,662 / 2016→2026-09，源文件自带坐标）；Philadelphia（803 / 2007→2026-11）；Washington County（297 / 2014→2026-10，文件名声明 2000–2026） |
| CA | 39 个 place 混合渠道：县建设局/Assessor 导出（≈全县）与城市 portal；代表格式含 Alameda 月度 Assessor's Report（115 个 .xls）、Kern FINALED PDF、LA 市 4 个 portal CSV、Napa xlsx（声明 2000–2026）、Mendocino 标签块 .xls、SLO 分带 PDF 等 |
| FL/LA | Miami-Dade（FL 表 2,299 行，~2021–2026，无坐标）；East Baton Rouge Parish 与 New Orleans（LA 表 12,832 行，~2012–2026，坐标 7,745）。34 列扩展表已生成，未进入任何分析 |

**已知口径**：TX 未设市建制地区法律上不要求住宅电气许可（县一级"无数据"是法律空缺）；Sugar Land 一台安装 ≈ 3 张许可（ELECTRICAL/PLUMBING/GENERATOR 工类，仅记录不修正）；Amarillo 缓办（老版式无电气许可、新版式月均 ~1 条）；placer/kern/sanjose 为状态子集源（active/finaled/expired only）。

## 2.3 解析、标准化与家用筛选

**解析器**（`code/permits/parse_original_files.py`，1,333 行，PARSER_VERSION=6）：
- 辖区识别：约 60 条路径模式（更具体者优先）+ 三本字典 fallback（CA 58 县全表、CA 城市表、非 CA 县表），推不出 region 的文件进 `permits_unmapped.csv`（当前不存在）；
- 增量缓存：manifest 按 (size, mtime, version) 判断重解析；行缓存以 relpath sha1 存 JSON；移动文件触发重解析（结果应一致）；逻辑变更须 bump version 强制全量；
- 格式适配：csv/xlsx/xls/json/pdf + 专用适配器（Kern PDF 损坏字节修复、Moreno Valley 行正则、SLO 与 Alameda 月报的词坐标分带、Mendocino 标签块表、Mono HTML 表）；表头模糊匹配族（类型/描述/编号/日期/城市/地址/坐标/`POINT()`/WKB/APN），带 contractor/owner/mailing 排除守卫；逐源 override（如 Washington County `issued=permdt`、Placer 破碎 ArcGIS 表头）；
- 日期回退链：issued → filed/opened/submitted/applied → 许可号内嵌年份（含两位年份映射），规范化窗口 1995–2027，支持 Excel serial 与 epoch；仅年份记 `"YYYY"`。

**九字段基表**：`region, county_fips, permit_id, issued_date, address, city, longitude, latitude, description`。装配期去重：region 内按 (region, permit_id)（许可号形似街道地址或无号时改用地址）；LA 市特例按 APN 每 parcel 保最新一行。

**家用筛选**（`code/permits/screening.py`，装配时、去重前执行）：① 商业关键词黑名单（约 40 词：commercial/retail/school/cell tower/data center/temporary…）剔除；② 功率 >50 kW 剔除（家庭备用机界线）；③ 两个地区特例（Salinas 商业 subtype 标签、Mendocino use-type 白名单）。`tests/validate_permits_unified.py` 对基表做结构体检（schema、region→FIPS 一致性、日期与坐标范围）。

**特征提取**（`code/permits/extract_features.py`，追加 4 列）：`kw_size`（首个 kW 值；先抹 kWh；**跳过 solar/PV 语境窗**内匹配点；0<v<500）、`brand`（Generac/Kohler/Briggs/…）、`fuel`（natural_gas/propane/diesel/solar_hybrid）、`install_type`（portable_interlock vs standby，冲突时 standby 优先）。

**地理编码**（`code/permits/geocode_google.py` + `permit_common.py`）：优先级 = 源文件 native 坐标 → `coord_reuse.csv` 复用缓存（键空间含 region 前缀，州后缀防跨州冲突）→ Google API 缓存（约 10 req/s，每 50 条落盘，断点续跑，$5/1k 估费）→ 队列。垃圾地址（`0 NO ADDRESS`、`VAC`、`N/A` 等）不进队列，防止县中心假点。**当前 TX 0 坐标的直接原因**：脚本 `components` 暂硬编码 `administrative_area:CA`，跑 TX/PA 队列前须加州参数。

## 2.4 地理富化与覆盖审计（`code/analysis/tract2020_analysis.py --state 06|42|48`）

- **TIGER 2020** tract/place（PA 加载 COUSUB 层）：下载缓存 + sha256 入 metadata；tract 数量校验（CA 9,129 / TX 6,896 / PA 3,446），不符即报错；
- **分配**：坐标 WGS84→NAD83 后 `sjoin intersects`；仅唯一命中赋 `tract_geoid_2020`，多命中记候选列表；状态四态（unique / missing_or_invalid / outside / multiple）；
- **审计字段**：`coordinate_source`（native/reused/google/missing）、`coordinate_precision`（Google location_type；native/reused → `precision_unverified`）、`county_agrees_with_source`、`source_file`（五元组回溯 parser 行缓存，回溯失败即报错）；
- **两层可用性**：`tract_usable_exploratory` = 唯一匹配 ∧ 县一致 ∧ 非粗定位；`tract_precision_verified` = 上者 ∧ ROOFTOP/RANGE_INTERPOLATED；
- **辖区候选**：county 源 → 全县 tract（`county_source_extent_unverified`）；city 源 → 2020 place footprint 与 tract 求交（等积投影，`city_2020_full_tract` 面积占比 ≥ 0.999999 / partial + 面积分数）；township 源走 COUSUB；
- **覆盖表**：tract×年全网格 + 四级 `coverage_status`；`full_tract_year_coverage_confirmed` / `zero_permits_confirmed` 恒 False——**零是"已收集记录数"，不是真零**；不完整/待核行进 `records_for_review`。

## 2.5 州级扩展表

12 列基础（region/place/坐标/描述）→ +4 列特征 → +18 列 tract 富化 = **34 列**（列清单钉在 `tests/test_structure.py`）。CA 在 `build_permits_CA.py` 内一次完成并原子发布；TX/PA 先 build 12 列再原地富化。

## 2.6 统计分析设计

**A. 事件-bump（`code/analysis/analysis.py`）**：事件 = `outage_fraction ≥ 0.05` 的县-日中按比例降序贪心选取的峰值日（间隔 ≥ 30 天）；bump = [0, +90d) 许可数 − [−90d, 0) 许可数；检验 = peak_fraction 与 bump 的 Pearson/Spearman，seeded permutation（10,000 次，seed 20261117）双侧 p；非线性检查按 peak 四分位分桶。

**B1. 同日历窗季节基线（`analysis_seasonal.py`）**：对每个事件，参照 = 前/后各 1–4 年的同日历 [d+Δy, +90d) 窗计数均值；参照窗须完整落在该县观察期内且不与任何事件的 post 窗重叠；`adj_bump = post − expected`。设 gate：事件自身 pre/post 窗完整者才进入 adj 样本（105/204）。报告 5 个 scope × 3 个相关（raw-ungated / raw-on-adj-subsample / adj）。

**B2. 暴露面板（同脚本）**：`exposure_{c,t}` = 当月天数中落在任一事件 post 窗的比例；`strong` 档仅计 peak ≥ 20% 事件。PPML：`E[permits_ct] = exp(α_c + γ_t + β·exposure_ct)`，县 FE + 年月 FE，CRV1 县聚类；效应 = (e^β−1)×100；县数 <3 或无变异时守门退出。

**A1. PSPS 事件研究（`code/analysis/psps_analysis.py`）**：
- 面板：CA 39 个 place 上卷到县，准入 gate = firstym ≤ 2018-06 ∧ lastym ≥ 2019-12（12 个晚进入 place 剔除，防止假零）；县-月网格按县观察窗截断，3,800 行；
- 处理：`PGE_PSPS_OCT2019` = PG&E 2019-10-09~12 phase-1 官方通知名单（29 县）∩ 面板 = 5 县；binary 为主规格——EAGLE-I 在事件窗对处理 5 县中 4 县零记录，连续 dose 不可用（写入 log 的识别约束）；
- 事件时间 `event_k` = 距 2019m10 的月数；PPML `E[permits_cm] = exp(α_c + δ_ym + Σ_k β_k·1[event_k=k]·treated_c)`，CRV1 县聚类（16 clusters）；
- 基线选择：staircase 以 k∈[−48,−26] 整段为 omitted baseline（单月 k=−1 在 2019m9 处理组已偏高，会把 pre 系数整体拖负）；另出 k=−1 基线长窗版本仅用于可视化；
- 推断：47 项联合 Wald 在 16 聚类下数值不稳 → 改用**受限样本单系数窗口检验**（样本 = [−48,−26]∪窗口段，`inwin×treated` 单系数）；辅以 **pairs cluster bootstrap**（300 次县组重抽样，seed 42）报 percentile p 与 5–95% CI。六个窗口（pre 内部漂移 / fire era / post24 / post12 / yr2+ / 增量）为事前声明的比较结构，无正式多重校正。

**A3. 季节形状**：county-year 内月份份额 `share_iym = permits_iym / permits_iy`（丢弃观察月 <12 的 partial county-year，224 行）→ PPML `share ~ C(month)×post | county + year`，CRV1；附 11–1 月份额 Welch t 检验。

**B3. SCE 对照污染诊断（diagnostic only）**：从 A1 对照池剔除 SCE 三县（06037/06059/06065）后按同规格重估（全样本/单剔/全剔/SCE-clean yr1/yr2+）。

**tract 质量敏感性（`tract2020_analysis.py compare_statistics`）**：先以相同 gate 重建计数并与 `panel.csv` 逐月逐元素对账（assert 相等），再在 4 个坐标质量样本层 × 4 个窗口上重估同规格 PPML——**刻意保持县队列、FE、聚类不变**，这是 same-county-model 的坐标过滤敏感性，不是 tract 级处理模型。

## 2.7 质量保障与可复现性

- 仓库结构：`code/{fetch,permits,analysis,map}`、`tests/`、`data/{raw,processed,legacy}`、`output/{unified,analysis,map,cache}`；全命令从根目录执行；
- 增量缓存三套（parser manifest / geocode 双缓存 / TIGER geography + sha256）；州表与 geocode 均原子写；
- 测试：结构冒烟（`test_structure.py`，钉关键行数/列数）、基表体检（`validate_permits_unified.py`）、DID 基准对账（`compare_statistics` 内 assert）；
- 随机性全部显式 seed（permutation 20261117、bootstrap 42）；分析产物均配 metadata JSON（输入 sha256、字段口径、limitations）；
- 设计纪律：**异常显式化**——覆盖状态/状态子集/不支持格式/县不一致一律标注而非静默修正；"零 ≠ 真零"贯穿所有覆盖表。

## 2.8 方法演进注记（前阶段遗产）

本项目前一阶段（2026-09，已归档于 git 历史与 `data/legacy/`）为 NTL"floor study"：以 EAGLE-I 深中断事件（县-日比例 ≥0.80×峰值）定义深夜窗口，用夜间灯光卫星数据检验停电期"持续发光层"，经预注册的 E3 测量层与 G1 现象门（T2 池化超额 p=0.0022 过、T3 事件级 Wilcoxon p=0.617 **FAIL**）后转入 INLA 隐状态模型（model spec v1.2；勘误：符号约束仅施加于假设参数 β_e>0、β_X≥0，θ 不作逐点非负约束，负 θ=过度变暗，以 P(θ<0) 份额报告）。该阶段的方法论遗产直接进入本阶段：EAGLE-I 停电数据沿用（分母从 ACS 户数改为 DQI 建模客户数）、事件阈值与推断策略事前声明、以"门 + 登记 + 勘误"约束研究自由度。完整文档可经 `git show 738f3dd:docs/...` 取回。

---

## 附：关键产物索引

| 产物 | 内容 |
|---|---|
| `output/analysis/all/tables/event_bumps.csv` | 204 事件的 bump 明细（A） |
| `output/analysis/all/tables/seasonal_{bump,bump_summary,panel,did}.csv` | B1/B2/B3 全部结果表 |
| `output/analysis/CA/tables/a1_results.csv` + `a1_log.txt` | A1/A3 全部系数与运行记录（含处理/对照名单、测量缺口记录） |
| `output/analysis/CA/tables/tract2020_did_sensitivity.csv` | 4×4 坐标敏感性 |
| `output/analysis/CA/tables/coverage_matrix.csv`、`a1_monthly_households.csv` | 覆盖矩阵、千户月度率 |
| `output/analysis/{CA,TX,PA}/tables/tract2020_*.csv`、`tract_year_coverage_2020.csv` | tract 分配/来源清单/辖区候选/覆盖网格/复核清单 |
| `output/analysis/CA/figures/*.png`、`output/analysis/TX/figures/tx_coverage_map.png` | 事件研究、月度序列、覆盖热图、choropleth、TX 覆盖图 |
| `output/map/web/` | 许可时间演化 web demo |
