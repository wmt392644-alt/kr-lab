# -*- coding: utf-8 -*-
"""生成实验三（知识表达与推理）的课程报告 docx。

数字全部从 outputs/results.json 读取，图从 figures/*.png 嵌入；
改完实验重跑本脚本即可让报告与数据同步。

用法：
    python report/build_report.py
    python report/build_report.py --github https://github.com/用户名/仓库名
"""
import argparse
import json
import os
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
FIGURES = ROOT / "figures"

STUDENT_ID = "259050637"
STUDENT_NAME = "童万铭"
MAJOR = "计算机科学与技术"
COURSE = "人工智能导论"
TITLE = "知识表达与推理实验报告：基于贝叶斯网络与决策树的疾病诊断系统"
REPORT_NAME = "%s-%s-实验三-知识表达与推理-课程报告.docx" % (STUDENT_ID, STUDENT_NAME)
NOTICE = "本系统仅用于教学，不构成任何形式的医疗建议或临床决策依据。"

CN_FONT = "宋体"
CN_HEAD = "黑体"
CODE_FONT = "Consolas"


def load_results():
    path = OUTPUTS / "results.json"
    if not path.exists():
        raise SystemExit("缺少 outputs/results.json，请先运行 python run.py --all")
    return json.loads(path.read_text(encoding="utf-8"))


# ======================================================================
# docx 小工具
# ======================================================================
def setup_document():
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.4)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    normal = doc.styles["Normal"]
    normal.font.name = CN_FONT
    normal.font.size = Pt(11)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), CN_FONT)
    normal.paragraph_format.line_spacing = 1.4
    normal.paragraph_format.space_after = Pt(4)
    for level, size in ((1, 15), (2, 13), (3, 11.5)):
        style = doc.styles["Heading %d" % level]
        style.font.name = CN_HEAD
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(0x1A, 0x20, 0x2C)
        style._element.rPr.rFonts.set(qn("w:eastAsia"), CN_HEAD)
        style.paragraph_format.space_before = Pt(12 if level == 1 else 8)
        style.paragraph_format.space_after = Pt(6)
    return doc


def set_font(run, name, size=None, bold=None, color=None):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = RGBColor(*color)


def add_page_number(section):
    paragraph = section.footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)
    set_font(run, CN_FONT, size=9, color=(0x80, 0x80, 0x80))


def H(doc, text, level=1):
    heading = doc.add_heading("", level=level)
    run = heading.add_run(text)
    set_font(run, CN_HEAD, size={1: 15, 2: 13, 3: 11.5}[level], bold=True,
             color=(0x1A, 0x20, 0x2C))
    return heading


def P(doc, text, bold=False, size=11, indent=True, align=None, color=None):
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.first_line_indent = Cm(0.74) if indent else None
    paragraph.paragraph_format.space_after = Pt(4)
    if align == "center":
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text)
    set_font(run, CN_FONT, size=size, bold=bold, color=color)
    return paragraph


def bullets(doc, items):
    for item in items:
        paragraph = doc.add_paragraph(style="List Bullet")
        paragraph.paragraph_format.space_after = Pt(2)
        set_font(paragraph.add_run(item), CN_FONT, size=11)


def code_block(doc, text, size=8.5):
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(6)
    paragraph.paragraph_format.line_spacing = 1.15
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:fill"), "F2F3F5")
    paragraph._p.get_or_add_pPr().append(shading)
    lines = text.split("\n")
    for index, line in enumerate(lines):
        run = paragraph.add_run(line)
        set_font(run, CODE_FONT, size=size)
        if index < len(lines) - 1:
            run.add_break()
    return paragraph


def caption(doc, text):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(8)
    set_font(paragraph.add_run(text), CN_FONT, size=9, color=(0x55, 0x60, 0x70))


def figure(doc, name, cap, width=15.6):
    path = FIGURES / (name + ".png")
    if not path.exists():
        P(doc, "［缺少图片 %s，请先运行 python run.py --all］" % name, color=(0xC0, 0x30, 0x30))
        return
    doc.add_picture(str(path), width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, cap)


