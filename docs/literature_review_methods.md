# 方法学文献综述·检索稿(按项目方法链组织)

> 生成日期:2026-09-22。
> 组织原则:方法分类严格对应 `BTM-disaster-modeling-repo/README.md` 的研究设计与 `frozen_config.json` 的方法学决定;
> 每篇文献附**诚实摘要**(基于实际抓取到的摘要/官方元数据撰写,不向本项目方向加工改写)与**应用领域标注**。
>
> **核验方式**:所有条目均经网络实际抓取核验(出版社官网、Crossref/OpenAlex/Semantic Scholar 官方记录、PubMed、arXiv)。
> Elsevier/IEEE/T&F/PNAS/Science 官网对自动抓取返回 403,这些论文改经 Crossref/OpenAlex/Semantic Scholar 的记录页核验,摘要文字以抓取到的记录为限。
> 未能核验的文献一律列入文末"排除清单",不作引用。两篇预印本(Rice 2026、Kahl 2024)已明确标注未经同行评审。

---

## M1 · VIIRS / Black Marble 夜光数据产品(项目基础数据源)

| # | 文献 | 出处 |
|---|---|---|
| 1.1 | Román, M.O., Wang, Z., Sun, Q., et al. (2018). **NASA's Black Marble nighttime lights product suite** | Remote Sensing of Environment, 210: 113–143. DOI: 10.1016/j.rse.2018.03.017 |
| 1.2 | Lee, T.E., Miller, S.D., Turk, F.J., et al. (2006). **The NPOESS VIIRS Day/Night Visible Sensor** | Bull. Amer. Meteor. Soc., 87(2): 191–200. DOI: 10.1175/BAMS-87-2-191 |
| 1.3 | Elvidge, C.D., Baugh, K., Zhizhin, M., Hsu, F.C., Ghosh, T. (2017). **VIIRS night-time lights** | Int. J. Remote Sens., 38(21): 5860–5879. DOI: 10.1080/01431161.2017.1342050 |
| 1.4 | Elvidge, C.D., Zhizhin, M., Ghosh, T., Hsu, F.-C., Taneja, J. (2021). **Annual time series of global VIIRS nighttime lights derived from monthly averages: 2012 to 2019** | Remote Sensing, 13(5): 922. DOI: 10.3390/rs13050922 |
| 1.5 | Shi, K., Yu, B., Huang, Y., et al. (2014). **Evaluating the ability of NPP-VIIRS nighttime light data to estimate GDP and electric power consumption of China at multiple scales: a comparison with DMSP-OLS** | Remote Sensing, 6(2): 1705–1724. DOI: 10.3390/rs6021705 |
| 1.6 | Levin, N., Kyba, C., Zhang, Q., et al. (2020). **Remote sensing of night lights: a review and an outlook for the future** | Remote Sensing of Environment, 237: 111443. DOI: 10.1016/j.rse.2019.111443 |
| 1.7 | Zheng, Q., Seto, K.C., Zhou, Y., You, S., Weng, Q. (2023). **Nighttime light remote sensing for urban applications: progress, challenges, and prospects** | ISPRS J. Photogramm. Remote Sens., 202: 125–141. DOI: 10.1016/j.isprsjprs.2023.05.028 |

**诚实摘要**

- **Román et al. 2018** — NASA Black Marble VNP46 产品套件(本项目所用 VNP46A2 的出处)的官方算法论文:基于 Suomi-NPP VIIRS DNB,自 2012 年 1 月起提供 500 m 逐日夜光,业务化全球处理。算法要点:非线性月光辐照度建模(相位与天平动)、矢量辐射传输与 BRDF 校正、冠层辐射传输、时间缺口填补(gap-filling);含不确定性的基准测试与初步验证,案例涉及城市化与社会经济动态。**定位:数据产品论文,不是停电应用论文。**
- **Lee et al. 2006** — VIIRS DNB 传感器奠基论文:DNB 通过像元聚合与延时积分,在从白昼强反射到夜间微光的全动态范围内近似恒定对比度成像;预期应用含夜间云检测、城市灯光、火点、雪面。(注:核验页正文摘要未完整渲染,以上基于页面元数据与站点索引摘要,无添加。)
- **Elvidge et al. 2017** — **注意:这是 NOAA/科罗拉多矿业学院 EOG 的 VNL 产品线,与 NASA Black Marble 是不同机构的平行产品**。描述 VIIRS DNB 相对 DMSP-OLS 的改进与"科学级"全球夜光合成所需的处理链(剔除背景噪声、太阳/月光污染、云污染、火点/火炬/火山等非电光源)。
- **Elvidge et al. 2021** — EOG VNL 年度产品(V.2)方法论文:月度无云均值→12 个月中值滤波剔离群→纹理度量置零背景→清零低置信格网,生成 2012–2019 年度时序。**月/年尺度产品,不含逐日动力学**(与本项目的逐日用法不同)。
- **Shi et al. 2014** — DMSP-OLS 与 VIIRS 直接对比:中国省级与地级尺度上总夜光(TNL)对 GDP/电力消费的回归,VIIRS 的 R² 在各尺度均高于 DMSP-OLS。方法为简单回归,不含停电或灾害内容。
- **Levin et al. 2020** — 夜光遥感领域综述:传感器历史、应用(城市制图、人口/GDP、灾害与冲突)、挑战(特别指出 LED 照明普及带来的难题),呼吁新一代星载夜光传感器。综述,无新方法结果。
- **Zheng et al. 2023** — 系统综述 1992–2022 年 688 篇 NTL 城市应用论文,梳理数据产品与主题趋势,提出四个未来方向(尺度效应理解、多源融合、全球南方、新产品新应用)。综述性论文。

**相关性**:1.1 为项目数据源的正典出处;1.5 属于"夜光—社会经济感知"应用;其余为产品/综述支撑文献。

---

## M2 · 夜光遥感监测停电与灾后恢复(核心应用先例)

