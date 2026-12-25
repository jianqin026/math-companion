# 数学伴 · 人教 A 版高中数学伴学

基于人教 A 版（2019）高中全范围的知识库与题库构建的单页伴学应用，包含课后答疑、按课本浏览知识点、章节闯关、错题重做、学情薄弱点分析、函数图像绘制，以及 KaTeX 公式渲染。

- 知识点：**811 条**，按 5 本课本 → 18 章划分
- 题库：**1576 题**，18 章均 ≥50 题
- 数据来源于 ima 知识库「人教版高中数学资料」「高中数学必刷 5000 题」，本仓库仅保留整理后的 `data/kb.json` 与 `data/quiz.json`，不含教材 OCR 原文

## 方式一：GitHub Pages 静态托管（只读）

1. 仓库 Settings → Pages → Build and deployment → Source 选择 `Deploy from a branch`，分支选 `main`、目录选 `/ (root)`，保存。
2. 访问 `https://<用户名>.github.io/<仓库名>/`。

静态模式下前端会自动从同目录 `data/kb.json`、`data/quiz.json` 加载数据，知识库、闯关、错题、学情、对话、图像全部可用；因为 Pages 不运行后端，题库/知识点的**导入与清空**不可用，追加内容仅保存在当前浏览器 localStorage。

本地想用同样方式预览，在仓库根目录执行 `python -m http.server 8000`，打开 `http://localhost:8000/` 即可。

## 方式二：Python 后端（完整读写）

```bash
python server.py
# 默认监听 0.0.0.0:8765，可用 PORT 环境变量覆盖
# 打开 http://localhost:8765/math-companion.html
```

后端提供 `/api/health`、`/api/kb`、`/api/quiz` 及导入/清空接口；首次启动自动生成 `data/admin_token.txt` 作为写入令牌（该文件已被 `.gitignore` 忽略）。

若部署到支持 Python 的容器平台（Render / Fly.io / Railway 等），启动命令填 `python server.py`，监听 `$PORT` 与 `0.0.0.0` 即可。

## 目录结构

| 路径 | 说明 |
|---|---|
| `index.html` / `math-companion.html` | 单文件原生 JS 前端（两处内容相同） |
| `server.py` | Python 标准库 HTTP 后端 |
| `data/kb.json` | 811 条知识点，按「课本·第N章」分类 |
| `data/quiz.json` | 1576 道题，含 LaTeX 字段 |
| `vendor/` | 本地 KaTeX 样式、脚本与字体 |
| `tools/` | 数据清洗、查重、LaTeX 修复等脚本 |
| `math-companion-config.yaml` | 项目配置说明 |
| `DESIGN.md` | 界面设计规范 |
