# ShadowGrid

研究家庭备用发电机许可与停电的关系。所有命令从仓库根目录执行。

## 目录

```text
code/
  fetch/       EAGLE-I 与公开许可数据抓取
  permits/     原始许可解析、字段提取、标准化与 geocode
  analysis/    停电与许可分析、覆盖率及人口/tract 分析
  map/         地图数据和图件生成（流程见 code/map/README.md）
tests/         结构冒烟测试与统一表体检
data/
  raw/
    eaglei/{CA,PA,TX}/            EAGLE-I 15 分钟原始行，按州（本地，不进 Git）
    permits/{CA,PA,TX,FL,LA}/     各州原始许可文件投放夹（本地，不进 Git）
  processed/                      按县按日汇总的停电数据（主表 git 跟踪）
  legacy/                         NTL 时代旧州表（仅本地保留）
output/
  unified/       permits_unified.csv、permits_CA.csv、permits_TX.csv
  analysis/      CA/ PA/ TX/ all/，各含 metadata/ tables/ figures/；跨州表在 all/tables/
  map/           cache/（坐标缓存与 geocode 队列）、web/（地图 demo）
  cache/         parser/（许可解析增量缓存）、geography_2020/（TIGER 地理缓存）
```

`permits_unified.csv` 是解析后的跨州九字段基表（48,028 行 / 51 地区）。`permit_CA.csv` / `permits_TX.csv` / `permits_PA.csv` / `permits_FL.csv` / `permits_LA.csv` 是各州 34 列扩展表（build 12 列 → 特征 16 列 → tract 富化 34 列）。PA、FL、LA 也保留原始州目录和跨州基表中的记录，等对应的扩展 build 脚本落地后再生成州扩展表。

## 常用命令

```bash
.venv/bin/python code/permits/parse_original_files.py        # 增量解析投放夹
.venv/bin/python code/permits/build_permits_CA.py            # 或 build_permits_TX.py
.venv/bin/python code/permits/extract_features.py --input output/unified/permit_CA.csv
.venv/bin/python code/analysis/tract2020_analysis.py --state 06   # CA；--state 48 = TX
.venv/bin/python code/map/make_map_demo.py
.venv/bin/python code/analysis/analysis.py                   # 事件-bump 相关
.venv/bin/python code/analysis/analysis_seasonal.py          # 季节调整 / 暴露面板 / SCE 诊断
.venv/bin/python -m http.server 8899 -d output/map/web
```

抓取命令：`code/fetch/fetch_eaglei.py --state 06|48` 和 `code/fetch/fetch_texas_permits.py`。Google geocode 会产生费用，只有需要刷新坐标时才手动运行 `code/permits/geocode_google.py` 并提供 key。

解析缓存位于 `output/cache/parser/`。移动原始文件后 relpath 会变，parser 会对移动的文件重新解析（结果应一致，可用行数校验）。停电数据分母 = EAGLE-I 自带 2022 建模县客户数（DQI）。

## 关键口径备忘

- 处理组（PSPS 县）许可源 = 县建设局导出 ≈ 全县；对照组多为城市拼接（LA/Orange 等），按 `county_fips` 上卷到县；覆盖审计见 tract2020 的 `county_agrees_with_source`。
- TX 未设市建制的县属地区法律上不要求住宅电气许可（县一级"无数据"是法律空缺，不是数据缺失）。
- Sugar Land 一台安装 ≈ 3 张许可（ELECTRICAL/PLUMBING/GENERATOR 工类）。
- Amarillo 已缓办：老版式（2008–2022）不含电气许可，新版式月均仅 ~1 条 generator 记录。

All NTL-era code/outputs live in `data/legacy/`.