| # | 文献 | 出处 |
|---|---|---|
| 2.1 | Román, M.O., Stokes, E.C., Shrestha, R., et al. (2019). **Satellite-based assessment of electricity restoration efforts in Puerto Rico after Hurricane Maria** | PLOS ONE, 14(6): e0218883. DOI: 10.1371/journal.pone.0218883 |
| 2.2 | Cole, T., Wanik, D.W., Molthan, A., Román, M.O., Griffin, R. (2017). **Synergistic use of nighttime satellite data, electric utility infrastructure, and ambient population to improve power outage detections in urban areas** | Remote Sensing, 9(3): 286. DOI: 10.3390/rs9030286 |
| 2.3 | Miller, S.D., Straka, W.C., et al. (2018). **The dark side of Hurricane Matthew: unique perspectives from the VIIRS Day/Night Band** | Bull. Amer. Meteor. Soc., 99(12): 2561–2574 |
| 2.4 | Wang, Z., Román, M.O., Sun, Q., Molthan, A.L., Schultz, L.A., Kalb, V.L. (2018). **Monitoring disaster-related power outages using NASA Black Marble nighttime light product** | ISPRS Int. Arch. (会议论文), XLII-3: 1853–1856 |
| 2.5 | Xu, J., Qiang, Y. (2021). **Spatial assessment of community resilience from 2012 Hurricane Sandy using nighttime light** | Remote Sensing, 13(20): 4128. DOI: 10.3390/rs13204128 |
| 2.6 | Azad, S.M., Ghandehari, M. (2021). **A study on the association of socioeconomic and physical cofactors contributing to power restoration after Hurricane Maria** | IEEE Access, 9. DOI: 10.1109/ACCESS.2021.3093547 |
| 2.7 | Lin, W.-Y., Deng, C. (2024). **Analysing hurricane-induced power outage using VIIRS/DNB time series: comparisons of three automated detection approaches** | Int. J. Remote Sens., DOI: 10.1080/01431161.2024.2433764 |
| 2.8 | Zheng, Y., Zeng, Y., Zhou, Y., Wang, Z., Mu, T., Weng, Q. (2025). **Nighttime lights reveal substantial spatial heterogeneity and inequality in post-hurricane recovery** | Remote Sensing of Environment, 319: 114645. DOI: 10.1016/j.rse.2025.114645 |
| 2.9 | Arora, P., Ceferino, L., Dobler, G. (2026). **Satellite based inference for disaster induced power outages using daily nighttime light observations** | npj Natural Hazards(2026-09-17 在线). DOI: 10.1038/s44304-026-00270-z |
| 2.10 | Chakraborty, S., Alexander, O., Kittner, N., Wang, Z. (2025). **A global stocktake on electricity access and gaps from NASA Black Marble nighttime lights** | Earth's Future. DOI: 10.1029/2024EF005916 |
| 2.11 | Rice, J., Sun, N., Balaguru, K., et al. (2026). **Global power outage detection at the kilometer scale from satellite nighttime lights** | EarthArXiv 预印本(未经同行评审). DOI: 10.31223/X5B507 |
| 2.12 | Kahl, A.C., Tran, L., Bhaduri, B. (2024). **Nighttime lights data as an indicator of electricity outage vulnerability: case study of Winter Storm Uri** | Research Square 预印本(未经同行评审) |
| 2.13 | Martinez, J.F., MacManus, K., Stokes, E.C., Wang, Z., de Sherbinin, A. (2023). **Suitability of NASA's Black Marble daily nighttime lights for population studies at varying spatial and temporal scales** | Remote Sensing, 15(10): 2611. DOI: 10.3390/rs15102611 |

**诚实摘要**

- **Román et al. 2019** — 飓风 Maria(2017,波多黎各)停电恢复监测的标杆论文:用每日卫星夜光构建空间分解的停电估计追踪恢复,强调其相对电力公司数据的优点(独立、公开、跨公司口径一致、**含分布式/离网电源**)。结果:全岛灯光即时下降约 80%;>120 天长期停电在乡村市镇占比更高(41% vs 城市 29%);同城内部因住房密度存在恢复不平等。**与本项目最近的方向是"含分布式电源"一句,但该文并未单独量化持续照明层。**
- **Cole et al. 2017** — 以 VIIRS DNB 影像中"缺失的城市灯光"识别停电,结合电力基础设施地理与昼夜人口,构建 Sandy(2012)停电产品并用神经网络预测停电位置(空间精度中等,r≈0.48–0.58)。自述首次协同三类数据定量估计城市停电。
- **Miller et al. 2018** — Matthew(2016)DNB 低光观测个案:红色精灵闪电、重力波、美国东南沿海大范围停电观测。**案例叙事论文,非统计化停电检测方法研究。**
- **Wang et al. 2018** — 介绍以 Black Marble VNP46 每日产品(大气+BRDF 校正)监测灾害停电的能力。**短篇会议论文,产品能力介绍为主,摘要未给出统计验证结果。**
- **Xu & Qiang 2021** — 用月光校正的 SNPP-VIIRS 逐日影像分析 Sandy 期间夜光时空变化;基于"恢复轨迹"概念计算扰动与恢复,回归关联风速、房屋损毁、土地覆盖、Twitter 关键词等。社区(城市)韧性评估应用。
- **Azad & Ghandehari 2021** — 以逐日夜光为停电代理,度量 PR 889 个县级行政区约 8 个月的无电天数,Quasi-Poisson 回归:距登陆点每远 50 km 无电天数约少 30%;贫困率每升 10 pp 恢复时间约增 2%。单事件相关分析。
- **Lin & Deng 2024** — 用 2014–2019 NTL 时序比较三种自动化方法(谷底检测 AVD、分段回归、ARIMA)估计 Maria 后 PR 停电-恢复时长,AVD 最稳健。**其"恢复"是夜光信号恢复,未与 EAGLE-I 等官方停电记录互验。**
- **Zheng et al. 2025** — 用 Black Marble 逐日夜光对 10 场美国强飓风 446 个重灾县逐像元做贝叶斯变点检测与时间聚类,刻画恢复并与社会经济、FEMA 援助关联:同县内恢复时长相差约 7 倍,聚合统计大幅低估异质性,少数族裔恢复不平等普遍。**这是与本课题"多事件、像元级恢复曲线"最直接相关的近期论文。**
- **Arora et al. 2026** — 指出多日聚合夜光掩盖逐日动态,建立逐日夜光损失与停电的经验关系(考虑背景辐射与月光),两阶段框架(检测停电状态→估计规模);训练 Irma/Michael/Ida/Ian,样本外测试加州 PSPS 与 PR Fiona(2022),并应用于土耳其(2023)/缅甸(2025)地震。开源、灾种无关。
- **Chakraborty et al. 2025** — 用 2012–2022 Black Marble 在 1 km 分辨率绘制全球用电可及缺口,与国家调查比对一致。**关注长期"通电/无电",非灾害停电。**
- **Rice et al. 2026(预印本)** — OWL-I 框架:2012–2024 VIIRS/Black Marble 约 1 km 全球停电检测,声称联合校正月光/几何/雪反照率/时间效应,既有方法易假阳性而 OWL-I 在未见事件上保持校准。**未经同行评审。**
- **Kahl et al. 2024(预印本)** — Uri 风暴夜光"停电"信息 + 输电/医院/树木等预测层,休斯敦 MaxEnt 停电可能性建模(平均 AUC 0.758,电力线密度贡献 73%)。**未提及 EAGLE-I,未与官方停电记录互验;证据等级低。**
- **Martinez et al. 2023** — 直接评估 VNP46A2 与人口研究适配性:月均 NTL 与人口计数高度相关,但像素级变化主要归于经济多样化;灾后短期 NTL 可反映基础设施损毁但**与流离失所者位置不相关**。对用逐日 VNP46A2 做人口类推断是重要的诚实性参照。

