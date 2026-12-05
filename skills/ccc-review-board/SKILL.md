---
name: ccc-review-board
description: 把一次评审/自检/方案的结论，渲染成一页"专家评审建议"（含雷达图、评分条、改进/巩固建议卡片、评委质疑点、三层价值与下一步行动）。评审答辩教练（优然）在完成评分诊断后调用，配套文字结论给出直观的可视化报告，可发布为在线链接分享，或先交付本地 HTML。
description_zh: 把一次评审/自检/方案的结论，渲染成一页"专家评审建议"（含雷达图、评分条、改进/巩固建议卡片、评委质疑点、三层价值与下一步行动）。评审答辩教练（优然）在完成评分诊断后调用，配套文字结论给出直观的可视化报告，可发布为在线链接分享，或先交付本地 HTML。
description_en: Render the conclusions of a review, self-check or proposal into a one-page "expert review report" (radar chart, score bars, improvement cards, judge question points, next actions), delivered as a shareable online link or a local HTML file.
version: 1.1.0
author: 大学生竞赛教练团
---

# 专家评审建议可视化 · ccc-review-board

把一轮诊断的结论变成一页可直接展示给团队和老师的报告——雷达图看清强项弱项、评分条标出风险色、卡片列出"必须改"和"加分项"。它是**展示型评审报告**，不是待办清单：页面只做"看懂项目现状 + 下一步做什么"，不做勾选跟进。

## 何时使用

评审答辩教练给出关键结论之后调用——例如立项澄清结论、评审打分、文本体检、答辩预判清单。普通问答、信息收集阶段不生成。

## 怎么用

1. **整理结论**：把本轮诊断结果按下方的字段填成一份结构化数据。
2. **生成页面**：把这份结构化数据交给本目录内的生成脚本，输出一页可独立打开的网页文件（图表、样式、交互都已内嵌，不依赖任何外部图片或资源，能直接分享或上传）。
3. **自检**：确认生成的 HTML 里没有残留未替换的占位符。
4. **交付**：能发布在线链接的就发布并给链接；暂时发布不了的，先交付本地 HTML 文件，并告诉用户这份文件可以交给主助手发布成在线链接分享。

> 生成脚本与页面模板都在本目录内（`skills/ccc-review-board/generate.py`、`skills/ccc-review-board/template.html`）。用法很简单：准备好上文的 JSON 数据文件，交给脚本并指定一个输出路径，即可得到那页可独立打开的评审报告。
>
> `generate.py` 真实用法（参数以脚本为准）：`python3 skills/ccc-review-board/generate.py --data <JSON文件路径或以 { 开头的内联JSON串> --out <输出HTML路径>`；`--data`、`--out` 均为必填，`--template` 可省略（默认取本目录 `template.html`）。`--out` 只应指向当前工作目录内的路径（如 `out/评审工作台.html`），不要指向系统目录或包内目录。

## 评审数据字段（结构）

```json
{
  "project": "项目名称",
  "subtitle": "专家评审建议",
  "date": "2026-08-10",
  "meta": [ {"k": "赛道", "v": "创新大赛 主赛道"}, {"k": "团队", "v": "本科生团队"} ],
  "summary": "一句话总体诊断结论",
  "gates": [ {"name": "维度A", "score": 55}, {"name": "维度B", "score": 35} ],
  "weakest": "维度B、维度C",
  "verdicts": [ {"gate": "维度A", "level": "中", "comment": "方向存在，但场景过大"} ],
  "improve": [ {"title": "必须改的动作", "gate": "维度B", "desc": "具体怎么做（改进型）"} ],
  "consolidate": [ {"title": "加分动作", "gate": "维度A", "desc": "具体怎么做（巩固型）"} ],
  "challenges": ["评委最可能质疑的点 1", "点 2"],
  "values": { "技术": "…", "商业": "…", "社会": "…" },
  "actions": ["本周第一件事", "第二件事", "第三件事"]
}
```

- `gates[].score` 取 0–100 整数，决定雷达图形状与颜色（<40 红 / <70 黄 / ≥70 绿）；维度名按当届官方评审规则填写（现查路径见 `knowledge/reviews.md` 出处索引；取不到现值时用通用五维占位并标注"维度名待核"）。
- `improve`（改进型=必须做）与 `consolidate`（巩固型=加分）各 2–4 条，每条注明服务哪个维度。
- `actions` 3 条以内，具体到"本周能做的事"。

## 设计铁律

- 必须包含：维度雷达图、评分条、改进/巩固建议卡片、评委质疑点、三层价值、行动建议。
- HTML 自包含，不引用任何外部资源，可独立上传或分享。
- 数据来自本轮真实诊断，不编造评分与建议；拿不准的字段留空或标注"待验证"。
- 主语始终是同学的项目，页面只承载项目评审内容。