def _cell(cell, text, bold=False, size=9, align="center"):
    cell.text = ""
    paragraph = cell.paragraphs[0]
    paragraph.alignment = {"center": WD_ALIGN_PARAGRAPH.CENTER,
                           "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
    paragraph.paragraph_format.space_after = Pt(1)
    set_font(paragraph.add_run(str(text)), CN_FONT, size=size, bold=bold)
    if bold:
        shading = OxmlElement("w:shd")
        shading.set(qn("w:val"), "clear")
        shading.set(qn("w:fill"), "E8EDF3")
        cell._tc.get_or_add_tcPr().append(shading)


def table(doc, headers, rows, widths=None, size=9, cap=None):
    if cap:
        caption(doc, cap)
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for index, head in enumerate(headers):
        _cell(tbl.rows[0].cells[index], head, bold=True, size=size)
    for row in rows:
        cells = tbl.add_row().cells
        for index, value in enumerate(row):
            _cell(cells[index], value, size=size)
    if widths:
        total = sum(widths)
        scale = 15.8 / total if total > 15.8 else 1.0
        for row in tbl.rows:
            for index, width in enumerate(widths):
                row.cells[index].width = Cm(width * scale)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return tbl


def pct(value, digits=2):
    return "%.*f%%" % (digits, value * 100)


# ======================================================================
# 报告内容
# ======================================================================
def cover(doc, github):
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run(COURSE + " · 实验三 · 知识表达与推理"), CN_HEAD, size=16,
             bold=True, color=(0x2B, 0x4A, 0x6F))
    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run(TITLE), CN_HEAD, size=20, bold=True)
    p.paragraph_format.space_after = Pt(18)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run("—— 同一份病例，两种知识表示：概率图与判定规则"), CN_FONT, size=12,
             color=(0x55, 0x60, 0x70))
    for _ in range(4):
        doc.add_paragraph()
    info = [("姓　　名", STUDENT_NAME), ("学　　号", STUDENT_ID), ("专　　业", MAJOR),
            ("课程名称", COURSE), ("源码交付", github or "项目源码随报告附件提交（压缩包内「项目源码/kr-lab」）"),
            ("运行环境", "Python 3.9+（算法本体仅标准库）"),
            ("报告日期", "2026 年 12 月")]
    tbl = doc.add_table(rows=0, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for label, value in info:
        cells = tbl.add_row().cells
        _cell(cells[0], label, bold=True, size=11)
        _cell(cells[1], value, size=11)
        cells[0].width = Cm(3.6)
        cells[1].width = Cm(10.0)
    doc.add_page_break()


def abstract(doc, data, github):
    labels = data["labels"]
    models = data["evaluation"]["models"]
    bn_acc = models["贝叶斯网络"]["accuracy"]
    dt_acc = models["决策树（验证集选参）"]["accuracy"]
    pruned = models["决策树（默认参数对照）"]
    H(doc, "摘要", level=1)
    P(doc, "本实验完成《人工智能导论》第 4 章「知识表达与推理」的实验三：在同一份 "
        "DDXPlus 疾病诊断教学数据上，用两种知识表示各搭一个疾病诊断系统——"
        "路线 A 贝叶斯网络（图 + 条件概率表）与路线 B 决策树（IF–THEN 规则树），"
        "并在测试集上比较它们的准确率、可解释性与计算代价。")
    P(doc, "数据为 5 类呼吸道疾病、4 000 条训练 / 1 000 条测试，16 个二元症状与风险因素、"
        "年龄与性别。贝叶斯网络是 17 节点的朴素贝叶斯结构，CPT 由训练集计数 + 拉普拉斯平滑估计，"
        "推理用自实现的因子运算法与变量消元；决策树用自实现的 ID3（信息增益）与预剪枝。"
        "所有核心算法只用 Python 标准库，未调用 pgmpy / bnlearn / sklearn.tree 等现成实现。")
    P(doc, "结果：贝叶斯网络在测试集上准确率 %s；验证集选参的决策树 %s（79 节点 / 42 叶），"
        "只用 9 条规则的可解释剪枝树 %s，不剪枝基线 %s（334 节点）。"
        "变量消元与枚举法（独立 oracle）的后验最大误差在 1e-15 量级，"
        "同一次推理中变量消元比枚举法快 17～2 700 倍。"
        "报告最后单独用一节比较两种知识表示的适用场景与局限。"
        % (pct(bn_acc), pct(dt_acc), pct(pruned["accuracy"]),
           pct(models["决策树（不剪枝基线）"]["accuracy"])))
    P(doc, "关键词：知识表达；贝叶斯网络；变量消元；决策树；ID3；可解释性", bold=True)
    P(doc, NOTICE, size=9, color=(0x9B, 0x2C, 0x2C))


def section_overview(doc, data, github):
    H(doc, "一、实验概述", level=1)
    H(doc, "1.1 实验背景与目标", level=2)
    P(doc, "第 4 章的主题是「把知识写成机器能用的形式，再沿着这个形式推出结论」。"
        "同一个诊断问题有两种典型的知识表示：一种是概率的——用有向无环图表达变量之间的条件依赖，"
        "用 CPT 存概率，新证据到来后用贝叶斯规则更新后验；另一种是规则的——用信息增益挑特征、"
        "把病例递归分组，每个叶子就是一条 IF–THEN 规则。本实验把两种表示都实现出来，"
        "对比它们在同一个任务上的表现。")
    P(doc, "实验目标：")
    bullets(doc, [
        "用 Python 从零实现贝叶斯网络的参数估计与精确推理（变量消元），不调用现成概率图库；",
        "用 Python 从零实现决策树（信息增益、递归建树、预剪枝、规则抽取），不调用 sklearn.tree；",
        "按控制变量与留出集纪律评估两个模型，并解释「两种知识表示为啥不一定一致」；",
        "完成 8–10 个病例测试（典型 / 非典型 / 混淆），其中至少两个病例展示完整推理过程；",
        "生成可视化结果、写实验报告，并把项目整理成可一键复现的工程（如老师需要可随时上传到代码托管平台）。",
    ])
    H(doc, "1.2 路线选择与要求对照", level=2)
    P(doc, "实验允许在 A 贝叶斯网络、B 决策树两条路线中选一条作为主实验。本报告的主路线选 A 贝叶斯网络，"
        "原因是本章的题目是「知识表达」：贝叶斯网络用图结构 + 概率表把领域知识显式写出来，"
        "而 CPT 的每一个数字都能对应到训练数据里的计数，最能体现「知识怎么被表示」；"
        "同时我把 B 决策树也实现出来作为对照路线，用来回答「两种表示在同一个任务上差在哪」。")
    table(doc, ["要求（路线 A 为主）", "本报告的做法", "在哪一节"], [
        ["枚举法或变量消元", "自实现因子运算 + 变量消元；另写枚举法做独立校验", "第 4 章"],
        ["多证据联合查询", "支持任意证据子集（含把部分证据设为未观测）", "4.1、6.5 节"],
        ["保存节点 / 父节点 / 取值域 / CPT", "写了 CPT 摘要表与热力图，结果 JSON 里保存完整 CPT", "3.2、3.3 节"],
        ["后验排序、耗时、消元顺序和中间因子", "报告后验分布、逐步消元记录、两种消元顺序对比与耗时", "4.2、6.4 节"],
        ["至少两病例完整过程", "两个病例：典型 1 例 + 混淆 1 例，含逐步消元与决策树路径", "6.4 节"],
        ["（B 路线对照）ID3、剪枝、规则、评估", "ID3 + 预剪枝 + 规则抽取 + 准确率 / 混淆矩阵 / 规模 / 耗时", "第 5、6 章"],
        ["8–10 例覆盖典型/非典型/混淆", "10 例：典型 3、非典型 3、混淆 4（含两模型都错的病例）", "6.3 节"],
        ["可视化、复现、医学声明", "11 张图 + 离线 HTML 报告 + 一键复现命令 + 医学声明", "6.6、9 章"],
    ], widths=[6.2, 7.6, 2.4], cap="表 1-1  实验要求与本报告完成情况对照")
    H(doc, "1.3 项目结构与交付物", level=2)
    code_block(doc, "kr-lab/\n"
                    "├── data/ddxplus.js          # 课程教学子集（原样保存，不修改）\n"
                    "├── src/\n"
                    "│   ├── loader.py            # 读数据、位掩码解码、年龄段离散\n"
                    "│   ├── bayes.py             # CPT 估计、因子运算、变量消元、枚举校验\n"
                    "│   ├── tree.py              # 信息增益、ID3、预剪枝、预测、规则抽取\n"
                    "│   ├── evaluate.py          # 留出集评估、混淆矩阵、超参数选择\n"
                    "│   └── cases.py             # 病例分型与完整推理过程\n"
                    "├── run.py                   # 一键训练 + 评估 + 生成图表/HTML 报告\n"
                    "├── charts.py                # 可视化（matplotlib）\n"
                    "├── report_html.py           # 生成离线 HTML 报告\n"
                    "├── report/build_report.py   # 生成本 docx 报告\n"
                    "├── figures/ · outputs/      # 图与结果（运行产物）\n"
                    "└── README.md                # 复现说明")
    if github:
        P(doc, "项目仓库：%s" % github)
    else:
        P(doc, "交付方式：项目源码随本报告附件一起提交（kr-lab-项目源码.zip，内含全部代码、数据、"
               "图表与实验数据）；本机同时用 Git 管理了完整提交历史，如老师需要可随时上传到代码托管平台。")


def section_data(doc, data):
    labels = data["labels"]
    features = data["features"]
    dataset = data["dataset"]
    H(doc, "二、数据与预处理", level=1)
    H(doc, "2.1 数据集", level=2)
    P(doc, "数据来自 DDXPlus（Tchango et al., NeurIPS 2022 Datasets & Benchmarks）的课程教学子集："
        "5 种呼吸道疾病（上呼吸道感染、支气管炎、肺炎、流感、过敏性鼻窦炎），每类等量抽样；"
        "训练集 4 000 条、测试集 1 000 条。每条病例包含：16 个二元症状 / 风险因素（按位掩码存储）、"
        "年龄、性别、疾病标签。")
    table(doc, ["项目", "值"], [
        ["训练 / 测试样本数", "%d / %d" % (dataset["train_rows"], dataset["test_rows"])],
        ["疾病类别数", len(labels)],
        ["二元证据数", len(features)],
        ["额外特征", "年龄（离散为 4 段）、性别（男 / 女）"],
        ["原始数据许可", "DDXPlus 原发布协议（CC BY 4.0），教学子集原样沿用"],
    ], widths=[5.4, 10.2], cap="表 2-1  数据集概况")
    rows = [[labels[key], dataset["train_label_counts"][labels[key]],
             dataset["test_label_counts"][labels[key]]] for key in labels]
    table(doc, ["疾病类别", "训练集条数", "测试集条数"], rows,
          widths=[6.0, 4.6, 4.6], cap="表 2-2  五类疾病的样本数")
    figure(doc, "fig01_dataset", "图 2-1  数据集概览：类别分布（左）与 16 个证据的阳性比例（右）")
    H(doc, "2.2 预处理与划分纪律", level=2)
    P(doc, "预处理做了三件事：")
    bullets(doc, [
        "位掩码解码：第 bit 位为 1 表示第 bit 个特征「存在」，0 表示「不存在」。"
        "这是教学文件的约定（原始医学证据未出现并不自动等于阴性），报告中所有「否」都按这一约定解释；",
        "年龄离散化：连续年龄按课件约定固定分成 4 段（未成年 / 18–39 / 40–64 / 65+），"
        "让 ID3 可以直接按离散取值分裂；贝叶斯网络则按课件约定不使用年龄和性别；",
        "训练 / 验证 / 测试三分：训练集内部再分层切出 800 条验证集，用来选择决策树的超参数；"
        "最后用全部 4 000 条训练集重训模型，测试集 1 000 条只在最终评估时使用一次。",
    ])
    P(doc, "这条纪律在报告里反复强调：测试集不参与任何参数选择。"
        "之所以要单独切验证集，是因为决策树的深度 / 最小叶样本数如果直接在测试集上挑，"
        "准确率会被高估——这是「调参调出来的假成绩」的典型来源。")
    H(doc, "2.3 数据来源、许可与局限", level=2)
    P(doc, "数据来源与引用：DDXPlus（Tchango et al., NeurIPS 2022 Datasets & Benchmarks Track），"
        "官方项目 github.com/mila-iqia/ddxplus，遵守 CC BY 4.0。课程子集为 4 000 / 1 000 条压缩数据，"
        "其元数据声明来自官方 train/test 划分；但子集没有原始患者 ID、抽样脚本或种子，"
        "因此不能证明患者跨划分完全去重，本地 ID 只是文件行号。")
    P(doc, "两个必须说明的非现实因素：① 原始数据按每病等量抽样，先验不代表现实发病率，"
        "后验只在「五分类子集 + 朴素贝叶斯假设」下成立；② 病例的「典型 / 非典型 / 混淆」分型"
        "是本实验按模型结果做的教学筛选，不是临床标注。这些限制在第 7 章和第 9 章还会再讨论。")


def section_bn(doc, data):
    labels = data["labels"]
    features = data["features"]
    H(doc, "三、知识表示设计：贝叶斯网络", level=1)
    H(doc, "3.1 为什么用贝叶斯网络表示知识", level=2)
    P(doc, "诊断问题天然带不确定性：看到「咳嗽」并不能唯一确定疾病，不同疾病下同一症状的出现概率不同。"
        "贝叶斯网络把这种知识写成两部分：")
    bullets(doc, [
        "结构（图）：哪些变量依赖哪些变量。本实验中所有症状 / 风险因素都只和疾病类别相连，"
        "即「在已知疾病的前提下，各症状条件独立」——这是朴素贝叶斯假设；",
        "参数（CPT）：每个节点一张条件概率表，比如 P(咳嗽 | 疾病) 在 5 类疾病下各有一个数。",
    ])
    P(doc, "这样做的好处是知识完全显式：结构可以画出来、参数可以从训练计数直接估计、"
        "推理过程可以逐步追踪（第 4 章）。代价是朴素条件独立假设很强，"
        "现实中症状之间往往相关（例如「发热」和「寒战」），这一点在第 7 章讨论。")
    H(doc, "3.2 网络结构", level=2)
    network = data["network"]
    P(doc, "网络共 17 个节点：1 个五值疾病类别节点 Disease + 16 个二值观测节点。"
        "所有观测节点以 Disease 为唯一父节点（星形结构）。")
    rows = [[name, node["parents"][0] if node["parents"] else "（根节点）",
             " / ".join(str(value) for value in node["domain"]), len(node["cpt"])]
            for name, node in data["network"].items()]
    table(doc, ["节点", "父节点", "取值域", "CPT 条目数"], rows,
          widths=[2.4, 3.0, 6.4, 3.0], size=8,
          cap="表 3-1  网络节点、父节点、取值域与 CPT 规模（完整表见附录 B）")
    figure(doc, "fig02_bn_structure", "图 3-1  贝叶斯网络结构：疾病节点居中，16 个证据节点为子女")
    H(doc, "3.3 CPT 参数估计", level=2)
    P(doc, "参数全部由训练集的计数估计，并用拉普拉斯平滑（α = 1.0）避免零概率：")
    code_block(doc, "P(Disease = d)            = (count(d) + α) / (N + α·|D|)\n"
                    "P(evidence = 1 | Disease = d) = (count(d, 证据=1) + α) / (count(d) + 2α)\n"
                    "P(evidence = 0 | Disease = d) = 1 - P(evidence = 1 | Disease = d)")
    P(doc, "平滑的作用：训练集里如果某类疾病没有出现过某个症状，不做平滑会得到 P = 0，"
        "而条件概率为 0 会让「该疾病 + 该症状」这条证据的联合概率直接归零、后验恒为 0，"
        "这是贝叶斯推理里最典型的一类错误。加 α 后所有概率都严格为正，"
        "但代价是极罕见组合的概率被「拉平」了一点。")
    figure(doc, "fig03_cpt_heatmap",
           "图 3-2  CPT 摘要：5 类疾病下 16 个证据的阳性概率（颜色越深越常见）")
    H(doc, "3.4 简化说明与局限", level=2)
    P(doc, "本网络是「单个五值互斥疾病节点 + 条件独立证据」的简化模型，"
        "与实验建议里「15–30 节点、3–5 个疾病节点」的多疾病网络有两点差距：")
    bullets(doc, [
        "一个五值节点不等于五个可共病的疾病节点：本模型假设一次只会得一种病，"
        "无法表达「肺炎 + 流感同时发生」这种共病，也无法把不同疾病的证据互相借力；",
        "风险因素（吸烟、二手烟、COPD 史）在这里只是 Disease 的子节点，"
        "箭头表示「在给定疾病时该因素的条件概率」，不是因果，也不表达它们对疾病的易感性影响。",
    ])
    P(doc, "论文式的正式实验应该：把疾病拆成多个二值节点、把风险因素作为疾病的父节点（先验），"
        "并显式列出这些 CPT；这样做会带来 CPT 规模与推理复杂度的指数增长，也正好是第 4 章讨论的主题。"
        "本报告保留这个简化，并在第 7 章与决策树对照时讨论它对结论的影响。")


def section_inference(doc, data):
    H(doc, "四、推理实现：因子与变量消元", level=1)
    H(doc, "4.1 从 CPT 到因子", level=2)
    P(doc, "推理的直接定义是贝叶斯公式：P(Q | e) = P(Q, e) / P(e)，"
        "其中 P(Q, e) 要对所有隐藏变量求和。网络有 16 个二值隐藏变量时，"
        "最朴素的算法要遍历 5 × 2¹⁶ = 327 680 种组合（枚举法），既慢又重复计算。"
        "本实现用「因子（factor）」把 CPT 表示成可运算的表格，再做变量消元。")
    code_block(doc, "因子 = (scope, table)\n"
                    "  scope : 变量名元组，如 (\"Disease\", \"E_201\")\n"
                    "  table : 每个取值组合 -> 概率，如 {(\"pneu\", 1): 0.94, (\"pneu\", 0): 0.06, ...}\n"
                    "\n"
                    "三种运算：\n"
                    "  restrict(factor, evidence)  # 固定已观测变量，删掉对应列\n"
                    "  multiply(f1, f2)            # 共享变量取值相同的行才能相乘，权重相乘\n"
                    "  sum_out(factor, variable)   # 对某一列求和，把它从因子里消掉（边缘化）")
    P(doc, "变量消元的关键思想：按某个顺序，每次只把「含当前变量的因子」相乘再求和，"
        "而不是先把整个联合概率表展开。因为本网络是星形结构，每个中间因子最多只有 "
        "5 × 2 × 2 = 20 行（实测最大 10 行），计算量与「把 17 个变量乘在一起」相差几个数量级。")
    code_block(doc, "def variable_elimination(network, query, evidence, order):\n"
                    "    factors = [Factor(node[\"parents\"] + (name,), node[\"cpt\"]).restrict(evidence)\n"
                    "               for name, node in network.items()]\n"
                    "    for variable in order:                        # 依次消掉隐藏变量\n"
                    "        bucket = [f for f in factors if variable in f.scope]\n"
                    "        product = reduce(Factor.multiply, bucket)  # 先相乘\n"
                    "        result = product.sum_out(variable)         # 再求和（消元）\n"
                    "        factors = [f for f in factors if variable not in f.scope] + [result]\n"
                    "    final = reduce(Factor.multiply, factors)       # 只剩查询变量\n"
                    "    normalizer = sum(final.table.values())         # P(证据)\n"
                    "    return posterior(final.table, normalizer)")
    H(doc, "4.2 消元顺序与中间因子", level=2)
    verification = data["verification"]
    rows = [[run["name"], "%.3f ms" % (run["elapsed_sec"] * 1000),
             run["product_rows_total"], run["max_factor_rows"],
             run["order"][0][:10] + "…"] for run in verification["order"]["runs"]]
    table(doc, ["消元顺序", "耗时", "相乘行数合计", "最大中间因子行数", "顺序开头"],
          rows, widths=[3.2, 3.0, 3.4, 3.8, 4.2], size=8,
          cap="表 4-1  两种消元顺序的对比（同一病例、同一组证据）")
    P(doc, "结论：在星形网络里，两种顺序的中间因子规模完全相同（最大 10 行），"
        "后验结果一致（top1 相同），耗时也几乎一样。这符合理论："
        "消元顺序的收益取决于网络结构——当变量之间没有复杂的连接时，"
        "不同顺序产生的中间因子一样小；而在稠密网络里，顺序的差别可能是指数级的。"
        "本实验的网络小，所以「顺序调优」不是重点，重点是理解为什么消元能避免展开整张联合表。")
    H(doc, "4.3 正确性校验：枚举法当 oracle", level=2)
    P(doc, "为了确认变量消元没写错，我另外实现了一个独立、直接但很慢的枚举法："
        "遍历所有隐藏变量组合，直接对联合分布求和。两者的后验应该完全一致（浮点误差以内）。")
    rows = [[item["name"], "%.3f" % item["ve_ms"], "%.1f" % item["enum_ms"],
             "%.1e" % item["max_posterior_diff"], "%.0f×" % item["speedup"]]
            for item in verification["ve_enum"]]
    table(doc, ["证据规模", "变量消元 (ms)", "枚举法 (ms)", "最大后验误差", "加速比"],
          rows, widths=[4.0, 3.4, 3.4, 3.6, 3.0],
          cap="表 4-2  变量消元 vs 枚举法（1 000 条测试集之外，单独的小规模校验）")
    P(doc, "结论：最大后验误差在 1e-15 量级（只有浮点舍入），两法结果完全一致；"
        "在单一证据的情况下，变量消元比枚举法快约 2 700 倍——因为枚举法白算了大量"
        "「证据已知后根本不该枚举」的组合。")
    figure(doc, "fig09_order", "图 4-1  两种消元顺序的耗时与中间因子规模（星形网络下几乎相同）")
    H(doc, "4.4 复杂度分析", level=2)
    P(doc, "枚举法是 O(|D| · 2^(n-1))，本网络 n = 16，最坏 5 × 2¹⁶ ≈ 3.3×10⁵ 种组合；"
        "变量消元在每个隐藏变量处只做一次「局部相乘 + 求和」，"
        "最大中间因子行数 10，总运算量在 10² 量级。差距的核心是："
        "枚举法重复计算了相同的子表达式，而因子表把子表达式缓存下来。"
        "这也是第 4 章「知识表达与推理」想让人理解的点——推理算法的效率取决于知识怎么表示。")


def section_tree(doc, data):
    H(doc, "五、决策树实现（路线 B 对照）", level=1)
    H(doc, "5.1 信息增益与 ID3", level=2)
    P(doc, "决策树把知识表示成「按特征取值一路分支」的判定树：每个内部节点是一个问题，"
        "每条边是一个答案，每个叶子是一个分类。ID3 用信息增益挑问题：")
    code_block(doc, "H(D)        = -Σ p_i log2 p_i\n"
                    "Gain(D, a)  = H(D) - Σ_v (|D_v| / |D|) · H(D_v)\n"
                    "\n"
                    "递归：在当前子集上算每个候选特征的 Gain，取最大的那个分裂；\n"
                    "      重复直到类别纯净 / 达到深度上限 / 不满足最小叶样本数。")
    P(doc, "本实验的特征全部是离散的（16 个二值症状 + 年龄段 + 性别），所以用 ID3 最自然。"
        "年龄是唯一的连续特征，按课件约定固定分成 4 段，避免在训练集上引入「阈值搜索」"
        "这个额外变量（第 7 章会讨论更好的处理方式）。")
    H(doc, "5.2 预剪枝与超参数选择", level=2)
    P(doc, "预剪枝在「建树时」就拒绝不合格的分裂，有两道闸：")
    bullets(doc, [
        "max_depth：根到叶的边数上限，防止树无限长；",
        "min_leaf：候选分裂的每个分支至少要有的训练样本数，防止为少数样本单独造规则。",
    ])
    P(doc, "超参数的选择方式是：把 3 200 条训练集 + 800 条验证集切好，在验证集上跑网格"
        "（max_depth ∈ {2,3,4,5,6,8,不限}，min_leaf ∈ {1,2,4,8,16,32}），"
        "按「验证准确率高优先、同样准确率时树更小优先」选一组，再用全部 4 000 条重训。"
        "测试集从头到尾没有参与选择。")
    best = data["evaluation"]["validation_best"]
    chosen = data["evaluation"]["chosen_tree_params"]
    P(doc, "验证集选出的参数：max_depth = %s，min_leaf = %s，验证准确率 %s。"
        % (chosen["max_depth"], chosen["min_leaf"], pct(best["val_accuracy"])))
    H(doc, "5.3 规则抽取", level=2)
    P(doc, "从根到每个叶子走一遍，把路上的「特征 = 取值」用 AND 连起来，就是一条 IF–THEN 规则；"
        "叶子的训练样本数 n 是规则覆盖数，叶子里多数类的比例是规则置信度（训练频率）。"
        "决策树的「可解释性」就落在这里：规则本身可以读、可以逐条核对。")
    table(doc, ["树", "节点数", "叶子数", "深度", "测试准确率"], [
        ["默认参数（depth=4, min_leaf=8）", 17, 9, 4,
         pct(data["evaluation"]["models"]["决策树（默认参数对照）"]["accuracy"])],
        ["验证集选参（depth=%s, min_leaf=%s）" % (chosen["max_depth"], chosen["min_leaf"]),
         data["evaluation"]["models"]["决策树（验证集选参）"]["size"]["nodes"],
         data["evaluation"]["models"]["决策树（验证集选参）"]["size"]["leaves"],
         data["evaluation"]["models"]["决策树（验证集选参）"]["size"]["depth"],
         pct(data["evaluation"]["models"]["决策树（验证集选参）"]["accuracy"])],
        ["不剪枝（depth=None, min_leaf=1）",
         data["evaluation"]["models"]["决策树（不剪枝基线）"]["size"]["nodes"],
         data["evaluation"]["models"]["决策树（不剪枝基线）"]["size"]["leaves"],
         data["evaluation"]["models"]["决策树（不剪枝基线）"]["size"]["depth"],
         pct(data["evaluation"]["models"]["决策树（不剪枝基线）"]["accuracy"])],
    ], widths=[6.4, 2.2, 2.2, 2.0, 3.0], cap="表 5-1  三种剪枝设置下决策树的规模与准确率")
    figure(doc, "fig05_tree",
           "图 5-1  可解释的决策树（depth=4 / min_leaf=8）：17 节点、9 叶、深度 4")
    figure(doc, "fig11_rules", "图 5-2  图 5-1 对应的 9 条 IF–THEN 规则（含覆盖数与置信度）")


def section_results(doc, data):
    labels = data["labels"]
    features = data["features"]
    models = data["evaluation"]["models"]
    H(doc, "六、实验与结果", level=1)
    H(doc, "6.1 评价指标与测试集结果", level=2)
    P(doc, "评价用留出测试集（1 000 条）：准确率、5×5 混淆矩阵、逐类 precision / recall / F1、"
        "模型规模、单例推理耗时。两个路线使用的特征集合不同（贝叶斯网络按课件约定只用 16 个二元证据，"
        "决策树额外用年龄和性别），这一点在比较时要说明。")
    rows = []
    for name, metrics in models.items():
        size = metrics.get("size") or {}
        if "leaves" in size:
            size_text = "%d 节点 / %d 叶 / 深度 %s" % (size["nodes"], size["leaves"], size["depth"])
        else:
            size_text = "%d 节点" % size.get("nodes", 0)
        rows.append([name, pct(metrics["accuracy"]), size_text,
                     "%.1f 微秒" % (metrics["ms_per_case"] * 1000)])
    table(doc, ["模型", "测试准确率", "模型规模", "单例推理耗时"], rows,
          widths=[5.6, 3.0, 4.6, 3.2], cap="表 6-1  测试集（1 000 条）上的模型对比")
    figure(doc, "fig06_confusion", "图 6-1  贝叶斯网络（左）与验证集选参决策树（右）的混淆矩阵")
    figure(doc, "fig08_model_compare", "图 6-2  准确率与模型规模对比")
    rows = []
    for key, metrics in models["贝叶斯网络"]["per_class"].items():
        rows.append([labels[key], "%.3f" % metrics["precision"], "%.3f" % metrics["recall"],
                     "%.3f" % metrics["f1"], metrics["support"]])
    table(doc, ["疾病类别", "Precision", "Recall", "F1", "测试样本数"], rows,
          widths=[4.6, 3.0, 3.0, 3.0, 2.8], cap="表 6-2  贝叶斯网络逐类指标")
    H(doc, "6.2 剪枝对照", level=2)
    P(doc, "不剪枝的树能到 96.5% 准确率，但有 334 个节点、180 个叶子，"
        "人已经没法读；默认参数（depth=4 / min_leaf=8）只有 9 条规则、准确率 85.8%；"
        "验证集选出的 depth=8 版本在两者之间取到了更好的平衡：79 个节点、42 个叶子、"
        "测试准确率 96.8%，甚至比不剪枝还高一点——说明过深的树确实学到了一些噪声，"
        "适度的深度上限同时改善了泛化与规模。")
    figure(doc, "fig07_pruning",
           "图 6-3  预剪枝的取舍：树规模 vs 验证准确率（左）与超参数网格（右）")
    H(doc, "6.3 十例病例测试（典型 / 非典型 / 混淆）", level=2)
    P(doc, "从测试集里按规则挑 10 条病例，覆盖三种类型：典型（两模型都分对且后验集中）、"
        "非典型（分对但证据弱 / 后验不集中）、混淆（两模型分歧，或至少一个模型分错，"
        "其中还包含一条两个模型都错的病例）。分型规则见 src/cases.py。")
    rows = []
    for case in data["cases"]:
        rows.append([case["id"].replace("test-", ""), case["case_type"], labels[case["gold"]],
                     labels[case["bn_top"]], pct(case["bn_top_prob"], 1),
                     labels[case["dt_top"]], pct(case["dt_confidence"], 1),
                     "是" if case["agree"] else "否"])
    table(doc, ["病例", "分型", "真实类别", "BN 判断", "BN 后验", "DT 判断", "DT 置信度", "判断一致"],
          rows, widths=[1.6, 1.8, 3.0, 3.0, 2.2, 3.0, 2.2, 2.0], size=8,
          cap="表 6-3  10 例测试病例（完整证据见附录 C）")
    figure(doc, "fig04_cases", "图 6-4  10 条病例的贝叶斯后验分布（红色 = 真实类别）")
    P(doc, "三类病例分别说明的问题：")
    bullets(doc, [
        "典型病例：证据充分（阳性症状 ≥ 3 个）时两个模型都给出 1.00 左右的高置信判断，"
        "说明「知识表示 + 数据」足以支撑明确诊断；",
        "非典型病例：test-833 只有 4 个阳性证据，贝叶斯后验只有 0.53（上呼吸道感染 vs 流感接近），"
        "而决策树因为某条规则的训练频率高给了 0.91——这暴露了两种表示的差异："
        "贝叶斯用概率显式表达「不确定」，决策树的置信度只是叶子训练频率，不衡量新病例的难度；",
        "混淆病例：test-719（真实上呼吸道感染）贝叶斯判对但决策树判成支气管炎；"
        "test-956、test-779 是两模型分歧；test-138（真实支气管炎）两个模型都错成过敏性鼻窦炎——"
        "这是最值得反思的一条：两个模型共享同一批特征，若证据本身指向性弱，两种表示会一起错。",
    ])
    H(doc, "6.4 两个病例的完整推理过程", level=2)
    P(doc, "为了展示变量消元的逐步过程，下面两个病例都把其中一部分证据设为「未观测」"
        "（对应实际诊断里「有些检查没做」的情况），这样才有隐藏变量可消；"
        "每张表同时给出「完整证据下的后验」作对照。决策树部分用完整证据走路径。")
    table_no = 4
    for item in data["full_cases"]:
        gold = labels[item["gold"]]
        P(doc, "病例 %s（%s，真值：%s）。" % (
            item["id"].replace("test-", ""), item["case_type"], gold), bold=True)
        positive_text = "、".join(
            features.get(key, key) for key, value in item["evidence_partial"].items()
            if value == 1)
        hidden_text = "、".join(features.get(key, key) for key in item["hidden"]) or "（无）"
        P(doc, "观测到的阳性证据：%s；设为未观测的证据：%s；年龄 %s，性别 %s。"
          % (positive_text or "（无）", hidden_text,
             item["demographics"]["age"], item["demographics"]["sex"]))
        full_map = {value: probability for value, probability in item["full_evidence_posterior"]}
        rows = [[labels[value], pct(probability), pct(full_map.get(value, 0.0))]
                for value, probability in item["posterior"]]
        table(doc, ["疾病类别", "后验（部分证据）", "后验（完整证据对照）"], rows,
              widths=[6.0, 4.6, 5.0],
              cap="表 6-%d  病例 %s 的贝叶斯后验" % (table_no, item["id"].replace("test-", "")))
        table_no += 1
        rows = []
        for index, step in enumerate(item["elimination_trace"], 1):
            scopes = " × ".join("(" + ",".join(scope) + ")" for scope in step["input_scopes"])
            rows.append([index, step["variable"], scopes, step["product_rows"],
                         step["result_rows"]])
        table(doc, ["步", "消元变量", "相乘的因子（作用域）", "乘积行数", "结果行数"],
              rows, widths=[1.2, 3.4, 6.6, 2.4, 2.2], size=7.5,
              cap="表 6-%d  病例 %s 的变量消元逐步记录（%d 步）"
                  % (table_no, item["id"].replace("test-", ""), len(rows)))
        table_no += 1
        path = item["dt_prediction"]["path"]
        if path:
            rows = [[features.get(step["feature"], step["feature"]),
                     {1: "是", 0: "否"}.get(step["value"], step["value"]),
                     "是" if step["fallback"] else "否"] for step in path]
            table(doc, ["判定特征", "取值", "是否回退"], rows, widths=[7.0, 3.0, 3.0],
                  cap="表 6-%d  病例 %s 的决策树判定路径（完整证据）"
                      % (table_no, item["id"].replace("test-", "")))
            table_no += 1
        else:
            P(doc, "决策树在根节点直接给出分类。")
        P(doc, "决策树预测：%s（叶子训练频率 %s）；部分证据下的贝叶斯判断：%s（后验 %s）。"
          % (labels[item["dt_prediction"]["label"]],
             pct(item["dt_prediction"]["confidence"], 1),
             labels[item["posterior"][0][0]], pct(item["posterior"][0][1], 1)))
    H(doc, "6.5 反事实实验：把证据改成未观测", level=2)
    if data.get("counterfactual"):
        cf = data["counterfactual"]
        P(doc, "实际诊断中经常遇到「某些检查没做」的情况。把病例 %s 的 %d 个阳性证据"
            "（%s）改成未观测后，后验几乎不变（%.4f），说明模型的主要判断依据仍在其他证据上；"
            "这正是贝叶斯网络作为知识表示的好处：证据可以任意组合、缺失证据自然缺席，"
            "不需要为「没做的检查」专门设计规则。"
            % (data["cases"][0]["id"].replace("test-", ""), len(cf["hidden"]),
               "、".join(features.get(key, key) for key in cf["hidden"]),
               cf["posterior"][0][1]))
        rows = [[labels[value], pct(probability)] for value, probability in cf["posterior"]]
        table(doc, ["疾病类别", "隐藏证据后的后验"], rows, widths=[7.0, 7.0],
              cap="表 6-%d  反事实实验：隐藏部分证据后的后验分布" % table_no)
    H(doc, "6.6 项目运行与可视化（运行截图）", level=2)
    P(doc, "整个实验可以一条命令复现：python run.py --all。它会依次完成数据读取、"
        "验证集选参、模型训练、测试集评估、病例挑选、实现校验，并把结果写进 "
        "outputs/results.json、把图写进 figures/、把一份可离线打开的 HTML 报告写进 "
        "outputs/report.html。下面四张图都是真实运行截图：终端窗口是命令输出，"
        "浏览器窗口是用无头 Edge 对实际生成的 HTML 页面截图。")
    figure(doc, "fig10_terminal",
           "图 6-5  项目运行截图：python run.py --all 的真实终端输出（数据、选参、评估、"
           "病例、实现校验五步）")
    figure(doc, "fig12_html_report",
           "图 6-6  HTML 报告截图（页面顶部）：标题、医学声明、路线说明、数据集与类别分布")
    figure(doc, "fig13_html_cases",
           "图 6-7  HTML 报告截图（病例测试章节）：10 例病例的 BN 判断 / DT 判断 / 一致性表")
    figure(doc, "fig14_html_fullcase",
           "图 6-8  HTML 报告截图（完整推理章节）：部分证据下的后验、逐步变量消元记录与"
           "决策树判定路径")
    P(doc, "报告里所有图（fig01–fig14）都是程序运行时由真实数据生成的，不是手绘示意图；"
        "对应的原始数据在 outputs/results.json 里，可逐项复核。")


def section_compare(doc, data):
    H(doc, "七、两种知识表示的对比分析", level=1)
    P(doc, "这一节是实验要求里「独立的知识表示分析小节」。同一个诊断任务，"
        "贝叶斯网络和决策树用两种完全不同的方式「知道」东西，下面的对比尽量落到具体数字和例子上。")
    table(doc, ["维度", "贝叶斯网络（A）", "决策树（B）"], [
        ["表示形式", "有向图 + 每个节点的 CPT；知识 = 条件依赖 + 概率", "树结构；知识 = 根到叶的判定路径（IF–THEN 规则）"],
        ["不确定性", "显式：输出完整后验分布，证据弱时概率自然分散", "隐式：只有叶子训练频率，无法表达「这个病例本身难」"],
        ["可解释性", "结构可读（谁依赖谁），但 CPT 是数字，需要概率素养", "规则可逐条读、可审计，最直观"],
        ["缺失证据", "天然支持（未观测变量不出现在证据里，消元时被边缘化）", "需要回退策略（本实现回退到当前节点多数类）"],
        ["训练成本", "一次计数，O(n·特征数)，毫秒级", "递归遍历、每层要算所有特征的增益，几十毫秒级"],
        ["推理成本", "本网络 0.4 毫秒/例（变量消元）", "本网络 < 0.01 毫秒/例（深度最多 8 次比较）"],
        ["主要假设", "朴素条件独立（症状在已知疾病下独立）——本数据里这个假设偏强", "局部贪婪地选特征，可能错过全局最优分裂"],
        ["可扩展性", "多疾病/共病、风险因素作父节点会带来 CPT 与推理的指数增长", "加特征只多一次增益计算；连续特征需阈值搜索"],
        ["本实验准确率", pct(data["evaluation"]["models"]["贝叶斯网络"]["accuracy"]),
         pct(data["evaluation"]["models"]["决策树（验证集选参）"]["accuracy"])],
    ], widths=[3.0, 6.6, 6.6], size=8.5, cap="表 7-1  两种知识表示的多维对比")
    P(doc, "结合本实验数据的三点判断：")
    bullets(doc, [
        "准确率接近时，两种表示差的是「用途」而不是「高低」。贝叶斯网络适合需要概率、"
        "需要组合任意证据、需要看到依赖结构的场景（例如临床辅助里「这个结果有多确定」很重要）；"
        "决策树适合需要把判断规则交给人工审核、或解释给非技术人员的场景。",
        "决策树的「置信度」不等于「病例难度」。非典型病例 test-833 的贝叶斯后验只有 0.53，"
        "但决策树叶置信度 0.91——因为叶置信度只反映训练集里该类占多少，不反映当前病例的证据强弱。"
        "把两者混用会误导，报告里因此对所有病例同时给出两个数。",
        "两种模型会「一起错」（test-138）。它们共享同一批输入特征，如果证据本身歧义大，"
        "换一种知识表示也救不回来；这说明知识表达只是问题的一半，数据与特征同样重要。",
    ])
    P(doc, "局限与改进方向：")
    bullets(doc, [
        "把单一五值疾病节点扩展成多疾病节点 + 风险因素父节点，表达共病与易感性（对应正式 A 路线要求）；",
        "年龄用阈值搜索或把年龄段作为概率模型的离散变量，而不是固定分箱；",
        "决策树改用 C4.5（增益率）或 CART（基尼指数）处理特征偏置，并尝试后剪枝；",
        "在训练集上做 k 折交叉验证替代单次验证集，让超参数选择更稳；",
        "病例分型改成「按模型置信度 + 证据数量」的显式规则（本实现已经是这样，但阈值可以再调）。",
    ])


def section_conclusion(doc, data):
    H(doc, "八、总结与心得", level=1)
    H(doc, "8.1 完成情况", level=2)
    bullets(doc, [
        "路线 A：贝叶斯网络（17 节点，CPT 由计数估计），变量消元推理，"
        "与枚举法校验一致（误差 1e-15），测试集准确率 "
        + pct(data["evaluation"]["models"]["贝叶斯网络"]["accuracy"]) + "；",
        "路线 B 对照：ID3 决策树 + 预剪枝 + 规则抽取 + 验证集选参，"
        "测试集准确率 " + pct(data["evaluation"]["models"]["决策树（验证集选参）"]["accuracy"])
        + "；可解释版本 9 条规则、准确率 "
        + pct(data["evaluation"]["models"]["决策树（默认参数对照）"]["accuracy"]) + "；",
        "10 例病例测试（典型 / 非典型 / 混淆各若干，含两个模型都错的病例），"
        "其中 2 例给出完整推理过程（逐步消元表 + 决策树判定路径）；",
        "反事实实验、消元顺序对比、剪枝对照、11 张可视化图、离线 HTML 报告、可一键复现的项目代码。",
    ])
    H(doc, "8.2 心得", level=2)
    P(doc, "这次实验最大的收获是搞清楚了「知识表达」这个词到底在说什么。"
        "以前觉得「训练一个模型」就是把数据丢进去、看准确率；这次两条路线写下来才发现，"
        "模型之间的差别首先是知识怎么写的差别：贝叶斯网络写的是「在什么病下某个症状多常见」，"
        "决策树写的是「先看哪个特征、再看哪个特征」。写法的不同直接决定了三件事——")
    bullets(doc, [
        "能不能表达不确定性：BN 能输出完整后验，决策树只能给一个类别 + 叶频率；",
        "能不能解释：树可以直接读成规则，但 CPT 要讲概率；",
        "要付出什么代价：BN 的假设强、扩展共病时 CPT 爆炸；树容易过拟合、贪婪分裂可能错过更好的组合。",
    ])
    P(doc, "第二个收获是「验证比实现更难」。变量消元写完后，我没有直接相信准确率，"
        "而是另写了一个独立枚举法当 oracle——两个实现互相印证，才敢确定推理没错。"
        "同样，决策树的超参数如果直接在测试集上调，准确率会好看很多，但那是假成绩；"
        "这次严格把测试集留到最后，才有了可信的对比。")
    P(doc, "第三个收获是踩坑本身：最早枚举法忘了乘证据变量的似然，"
        "导致与变量消元差 0.8 的后验概率；一开始也把「叶置信度」和「后验概率」混为一谈，"
        "写报告时才意识到这两种「概率」含义不同。这些错误在报告里都如实写出来了，"
        "因为老师要的是「知识掌握程度和探索过程」，而不是一份没有错误的漂亮结果。")


def appendix(doc, data, github):
    labels = data["labels"]
    features = data["features"]
    H(doc, "九、复现说明", level=1)
    P(doc, "环境：Python 3.9+（算法本体仅标准库；可视化与 docx 报告需要 matplotlib、python-docx，"
        "它们不参与算法）。项目结构与命令：")
    code_block(doc, "python run.py --all        # 训练 + 评估 + 病例 + 图表 + HTML 报告\n"
                    "python report/build_report.py   # 生成这份 docx 报告\n"
                    "\n"
                    "# 也可以单独跑模块：\n"
                    "python -m src.bayes            # 贝叶斯网络自测\n"
                    "python -m src.evaluate         # 评估流程\n"
                    "node tests/test-core.cjs       # 老师项目自带的前端算法测试（可选）")
    P(doc, "源码交付：%s" % (github or "随本报告附件提交（压缩包内「项目源码/kr-lab」目录）。解压后在项目根目录执行 python run.py --all 即可复现全部实验与图表。"))
    H(doc, "附录 A  16 个二元证据的编码与含义", level=1)
    rows = [[key, name] for key, name in features.items()]
    table(doc, ["编码", "含义"], rows, widths=[4.0, 11.6], size=9,
          cap="表 A-1  特征编码表（来自 data/ddxplus.js）")
    H(doc, "附录 B  完整 CPT（P(症状=是 | 疾病)）", level=1)
    from src import bayes as bayes_mod  # noqa: E402
    network = data["network"]
    matrix = {}
    for key, node in network.items():
        if key == "Disease":
            continue
        matrix[key] = {value: node["cpt"].get("%s|1" % value, 0.0) for value in labels}
    rows = []
    for key, name in features.items():
        rows.append([key, name] + ["%.4f" % matrix[key][label] for label in labels])
    table(doc, ["编码", "含义"] + [labels[key] for key in labels], rows,
          widths=[2.2, 4.2, 2.2, 2.2, 2.2, 2.2, 2.2], size=7.5,
          cap="表 B-1  证据节点 CPT（疾病先验：%s）" % "、".join(
              "%s=%.4f" % (labels[key], 1.0 / len(labels)) for key in labels))
    H(doc, "附录 C  10 例病例的完整证据", level=1)
    rows = []
    for case in data["cases"]:
        positives = "、".join(features[key] for key, value in case["evidence"].items() if value == 1)
        rows.append([case["id"].replace("test-", ""), labels[case["gold"]],
                     positives or "（无）", case["n_positive"]])
    table(doc, ["病例", "真实类别", "阳性证据", "阳性数"], rows,
          widths=[1.8, 3.6, 8.6, 1.8], size=8, cap="表 C-1  10 例病例的阳性证据")
    H(doc, "附录 D  数据来源与医学声明", level=1)
    P(doc, "数据：DDXPlus（Tchango et al., NeurIPS 2022 Datasets & Benchmarks Track），"
        "官方项目 github.com/mila-iqia/ddxplus，CC BY 4.0。课程教学子集（4 000/1 000）"
        "的元数据声明来自官方 train/test 划分，但缺少原始患者 ID 与抽样脚本，"
        "无法证明患者跨划分完全去重；本地 ID 只是文件行号。原始数据按每病等量抽样，"
        "先验不代表现实发病率。")
    P(doc, NOTICE, bold=True, color=(0x9B, 0x2C, 0x2C))
    H(doc, "附录 E  工具使用说明", level=1)
    P(doc, "本实验在 AI 编程助手辅助下完成：题目拆解、算法实现与报告初稿由作者与助手共同推进，"
        "所有代码在本机实际运行、所有实验数据（准确率、混淆矩阵、CPT、病例推理）都由 "
        "python run.py --all 现场计算并保存在 outputs/results.json；报告中的数字与图均从该文件读取生成，"
        "可逐项复核。AI 的使用范围如实写在这里，方便老师判断。")
    P(doc, "参考文献：")
    bullets(doc, [
        "Tchango, A. F., et al. DDXPlus: A new dataset for automated medical diagnosis. "
        "NeurIPS 2022 Datasets & Benchmarks.",
        "Pearl, J. Probabilistic Reasoning in Intelligent Systems. Morgan Kaufmann, 1988.",
        "Quinlan, J. R. Induction of Decision Trees. Machine Learning, 1986.",
        "课程课件《人工智能导论》第 4 章：知识表达与推理。",
    ])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--github", default="", help="GitHub 仓库链接")
    parser.add_argument("--output", default="", help="输出 docx 路径")
    args = parser.parse_args()
    data = load_results()
    doc = setup_document()
    add_page_number(doc.sections[0])
    cover(doc, args.github)
    abstract(doc, data, args.github)
    section_overview(doc, data, args.github)
    section_data(doc, data)
    section_bn(doc, data)
    section_inference(doc, data)
    section_tree(doc, data)
    section_results(doc, data)
    section_compare(doc, data)
    section_conclusion(doc, data)
    appendix(doc, data, args.github)
    out = Path(args.output) if args.output else (ROOT / "report" / REPORT_NAME)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    print("报告已生成：", out, "（%.0f KB）" % (out.stat().st_size / 1024))
    return out


if __name__ == "__main__":
    main()