**相关性**:全部为城市/灾害/社会感知导向;是项目"以夜光观测停电"的文献主线。**注意:没有任何一篇单独识别"停电期持续发光层(floor)"这一现象——这是文献空白(见"缺口清单")。**

---

## M3 · 县级停电数据 EAGLE-I(处理变量来源)

| # | 文献 | 出处 |
|---|---|---|
| 3.1 | Brelsford, C., Tennille, S., Myers, A., et al. (2024). **A dataset of recorded electricity outages by United States county 2014–2022** | Scientific Data, 11: 271. DOI: 10.1038/s41597-024-03095-5 |
| 3.2 | Saki, S., Sofia, G., Kar, B., Anagnostou, E. (2026). **A spatiotemporally harmonized dataset of utility-reported power outages and NWS VTEC weather warnings for the CONUS (2015–2024)** | Scientific Data. DOI: 10.1038/s41597-026-08356-z |
| 3.3 | Saki, S., Sofia, G., Kar, B., Anagnostou, E. (2025). **A multi-year analysis of the impact of heatwaves and compound weather events on power outages** | Scientific Reports, 15: 30846. DOI: 10.1038/s41598-025-15065-x |
| 3.4 | Xu, L., Lin, N., Perera, A.T.D., et al. (2026). **Climate change exacerbates disparities of energy resilience in New York City** | Nature Communications, 17: 6619. DOI: 10.1038/s41467-026-73247-1 |

**诚实摘要**

- **Brelsford et al. 2024** — EAGLE-I 官方数据论文:ORNL 平台每 15 分钟抓取约 400 家公用事业停电网页,聚合到县(2014–2022;2022 年覆盖 3,044/3,226 县、456 家公司、约 92% 客户),分母由 LandScan USA 人口、EIA-861 与服务区建模。**作者明示局限:短于 15 分钟不可靠、约 8% 客户无覆盖、缺失行无法区分真零与采集失败、手工修正无标记合并。** 数据存 figshare(DOI 10.6084/m9.figshare.24237376,即本项目所用来源)。
- **Saki et al. 2026** — 将 EAGLE-I 县级停电与 NWS VTEC 天气警报时空对齐,构建 2015–2024 CONUS 逐小时事件关联档案,附数据可用性诊断。明确保留 EAGLE-I 底层局限。
- **Saki et al. 2025** — 用 EAGLE-I(2014-11 至 2022-12)定义县级停电事件(超县历史 75 分位),逐步回归选气象因子、SOM 聚类(稳定性 ARI>0.8),识别热浪停电热点与区域驱动因子。**多事件县级空间模式聚合分析,但非同一城市跨事件的秩相关检验。**
- **Xu et al. 2026** — 用 Con Edison 10 分钟级 Isaias 停电数据 + EAGLE-I 的 Henri/Ida/Elsa 记录校准风速-停电脆弱曲线(对数正态 CDF)与恢复函数(逆 Weibull),驱动 CMIP6 合成台风评估 NYC 70 子网失负荷概率与分布式光储支撑;发现韧性差异主要源于架空/地下电网结构与居住隔离。**"脆弱曲线+恢复函数"式韧性建模,非夜光观测研究,但 EAGLE-I 用法(部分事件)与本项目相同。**

**相关性**:3.1 是处理变量的正典出处;3.2–3.4 是 EAGLE-I 衍生应用。基础设施/灾害方向,"城市"为部分相关。

---

## M4 · 事件测量设计:中位数基线 / SNR 门 / F 比值

**诚实说明**:以"事件前中位数基线 + 信噪比门 + 深中断夜/基线中位数之比"为题的专门方法论文**未检索到**;该设计属于本项目的自建估计量。文献上由三块支撑:(i) M2 的应用论文普遍采用"前-后对比/基线归一"思想(如 Román 2019、Zheng 2025 的变点/基线方法,Arora 2026 的背景辐射与月光校正);(ii) M1 产品论文定义了云筛/缺口填补的可用夜;(iii) M5 的变化检测阈值校准传统。综述写作时应如实表述为"在既有前-后对比实践基础上的特定化估计量",不要虚构先例。

