# E5 数据采集计划(v1,2026-09-23)

> **§1 许可筛选规则已冻结(2026-09-23,用户确认;先于查看任何许可地址)**,冻结内容即下文 §1 五条,不得修改。

> 纪律:**许可筛选规则在下载/查看地址之前冻结**(下 §1);全部数据自带来源与下载日期记录。
> 采集范围 = 事件 ROI 外框(`docs/notes/roi_extents.csv`)± 10 km;许可例外(县全域)。
> 采集单位 = ROI;建模单位 = 500 m 像元(与 NTL 对齐);报告单位 = tract(v1.1 估计量)。

## 1. Miami-Dade 发电机许可(唯一许可锚点)

> **执行记录(2026-09-24,用户选 (b))与重大发现:**
> 1. 现行公开图层 `miamidade_permit_data`(FeatureServer)只保留滚动两年窗口(2024-09→2026-09),**无 2017(Irma)数据**;旧版本与 Wayback 存档均不存在。
> 2. 采用 (b):同学公开仓库存档的 `miamidade_filtered.shp` 已下载(592 条,TYPE=ELEC,工种代码 0038 "STANDALONE GENERATOR",RESCOMM 商 93/住 499,签发日 2005→2026)。来源:github.com/zhiyuanzhaomicheal/Practicum `project/data/dade_test/`。
> 3. **按冻结 §1 规则过滤 → 0 个可用锚点**:签发早于 Irma 的仅 9 条,状态全部为 E;其余 99% 为 2017 年后签发(2023–2026 占约七成)。
> 4. 复原同学的验证口径(读其 `miami_dade_groundtruth_validation.py`,未执行):其 169 个锚点(139R+30C)落在研究框内,**无任何日期过滤**——用 2023–2026 签发的许可当 2017 年飓风的"地面真值"构成时间泄漏(事后安装 ≠ 灾时已存在)。其 JSON 自注 "Sanity check only",报告正文升格为 external validation。
> 5. **后果**:Irma 的许可锚点在 (b) 路线与冻结规则下不可得;v1.1 §5 的住宅版 Miami 验证同样受影响(同源数据、同样的时间错位),需按 §5 增补的修订条款处理。待用户决定:(a) 公共记录申请(挂后台)或 (c) H2 仅用 OSM 设施锚 + limitation 声明。
> 6. 该文件仍可用的诚实角色:作为**"现存发电机存量"(2023–2026)描述层**,或作为显式披露时间泄漏的**事后敏感性分析**,不得作确认性锚点。

- **来源**:MDC Open Data(building permits 数据集,Csv/API 公开)。
- **筛选规则(冻结稿,先于查看地址)**:
  1. 许可类型/描述含 generator;
  2. 签发日期 < 2017-09-10(Irma 事件日);
  3. 状态 ∈ {issued, finaled, completed};
  4. 坐标落在 Irma_Miami ROI ± 10 km 内;
  5. 商业/住宅按许可用途字段分类(字段名下载时确认)。
- **交叉验证**:与同学 148 地址比对(预期重叠但非全等;只对答案,不作输入)。→ 已执行:其口径为 169(无日期过滤),见上执行记录第 4 条。

## 2. OSM 设施锚点 + 路网(全部 18 个已测事件)

- Overpass API,按 ROI 外框:
  - 设施点:hospital/airport/fire_station/police/plant(发电厂,`power=plant`);
  - 路网线:major/minor 两次级即可,密度按像元内总长度。
- 记录查询时间戳(Overpass 数据随时间演化,留痕)。

## 3. 土地覆盖与不透水面

- **本土 16 事件**:GEE `USGS/NLCD` 项目裁剪导出,30 m;世代按 v1.1 规则(距事件 ≤5 年最近世代:2016/2019/2021);land cover + imperviousness 两层。
- **PR 2 事件**:NOAA C-CAP 30 m(PR 覆盖确认);开发类聚合对齐 NLCD developed 分级口径,跨源差异记录为 A8 敏感性。
- ResFrac(住宅占比)= developed low + medium 份额(v1.1 §2)。

## 4. Census 界线

- TIGER 2020 tracts:涉及州(SC NC FL OK LA GA NY NJ MI TX AL + PR)整州下载(量小);
- counties 已有;ACS 5 年(2022)tract 级住宅户数(Θ_res 的归一备用)。

## 5. 产出目录约定

```
data/raw/e5/
  permits_mdc/          原始 + 冻结过滤后 CSV + 交叉验证记录
  osm/                  逐事件设施点/路网 GeoJSON + 查询日志
  nlcd/                 逐事件 30 m GeoTIFF(GEE 任务留痕)
  ccap_pr/              PR 土地覆盖
  tracts/               TIGER 2020 tract shapefile
```

## 6. 顺序与工时

1. 冻结 §1 规则 → 下载许可 → 过滤 → 交叉验证(半天);
2. Overpass 18 ROI 设施+路网(半天,含日志);
3. GEE NLCD 16 任务提交 + C-CAP PR(任务周期 ~1 天,与 2 并行);
4. tracts + ACS(1 小时);
5. 全部落 `data/raw/e5/` 后,写 `code/build_anchor_covariates.py` 聚合到像元/tract。
