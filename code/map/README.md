# 地图流程

原始许可文件放在 `data/raw/permits/<州>/`。从仓库根目录运行：

```bash
.venv/bin/python code/permits/parse_original_files.py
.venv/bin/python code/permits/build_permits_CA.py
# 如确需为新地址调用 Google geocode（会产生费用）：
.venv/bin/python code/permits/geocode_google.py --key=...
.venv/bin/python code/permits/build_permits_CA.py
.venv/bin/python code/map/make_map_demo.py
.venv/bin/python -m http.server 8899 -d output/map/web
```

解析器写入 `output/unified/permits_unified.csv`，并用 `output/cache/parser/` 中的行缓存增量处理。CA build 写入 `output/unified/permit_CA.csv`，坐标缓存与待 geocode 队列在 `output/map/cache/`。地图脚本读取 CA 表并更新 `output/map/web/data.js`。分析图表和元数据写入 `output/analysis/CA/figures/` 与 `output/analysis/CA/metadata/`。

`index.html` 是地图网页源文件；`data.js` 是生成数据。CA 表的无坐标行仍计入统计，但不会显示为地图点。