---

## M5 · 安慰剂 / 置换校准阈值 + KS 检验(G1 门)

| # | 文献 | 出处 |
|---|---|---|
| 5.1 | Ernst, M.D. (2004). **Permutation methods: a basis for exact inference** | Statistical Science, 19(4): 676–685 |
| 5.2 | Abadie, A., Diamond, A., Hainmueller, J. (2010). **Synthetic control methods for comparative case studies: estimating the effect of California's tobacco control program** | JASA, 105(490). DOI: 10.1198/jasa.2009.ap08746 |
| 5.3 | Abadie, A. (2021). **Using synthetic controls: feasibility, data requirements, and methodological aspects** | J. Economic Literature, 59(2): 391–425 |
| 5.4 | Lipsitch, M., Tchetgen Tchetgen, E., Cohen, T. (2010). **Negative controls: a tool for detecting confounding and bias in observational studies** | Epidemiology, 21(3): 383–388 |
| 5.5 | Bruzzone, L., Prieto, D.F. (2000). **Automatic analysis of the difference image for unsupervised change detection** | IEEE TGRS, 38(3): 1171–1182 |
| 5.6 | Massey, F.J. (1951). **The Kolmogorov-Smirnov test for goodness of fit** | JASA, 46(253): 68–78 |

**诚实摘要**

- **Ernst 2004** — 置换检验教学综述:自 Fisher(1935)以来的原理,组间可交换假设下精确且无分布假定;是"以随机重排构造零分布"的统计学正典。**纯方法文献,无城市应用。**
- **Abadie et al. 2010** — 合成控制法评估加州控烟法案;引入的显著性推断即"安慰剂单元"式置换的规范出处。**注意:其安慰剂是"把未处理单元当假想处理"(in-space),与本项目"事件前伪时间窗口"(in-time)思想同源但构造不同,综述中须如实区分。**
- **Abadie 2021** — 合成控制综述与实务指南,含安慰剂检验/置换推断作用的最权威表述。纯方法经济学文献。
- **Lipsitch et al. 2010** — 观察研究中用阴性暴露/阴性结局对照探测混杂与偏倚,给出可检出条件。与本项目"事件前伪窗口校准假阳性率"逻辑同属"以应当无效应的参照暴露定阈值"的思想。偏医学,无城市应用。
- **Bruzzone & Prieto 2000** — 遥感变化检测中"变化/未变化"阈值自动化的经典:对差值影像的未变化类做 EM 参数化建模后按误差最小化定阈值,或用 MRF 引入空间上下文。**与本项目"无事件期伪窗口经验分位数定阈"思路相近但机理不同(参数化 EM vs 非参数分位);这是能找到的最接近的遥感阈值校准文献。**
- **Massey 1951** — KS 检验早期英文系统整理(百分位表、功效、置信限)。**注意这是单样本拟合优度版本;本项目 G1 门用的两样本 KS 应溯源 Smirnov 原始工作与统计教科书,引用时需如实标注。**

**相关性**:本主题以方法学正典为主(统计/计量/流行病学),遥感侧仅 Bruzzone 2000。未检索到夜光研究中使用两样本 KS 的先例——**"安慰剂伪窗口 + 分位阈值 + KS 门"的组合是本项目自建,综述中应如实说明**。

---

## M6 · 归因设计:匹配对照 + L2 惩罚逻辑回归 + 单调先验 + AUC/置换零 + 留一事件验证

| # | 文献 | 出处 |
|---|---|---|
| 6.1 | Rosenbaum, P.R., Rubin, D.B. (1983). **The central role of the propensity score in observational studies for causal effects** | Biometrika, 70(1): 41–55 |
| 6.2 | Stuart, E.A. (2010). **Matching methods for causal inference: a review and a look forward** | Statistical Science, 25(1): 1–21 |
| 6.3 | Ho, D.E., Imai, K., King, G., Stuart, E.A. (2007). **Matching as nonparametric preprocessing for reducing model dependence in parametric causal inference** | Political Analysis, 15(3): 199–236 |
| 6.4 | Andam, K.S., Ferraro, P.J., Pfaff, A., Sanchez-Azofeifa, G.A., Robalino, J.A. (2008). **Measuring the effectiveness of protected area networks in reducing deforestation** | PNAS, 105(42): 16089–16094 |
| 6.5 | Tibshirani, R. (1996). **Regression shrinkage and selection via the lasso** | JRSS-B, 58(1): 267–288 |
| 6.6 | Phillips, S.J., Anderson, R.P., Dudík, M., Schapire, R.E., Blair, M.E. (2017). **Opening the black box: an open-source release of Maxent** | Ecography, 40(7): 887–893 |
| 6.7 | Koklev, P. (2025). **What's the price of monotonicity? A multi-dataset benchmark of monotone-constrained gradient boosting for credit PD** | arXiv:2512.17945 |
| 6.8 | Roberts, D.R., et al. (2017). **Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure** | Ecography, 40(1): 30–42 |
| 6.9 | Ploton, P., et al. (2020). **Spatial validation reveals poor predictive performance of large-scale ecological mapping models** | Nature Communications, 11: 4540 |
| 6.10 | Louf, R., Barthelemy, M. (2014). **A typology of street patterns** | J. R. Soc. Interface, 11(101): 20140924 |

**诚实摘要**

