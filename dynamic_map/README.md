# dynamic_map — 家庭备用发电机许可证时间演化管线

从持续更新的原始许可文件生成加州统一许可证表 + 交互式时间演化地图 demo。
本文件夹自包含：所有脚本在 `code/`，所有生成物在 `output/`。

## 目录结构

```
dynamic_map/
├── code/                        # 全部脚本（只读 input，只写 output/）
│   ├── parse_original_files.py  # 1. 解析原始文件 -> permits_unified.csv（增量缓存）
│   ├── screening.py             #    household（独栋住宅）筛选规则，单一事实源
│   ├── build_permits_CA.py      # 2. 统一表 -> permits_CA.csv（加州、place 元数据、坐标合并、排序）
│   ├── geocode_google.py        # 3. 待 geocode 队列 -> Google 坐标缓存（断点续跑，重复地址免费）
│   ├── make_map_demo.py         # 4. permits_CA.csv -> web/data.js
│   └── validate_permits_unified.py  # 数据体检（schema/日期/fips 一致性）
└── output/                      # 全部生成物（不进 git）
    ├── permits_unified.csv      #    全州统一表（9 列，含非加州行，held out）
    ├── permits_CA.csv           #    加州 12 列表：place_name/place_kind/state + 坐标
    ├── parser_cache/            #    每个源文件只解析一次的行缓存 + manifest
    ├── mapcache/                #    坐标缓存：coord_reuse（旧导出复用）/ google_geocoded / geocode_queue
    └── web/                     #    地图 demo（index.html + 生成的 data.js）
```

**输入**：`<repo>/data/original_files/`（持续更新的投放夹，不动它；新文件丢进去即可）。

## 日常运行（有新数据时）

```bash
.venv/bin/python dynamic_map/code/parse_original_files.py     # 只增量解析新增/修改的文件
.venv/bin/python dynamic_map/code/build_permits_CA.py         # 重建 permits_CA.csv + 待 geocode 队列
# 若上一步报告队列非空：
.venv/bin/python dynamic_map/code/geocode_google.py --key=... # 只 geocode 新地址（已缓存跳过）
.venv/bin/python dynamic_map/code/build_permits_CA.py         # 合并坐标
.venv/bin/python dynamic_map/code/make_map_demo.py            # 刷新地图数据
```

看 demo：

```bash
.venv/bin/python -m http.server 8899 -d dynamic_map/output/web
# 打开 http://127.0.0.1:8899 （或直接双击 output/web/index.html）
```

## 各步说明

| 步骤 | 说明 |
|---|---|
| parse | 源格式：csv/xlsx/xls/伪xls(HTML)/json/pdf（多种版式适配器）。行必须提到 generator（发电机出口文件放宽到 Generac/standby/ATS），再过 household 筛选。改了 `PARSER_VERSION` 才会全量重解析。region/fips 从文件名推断；认不出的进 `output/permits_unmapped.csv`，往 `SRC_PATTERNS` 加一行即可。 |
| build | 只取 fips 以 06 开头的加州行；每行带 place_name/place_kind(city|county)/state；city 从源列或地址尾回填。坐标优先级：源文件原生 > 旧导出复用(coord_reuse) > Google 缓存。排序：地名 A→Z，组内签发日期升序。 |
| geocode | 查询串自动拼 ", County/City, CA" 并限制 components=CA；约 $5/千次；结果按查询串缓存，重跑/中断零费用。垃圾地址（"No Address"等）不 geocode、不入队。 |
| demo | 累计（默认）/当年新增两模式；播放/滑块/柱图点击选年；39 个城市/县可筛选。 |

## 当前数据快照（2026-12）

- permits_CA.csv：10,601 行 / 39 地区 / 1995–2026，98.8% 带坐标（1,230 原生 + 2,132 复用 + 7,112 Google）
- Google geocoding 已全部完成并缓存（5,872 次请求，~$29），新地址才会产生新费用
- 127 行无坐标 = 源头无地址（117）+ 占位垃圾地址（10），统计计入、地图不画点

## 已知限制

- Hayward 两份 PDF 无描述列、Trinity 是扫描件 → 无法解析（manifest 有记录）
- SLO / Kern 只有年份粒度日期（许可证号推年）；8 行无日期
- 非加州（PA/FL/LA/TX，22,240 行）在 permits_unified.csv 里 held out，扩州时在
  build_permits_CA.py 的 REGION_INFO 里加条目复制成 permits_XX.py 即可
