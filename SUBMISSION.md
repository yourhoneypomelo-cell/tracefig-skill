# 好任务

面向科研论文与工程材料的**实验装置图、工艺/物料流向图、多阶段技术路线图、生物通路机制图、定量数据图表与 SVG 局部原位编辑**（`challenge-9034312d`），要求在纯离线容器环境（`/input` 只读输入 -> `/app/output` 交付）中完成从原始文献到出版级可编辑图稿与完整溯源账本的编译：

- **真实文献与异构输入难点**：准确处理双栏 PDF 阅读顺序、软连字符（`\u00ad`）与断行还原、参考文献后 `STAR★METHODS` / `Online Methods`、高密度 Form-XObject 矢量防卡死、多工作表 `.xlsx`/`.csv`/`.docx`/JATS XML，以及多形态 `output_contract`（`array`、`path` 副文件、JSON Schema `enum` 状态词）。
- **零幻觉与强可验证要求**：所有组件、流向、端口、参数数值与图表数据点严格绑定源文 `[UNIT_ID]` 证据；缺失参数与 `N/R` 保留缺口并记入 `exceptions`，不编造数值或未声明设备内部结构。
- **出版级可编辑输出**：交付分层可编辑 `<name>.svg`（活 `<text>`、`<desc>` 溯源、零 `<polygon>` / `A` 弧 / 渐变）、1 页矢量 `<name>.pdf`、`300 DPI` `<name>.png`（最小字号 `>= 6.0 pt`）、`result.json`、`figure_review.md`、`provenance.csv` 与 `reproduce.py`。

# 好作品

**TraceFig**（`weekly-skill`，Version 0.4.13）是基于 Python 3.8–3.12 标准库核心（Playwright/PyMuPDF/Pillow/matplotlib 自动降级）的离线证据绑定科研绘图编译器：

1. **三动词主干与一跳摘要**：`SKILL.md`（`<= 6.2 KiB`）收敛为 `start -> build -> undo`（`show` 按需调用）；`start` 一次生成 `<= 48 KiB` 优先级分区 `/app/work/tracefig/source_digest.txt`（方法段 `< 4 KiB` 时动态提升导言/正文装置段落，原始表格内联截断 `<= 4 KiB` 并导出 `data/*.csv`），配合双阈值 Form-XObject 矢量保护与 `180 DPI` 论文插图页被动预览。
2. **四模态统一编译引擎**：
   - `generate`：装置图、工艺/物料流、技术路线与 SBGN 生物通路（12 类双编码连线含无向 `physical` 与 `activate`/`inhibit`/`catalyze`/`bind`；`resources/symbols.json` 37 类零 `<polygon>` 矢量图标与源文显式触发的剖面视窗，未声明设备保持中性轮廓；原生 UTF-8 上下标 `CO₂`/`H₂SO₄`/`OD₆₀₀`/`min⁻¹` 与 130 属生物拉丁名斜体；`K3 >= 6.5 pt` 优先的横版布局与真实语义占比紧凑化）。
   - `chart`：直读 `.csv`/`.tsv`/`.xlsx` 或提取表格，原值绘点（`plotted_equals_source=True`），`N/R` 留空不插补，支持纯标准库 SVG 降级。
   - `compose`：原生 `(a)+(b)` 多子图拼接，保留 Matplotlib `<use>` 标记，横版预缩放防竖条塌陷，组合图节点 `in_svg` 命名空间精确核验。
   - `edit-svg`：原子比较交换 `svgop` 编辑，支持 `<g id>` 透明下钻、盒内字号自适应、箭头切线旋转、根级 `<desc>` 溯源、`K1` 未改字节证明与 `*-before-after.png` 对照图。
3. **评审友好交付**：原子发布图稿、`reproduce.py`、`provenance.csv`、`figure_review.md` 及无损去重多行 `result.json`（单一客观 `reviewer_summary` 前置在 `0..4,000 B`，完整保留行内 `elements_provenance`、`stream_register` 与 `connection_ports`），并输出 3 行 `TAIL SUMMARY:`；在 `540 s`（首轮构建 `660 s`）或 `>= 36 req` 触发预算收口，保障完整看图复核与二次精修。

# 好效果

- **硬门禁与加速确定性**：`K1`–`K6` 阻断门禁 + `I1`–`I13` 审计 + 单次 Chromium `DOM_AUDIT` 碰撞检测；布局求解采用 `±30 px` AABB 裁剪与两阶段 Top-K 精确标签排序，显著压缩构建耗时并保持 `I5` 确定性。
- **离线确定性 A/B 缺陷拦截（`public-synthetic-example-only`）**：`selftest --ab` 在 19 项植入缺陷变异上对比仅渲染基线与 TraceFig 完整编译器，实现 `19/19` 拦截 vs `0/19` 基线（含 1 项已公开记录的单句双部件互换已知边界；公开合成样例，非平台评分）。
- **自动化体检与可复现验证**：`preflight` 强制校验 Python 3.8–3.12 语法及 AST 级 PEP-604 联合注解禁用、Harbor 禁用扩展名/符号链接/私密路径/密钥零泄漏、`SKILL.md` Check `#25` 与体积上限、`SUBMISSION.md` 三标题完整及版本号一致。

```bash
python3 /skills/weekly-skill/scripts/tracefig.py preflight /skills/weekly-skill
python3 /skills/weekly-skill/scripts/tracefig.py selftest
python3 /skills/weekly-skill/scripts/tracefig.py selftest --ab
python3 /app/output/reproduce.py
```