- **Rosenbaum & Rubin 1983** — 倾向得分定义与奠基:仅对这一标量得分做平衡即可消除所有观测协变量偏倚。所有匹配设计的奠基论文(纯统计)。
- **Stuart 2010** — 匹配方法统一综述与使用指南(倾向得分、子分类、加权、诊断、敏感性分析),是"锚点设施 vs 协变量匹配对照"设计的方法学总纲。跨领域方法综述。
- **Ho et al. 2007** — 匹配作为"非参数预处理"以降低参数模型依赖(MatchIt 的理论基础)。(核验仅得书目字段,概述严格限于标题主张,未引申。)
- **Andam et al. 2008** — 匹配对照估计干预效应在遥感结果上的经典环境应用:哥斯达黎加保护区使毁林减少约 10%,而未匹配方法高估 65% 以上。**"匹配设计 + 遥感观测结局"与本项目 H2 设计直接可比,但领域是森林不是城市。**
- **Tibshirani 1996** — lasso 正典;本项目主模型是 L2(岭)惩罚逻辑回归,lasso 是惩罚族的规范出处之一。**本身不涉及逻辑回归与城市应用**(岭回归正典 Le Cessie & van Houwelingen 1992 未核验,见排除清单)。
- **Phillips et al. 2017** — Maxent v3.4.0 开源 + R 包 maxnet(用 glmnet 正则化 GLM 拟合);cloglog 输出与非齐次泊松过程解释。**"惩罚 GLM + 特征构造"的生态学标准实现,与本项目主模型同构;但领域是物种分布建模。**
- **Koklev 2025 (arXiv)** — 5 个数据集、3 个梯度提升库上系统对比单调约束 vs 无约束的违约概率模型,定义"单调性代价"(PoM):大数据集上通常 <0.2%、小数据集约 2–3%,即单调约束近乎"免费"买到可解释性。**与本项目"单调先验 + 单调约束 depth-1 提升树"直接相关,但领域是信贷风险。**
- **Roberts et al. 2017** — 带时间/空间/层级结构数据的交叉验证策略系统比较:随机 CV 忽略依赖会低估预测误差;给出按结构选策略的建议。对应本项目"留一事件验证"的动机。
- **Ploton et al. 2020** — 著名实证警告:中非森林生物量制图中,随机验证显示高预测力,空间验证显示几乎无真实预测力——忽略空间自相关的验证会产生表观高精度。对"必须按事件/空间结构验证"的最强证据。
- **Louf & Barthelemy 2014** — 城市形态"指纹":131 个全球城市(OSM 数据)街区形状因子分布的层次聚类,得四大街道形态家族。**重要纠正:经全文核查,该文比较用的是自定义 L^n 范数距离 + 层次聚类,并未使用 KS 检验;仅可作"城市研究中跨城市分布比较"的代表引用,不可表述为 KS 应用例。**

**相关性**:本主题城市/遥感直接应用仅 6.4(遥感毁林匹配)、6.9(遥感制图验证)、6.10(城市形态);其余为统计/机器学习方法正典。**单调约束模型在城市遥感文献中罕见(检索确认),其应用正典在生态建模(maxnet)与信贷风险(Koklev)——综述须如实标注。**

---

## M7 · 表后(BTM)自发电文献

| # | 文献 | 出处 |
|---|---|---|
| 7.1 | Yu, J., Wang, Z., Majumdar, A., Rajagopal, R. (2018). **DeepSolar: a machine learning framework to efficiently construct a solar deployment database in the United States** | Joule, 2(12): 2605–2617. DOI: 10.1016/j.joule.2018.11.021 |
| 7.2 | Bu, F., Cheng, R., Wang, Z. (2023). **A two-layer approach for estimating behind-the-meter PV generation using smart meter data** | IEEE Trans. Power Systems. DOI: 10.1109/TPWRS.2022.3164010 |
| 7.3 | Sun, T., Feng, Y., Zanocco, C., Flora, J., Majumdar, A., Rajagopal, R. (2025). **Solar and battery can reduce energy costs and provide affordable outage backup for US households** | Nature Energy, 10: 1025–1040. DOI: 10.1038/s41560-025-01821-w |
| 7.4 | Kwasinski, A., Andrade, F., Castro-Sitiriche, M.J., O'Neill-Carrillo, E. (2019). **Hurricane Maria effects on Puerto Rico electric power infrastructure** | IEEE Power & Energy Technology Systems J., 6(3): 85–94 |

**诚实摘要**

- **Yu et al. 2018 (DeepSolar)** — 深度学习扫描美国本土卫星影像识别光伏板位置与尺寸,构建公开部署数据库;发现住宅光伏密度在约 1,000 人/mi² 附近最高、随收入升至约 15 万美元而增、与基尼系数负相关。**屋顶光伏的图像识别研究,与停电持续期照明无直接关系,不应过度引申。**
- **Bu et al. 2023** — 从智能电表逐时净负荷中两层分离未知屋顶光伏出力与原生需求(不需阵列参数/气象/历史样本)。代表"公用事业对 BTM 光伏不可见、需反演"的一类研究。**与停电或夜光无关。**
- **Sun et al. 2025** — 对 50 余万美国家庭建模(ResStock/PVWatts/EIA/PowerOutage.us/Census):60% 家庭可降电费(均省 15%),63% 可获可负担停电备用(均覆盖 51% 基本需求);但受益与高停电风险地区错配。**注意:所抓取页面未出现对燃油备用发电机的成本/排放对比,不能当作"发电机 vs 光伏"的证据。**
- **Kwasinski et al. 2019** — 2017 年 12 月实地照片调查评估 Maria 对 PR 电网影响:全岛停电逾十个月,输配电受损远重于近年美国其他飓风,山地地形拖慢恢复。**摘要层面未量化用户自备发电机采纳——是电网损毁评估,不是 BTM 发电机采用研究。**

**相关性(诚实结论)**:BTM 文献主体是光伏图像识别与智能电表反演,**均不涉及"停电期持续照明"现象**;多轮检索未找到可核验的、量化 PR 灾后家用发电机采纳/存量的同行评审论文(仅 NREL 报告与质性健康研究,未达收录标准)。**"以独立锚点(许可/OSM 设施)检验 BTM 机制"无直接先例,是文献空白。**

---

## M8 · 协变量数据:NLCD / 不透水面 / OpenStreetMap

| # | 文献 | 出处 |
|---|---|---|
| 8.1 | Homer, C., et al. (2020). **Conterminous United States land cover change patterns 2001–2016 from the 2016 National Land Cover Database** | ISPRS J. Photogramm. Remote Sens., 162: 184–199 |
| 8.2 | Zhang, X., et al. (2020). **Development of a global 30 m impervious surface map using multisource and multitemporal remote sensing datasets with the Google Earth Engine platform** | Earth System Science Data, 12(3): 1625–1648 |
| 8.3 | Haklay, M. (2010). **How good is volunteered geographical information? A comparative study of OpenStreetMap and Ordnance Survey datasets** | Environ. Planning B, 37(4): 682–703 |
| 8.4 | Barrington-Leigh, C., Millard-Ball, A. (2017). **The world's user-generated road map is more than 80% complete** | PLOS ONE, 12(8): e0180698 |
| 8.5 | Crooks, A., et al. (2015). **Crowdsourcing urban form and function** | IJGIS, 29(5): 720–741 |

**诚实摘要**

- **Homer et al. 2020** — NLCD 2016 官方说明论文:30 m、7 个时期(2001–2016),含土地覆盖、城市不透水面比例与 fractional cover;2011 总体精度 83%。建设用地是"最永久"的增长类型(净增近 29,000 km²)。**使用 NLCD 类别作协变量时的出处文献。**
- **Zhang et al. 2020** — GEE 上融合 Landsat-8、Sentinel-1 SAR 与 VIIRS 夜光,自动样本 + 局部随机森林生产 2015 全球 30 m 不透水面(OA 95.1%)。**注意其把夜光当作制图输入特征之一——说明 NTL 与不透水面在城市强度表征上互补。**
- **Haklay 2010** — OSM 质量(英格兰 vs 军械测量):位置精度约 6 m,机动车道重合约 80%,但覆盖仅 29% 且 24% 只有线没属性。**2010 年快照,不能外推到当今美国城市。**
- **Barrington-Leigh & Millard-Ball 2017** — OSM 全球路网完整度:2016 年约 83%(95% CI 81–84%);完整度与人口密度呈 U 型,小镇最易缺漏。支持"OSM 路网作密度协变量"的可行性,同时提示区域异质。
- **Crooks et al. 2015** — 众包数据(社交媒体、轨迹、OSM)研究城市形态-功能的综述与议程,为"OSM 设施/POI 刻画城市功能"提供概念依据(非具体产品)。

**相关性**:8.1/8.2 为协变量产品出处;8.3/8.4 是 OSM 数据质量正典;8.5 支撑 OSM 设施锚点的概念合法性。

---

## M9 · 韧性曲线与恢复量化(R(t) = G(t) + floor 的框架出处)

| # | 文献 | 出处 |
|---|---|---|
| 9.1 | Bruneau, M., Chang, S.E., Eguchi, R.T., et al. (2003). **A framework to quantitatively assess and enhance the seismic resilience of communities** | Earthquake Spectra, 19(4): 733–752 |
| 9.2 | Cimellaro, G.P., Reinhorn, A.M., Bruneau, M. (2010). **Framework for analytical quantification of disaster resilience** | Engineering Structures, 32(11): 3639–3649 |
| 9.3 | Ouyang, M., Dueñas-Osorio, L., Min, X. (2012). **A three-stage resilience analysis framework for urban infrastructure systems** | Structural Safety, 36–37: 23–31 |
| 9.4 | Panteli, M., Mancarella, P. (2015/2017). **Modeling and evaluating the resilience of critical electrical power infrastructure to extreme weather events** | IEEE Systems Journal, 11(3): 1733–1742 |
| 9.5 | Zheng et al. 2025; Xu et al. 2026; Román et al. 2019 | (同 M2/M3,夜光/停电数据的恢复曲线实证) |

**诚实摘要**

- **Bruneau et al. 2003** — 韧性研究奠基概念论文:社区地震韧性四维度(技术/组织/社会/经济)定义框架 + 定量测度,以功能损失-恢复的**"韧性三角形"**为图形化度量。概念+示例计算,**不涉及遥感或停电数据**。
- **Cimellaro et al. 2010** — 把概念框架解析化:定义"韧性函数"(功能-时间曲线的积分/损失),作为政策与工程决策工具。结构工程/解析框架,无遥感。
- **Ouyang et al. 2012** — 城市基础设施系统"三阶段"韧性分析框架(高被引)。**诚实声明:存在性已经 Crossref/OpenAlex/S2 核验,但出版商封锁导致摘要不可得,三个阶段的具体内容未能从抓取页面确认——引用前需人工核对原文。**
- **Panteli & Mancarella 2015** — 电力系统韧性概念+仿真框架:序贯蒙特卡洛时序仿真、脆弱曲线赋天气相关失效概率、系统级韧性度量。**方法完全是仿真,不使用观测性停电或夜光数据。**
- 交叉参考:M2 的 Zheng et al. 2025(10 场飓风像元级恢复曲线)、Román et al. 2019(PR 恢复轨迹)与 M3 的 Xu et al. 2026(观测校准的恢复函数)是"韧性曲线 + 观测数据"一脉的实证文献。

**诚实备注**:以 "resilience trapezoid" 为题的方法学文献极少(仅一篇 2021 年 LNEE 会议章节,分量不足,未收录);主流做法是引 Bruneau(三角形)与 Cimellaro(解析积分)作量化锚点。**"把恢复曲线分解为恢复项 G(t) + 持续项 floor"的加性分解是本项目的自建表述,文献中未见先例。**

---

## M10 · 跨事件空间秩稳定性(复现设计)

| # | 文献 | 出处 |
|---|---|---|
| 10.1 | Tate, E. (2012). **Social vulnerability indices: a comparative assessment using uncertainty and sensitivity analysis** | Natural Hazards, 63: 325–347 |
| 10.2 | Molinari, D., Scorzini, A.R., et al. (2020). **Are flood damage models converging to "reality"? Lessons learnt from a blind test** | Nat. Hazards Earth Syst. Sci., 20: 2997–3017 |
| 10.3 | Nateghi, R., Guikema, S.D., Quiring, S.M. (2011). **Comparison and validation of statistical methods for predicting power outage durations in the event of hurricanes** | Risk Analysis, 31(8) |

**诚实摘要**

- **Tate 2012** — 三种社会脆弱性指数构建法在替代方案下排名稳健性的敏感性/不确定性分析:演绎式对变量变换最敏感、层级式对权重敏感、归纳式对指标集与尺度敏感。"空间排名对构建选择的稳定性"的方法学参照,**不涉及灾害事件间重复**。
- **Molinari et al. 2020** — 8 团队盲测 9 个洪水损失模型(同案例):估计相差最大约 12.6 倍且全部系统性高估。模型间与模型-现实收敛性的证据,**非跨事件秩相关**。
- **Nateghi et al. 2011** — 五种统计模型对飓风停电时长的样本外预测比较(检验事件 Ivan),BART 最准确。停电时长模型的跨数据集验证传统(Guikema/Liu/Davidson 一系)。无夜光、无空间秩稳定性。

**诚实结论**:**以"同一城市重复灾害事件间空间影响模式的秩稳定性(Spearman 型)"为题的方法学论文在城市遥感领域几乎没有**。相邻的是 (i) 指数构建稳健性(Tate),(ii) 损失模型盲测(Molinari),(iii) 停电模型的跨事件外推验证(Nateghi)。**若综述写入,应如实说明 rank-stability 检验是本课题自建方法而非既有范式。**

---

## M11 · 社会感知 / 城市感知框架 + GEE 平台

| # | 文献 | 出处 |
|---|---|---|
| 11.1 | Liu, Y., et al. (2015). **Social sensing: a new approach to understanding our socioeconomic environments** | Annals of the AAG, 105(3): 512–530 |
| 11.2 | Zheng, Y., et al. (2014). **Urban computing: concepts, methodologies, and applications** | ACM TIST, 5(3): 1–55 |
| 11.3 | Kitchin, R. (2014). **The real-time city? Big data and smart urbanism** | GeoJournal, 79(1): 1–14 |
| 11.4 | Barbosa, H., et al. (2018). **Human mobility: models and applications** | Physics Reports, 734: 1–74 |
| 11.5 | Crooks, A., et al. (2015). **Crowdsourcing urban form and function** | IJGIS(同 8.5) |
| 11.6 | Liu, J., et al. (2020). **Urban nighttime leisure space mapping with nighttime light images and POI data** | Remote Sensing, 12(3): 541 |
| 11.7 | Gorelick, N., et al. (2017). **Google Earth Engine: planetary-scale geospatial analysis for everyone** | Remote Sensing of Environment, 202: 18–27 |
| 11.8 | Gong, P., et al. (2020). **Annual maps of global artificial impervious area (GAIA) between 1985 and 2018** | Remote Sensing of Environment, 236: 111510 |
| 11.9 | Liu, X., et al. (2018). **High-resolution multi-temporal mapping of global urban land using Landsat images based on the Google Earth Engine Platform** | Remote Sensing of Environment, 209: 227–239 |

**诚实摘要**

- **Liu et al. 2015** — "社会感知"定义性论文:个体级地理空间大数据研究社会经济环境,两层含义——遥感的类比与**补充**(捕捉常规遥感无法获取的社会经济特征)+ 个体即传感器。概念/议程论文,用手机/微博/出租车举例,**不涉及夜间灯光**。
- **Zheng Yu et al. 2014** — 城市计算框架综述:"感知—管理—融合—可视化"流程,七类应用分类。数据例子以交通/移动/地理为主,不含卫星遥感主线。
- **Kitchin 2014** — 批判性城市研究视角:实时城市与 smart urbanism 的五点隐忧(数据政治、技术官僚、dataveillance、预测式警务、系统脆弱)。**不含任何遥感内容,仅在城市信息学概念谱系上有定位价值。**
- **Barbosa et al. 2018** — 位置大数据人类移动研究综述(个体/群体、短程/长程模型谱系 + 应用)。纯移动行为文献,不涉及遥感融合。
- **Liu J. et al. 2020** — Luojia-1 夜光 + **百度 POI**(不是 OSM)融合识别北京夜间休闲空间。"遥感 + 社会感知数据融合"的真实例证,但 POI 源为百度。
- **Gorelick et al. 2017** — GEE canonical 论文:PB 级数据目录与计算共置的**云平台**描述,"在 GEE 上做研究"的标准引用依据,本身非城市方法论、不涉夜光。
- **Gong et al. 2020** — GEE + 全档案 Landsat(+夜光、Sentinel-1)生产 1985–2018 逐年全球不透水面(GAIA,OA>90%)。"GEE + 时序档案 → 全球城市制图"代表应用。
- **Liu X. et al. 2018** — GEE 多时相 Landsat 30 m 全球城市土地制图(OA≈0.81–0.84,精度数字来自索引文本,出版社页反爬未能全文核验,特此说明)。

**相关性**:11.1/11.2 是社会感知/城市感知的概念锚;11.6 是夜光+社会感知数据融合实证;11.7–11.9 是平台与城市制图应用支撑。

---

## M12 · 城市代谢(目标 session "Neo Urban Metabolism" 的主题衔接)

| # | 文献 | 出处 |
|---|---|---|
| 12.1 | Wolman, A. (1965). **The metabolism of cities** | Scientific American, 213(3): 178–190 |
| 12.2 | Kennedy, C., et al. (2007). **The changing metabolism of cities** | J. Industrial Ecology, 11(2): 43–59 |
| 12.3 | Kennedy, C., et al. (2011). **The study of urban metabolism and its applications to urban planning and design** | Environmental Pollution, 159(8–9): 1965–1973 |
| 12.4 | Newell, J.P., Cousins, J.J. (2015). **The boundaries of urban metabolism: towards a political–industrial ecology** | Progress in Human Geography, 39(6): 702–728 |
| 12.5 | Chen, S., et al. (2025). **Monthly urban electricity power consumption prediction using nighttime light remote sensing: a case study of the Yangtze River Delta urban agglomeration** | Remote Sensing, 17(14): 2478(相邻证据,非城市代谢文献) |

**诚实摘要**

- **Wolman 1965** — 城市代谢概念奠基:城市类比有机体(输入水/食物/燃料,输出废弃物),以假想百万人口城市为算例。概念起源,无遥感成分。
- **Kennedy et al. 2007** — 五大洲 8 个大都市区代谢数据统一换算比较:多数城市人均水/能/物耗上升;强调存量过程与流量同样重要;坦承全球仅少数城市有代谢数据、口径不一。
- **Kennedy et al. 2011** — 城市代谢学科史综述 + 两个学派(能量当量法 vs 质量通量法)+ 四类应用(可持续指标/GHG 核算/政策模型/设计基础)。城市尺度流量核算文献,不含遥感方法。
- **Newell & Cousins 2015** — 文献计量评估:城市代谢三个彼此隔离的研究生态(政治生态/工业生态/城市生态),主张"边界隐喻"桥接。理论批判,与遥感无关。
- **Chen et al. 2025** — NTL(NPP/VIIRS + SDGSAT-1)+ 温度回归预测长三角月度城市电力消费(MARE 训练 7.96%/预测 10.38%)。**该文完全未使用 urban metabolism 框架,只是 NTL→电力消费回归;列为"最接近 UM+NTL 的相邻文献"时必须如实说明这一定位差异。**

**诚实结论(对投稿重要)**:多轮检索**未发现任何一篇明确以 urban metabolism 分析框架使用夜光方法的文献**;城市代谢主线(Wolman/Kennedy/Newell)全部基于城市尺度流量核算与理论批判。**本项目与 session 的衔接目前是概念类比(电力"基底层"作为城市代谢的一个流通量),而非有既成方法文献支撑的主线——写作时须如实处理。**

---

## 缺口清单(检索确认的文献空白 — 本项目的立身之处,亦是综述的"诚实边界")

1. **"停电期持续照明层(outage-persistent illumination floor)"作为研究对象**:夜光停电文献(Román 2019 → Zheng 2025 → Arora 2026)一致以"失光"为信号,**没有检索到任何一篇把灾期残留发光当作待识别与归因的信号层**。最接近的是 Román 2019 提到夜光估计"包含分布式/离网电源"这一口径性优点(一句,未量化)。
2. **以独立锚点(发电机许可/OSM 设施)检验 BTM 机制**:BTM 文献 = 光伏图像识别(DeepSolar 系)+ 智能电表反演(Bu 系),**无"锚点 vs 匹配对照可分性检验"先例**;PR 灾后发电机采纳的定量研究缺失(仅 NREL 报告与质性研究)。
3. **安慰剂伪窗口分位阈值 + KS 门**:统计正典存在(置换检验/合成控制安慰剂/阴性对照),遥感侧最接近的是 Bruzzone 的参数化阈值,**组合用法为自建**。
4. **单调约束模型**:应用正典在生态(maxnet)与信贷(Koklev 2025),**城市遥感中罕见**。
5. **跨事件空间秩稳定性**:无直接方法文献,仅有指数稳健性/模型盲测/跨事件验证三类相邻文献。
6. **夜光 + 城市代谢**:方法性连接在现有文献中**确实薄弱**。
7. 两样本 KS 在夜光研究中的使用:未检索到先例。

## 未核验而排除的文献(一律不引用)

- Krapf/Knüsel 等"夜光监测灾害恢复统计稳健性"论文(EarthArXiv 疑似)— 多轮检索未找到可验证记录。
- "叙利亚内战夜光监测"专题论文 — 未核验。
- Elith et al. 2011(MaxEnt 统计解释,Diversity & Distributions)— Wiley 403,OpenAlex 超时。
- Lobo et al. 2008(AUC 误导性, J. Biogeography)— 同上。
- Hanley & McNeil 1982(ROC 曲线下面积,Radiology)— 403。
- Hijmans 2012(空间排序偏差基准, Ecography)、Meyer & Pebesma 2022(Nat. Commun.)— 未完成抓取。
- Le Cessie & van Houwelingen 1992(岭逻辑回归正典)— 未核验。
- GSEA/Subramanian 2005(富集分析)— 未核验,不得引用。
- Homer et al. 2015(NLCD 2011 完成论文)、Wickham et al. 2013(NLCD 精度)、Senaratne et al. 2017(VGI 质量综述)— 存在性确认但摘要不可得,无法诚实总结。
- Zhang & Seto 2011(DMSP 城市化动态, RSE)— 存在性确认但摘要文本不可得。
- Miller et al. 2012(Suomi 夜间环境感知, PNAS)— 存在性确认,摘要未取得。
- DeepSolarEurope、POWEROutage 数据集论文、"resilience trapezoid"专门论文(仅 1 篇 LNEE 章节分量不足)— 未核验或不收。

## 引用风险提示(写作时注意)

- **Ouyang et al. 2012**:题录已核验,但三阶段内容未能从抓取页面确认,引用前须人工读原文。
- **Louf & Barthelemy 2014**:不可表述为 KS 应用(实际是自定义范数 + 聚类)。
- **Massey 1951**:是单样本 KS;两样本 KS 溯源应另找 Smirnov 正典。
- **Abadie 2010**:安慰剂是 in-space 型,与本项目的 in-time 伪窗口须区分表述。
- **Sun et al. 2025**:页面未见发电机对比内容,不可当"发电机 vs 光伏"证据。
- **Yu et al. 2018 (DeepSolar)**:是光伏识别,与停电持续照明无关,只作 BTM 可见性文献背景。
- **Kwasinski et al. 2019**:未量化发电机采纳,只是电网损毁评估。
- **Rice et al. 2026、Kahl et al. 2024**:预印本,未经同行评审,引用须标注。
- **Martinez et al. 2023**:对"逐日 VNP46A2 做人口类推断"给出否定性证据,是很好的限制性引用。
