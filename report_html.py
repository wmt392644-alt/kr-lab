# -*- coding: utf-8 -*-
"""生成一份可离线打开的 HTML 实验报告（项目可视化 / 运行结果）。

报告里的图直接以 base64 内嵌，单文件即可打开，不依赖网络。
这份 HTML 同时是「项目运行结果」的证据：浏览器里能看到全部表格、图、病例推理过程。
"""
import base64
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIGURES = ROOT / "figures"
OUTPUTS = ROOT / "outputs"

NOTICE = "本系统仅用于教学，不构成任何形式的医疗建议或临床决策依据。"


def esc(value):
    return html.escape(str(value))


def img(name):
    path = FIGURES / (name + ".png")
    if not path.exists():
        return "<p class='warn'>[缺少图片 %s，请先运行 python run.py --all]</p>" % esc(name)
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return '<img src="data:image/png;base64,%s" alt="%s">' % (data, esc(name))


def table(headers, rows, cls="tbl"):
    head = "".join("<th>%s</th>" % esc(head) for head in headers)
    body = []
    for row in rows:
        body.append("<tr>" + "".join("<td>%s</td>" % esc(cell) for cell in row) + "</tr>")
    return '<table class="%s"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>' % (
        cls, head, "".join(body))


def pct(value, digits=2):
    return "%.*f%%" % (digits, value * 100)


def build(data, github_url=""):
    labels = data["labels"]
    features = data["features"]
    dataset = data["dataset"]
    evaluation = data["evaluation"]
    models = evaluation["models"]

    parts = []
    add = parts.append
    add("<!doctype html><html lang='zh-CN'><meta charset='utf-8'>")
    add("<meta name='viewport' content='width=device-width,initial-scale=1'>")
    add("<title>知识表达与推理实验报告 · 疾病诊断</title>")
    add("""<style>
    body{font:15px/1.75 "Microsoft YaHei",system-ui;max-width:1080px;margin:24px auto;
         padding:0 20px;color:#1a202c;background:#fff}
    h1{font-size:26px;border-left:6px solid #2b6cb0;padding-left:12px}
    h2{margin-top:34px;border-bottom:2px solid #e2e8f0;padding-bottom:6px}
    h3{margin-top:22px;color:#2b6cb0}
    table.tbl{border-collapse:collapse;margin:10px 0 18px;font-size:13px}
    table.tbl th,table.tbl td{border:1px solid #cbd5e0;padding:5px 9px;text-align:left}
    table.tbl th{background:#edf2fa}
    img{max-width:100%;border:1px solid #e2e8f0;border-radius:8px;margin:10px 0}
    .notice{background:#fff5f5;border:1px solid #feb2b2;color:#9b2c2c;
            padding:10px 14px;border-radius:8px}
    .grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}
    code{background:#f1f5f9;padding:1px 5px;border-radius:4px}
    .muted{color:#718096;font-size:13px}
    details{background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:8px 14px;margin:10px 0}
    </style>""")
    add("<h1>知识表达与推理实验报告 · 疾病诊断系统</h1>")
    add("<p class='notice'>%s</p>" % esc(NOTICE))
    add("<p class='muted'>路线：A 贝叶斯网络（主）+ B 决策树（对照）。"
        "数据：DDXPlus 课程教学子集（4000 训练 / 1000 测试，5 类疾病，16 个二元证据 + 年龄 + 性别）。"
        "算法本体只用 Python 标准库。</p>")
    if github_url:
        add("<p>项目仓库：<a href='%s'>%s</a></p>" % (esc(github_url), esc(github_url)))

    # ---------------- 1 数据 ----------------
    add("<h2 id='data'>1. 数据集与预处理</h2>")
    add("<p>训练集 %d 条、测试集 %d 条，5 类疾病按病等量抽样；16 个症状/风险因素存为位掩码，"
        "解码后为 0/1；年龄按课件约定离散为 4 个年龄段，供决策树使用。</p>"
        % (dataset["train_rows"], dataset["test_rows"]))
    rows = [[labels[key], dataset["train_label_counts"][labels[key]],
             dataset["test_label_counts"][labels[key]]] for key in labels]
    add(table(["疾病类别", "训练集", "测试集"], rows))
    add(img("fig01_dataset"))

    # ---------------- 2 BN 表示 ----------------
    add("<h2 id='bn'>2. 贝叶斯网络的知识表示</h2>")
    add("<p>17 个节点：1 个五值疾病类别节点 + 16 个二值观测节点，边为 Disease → 证据。"
        "这是一个条件独立的朴素贝叶斯结构（单个互斥五分类），不是多个可共病疾病节点组成的网络；"
        "这个简化在报告里有专门分析。</p>")
    add(img("fig02_bn_structure"))
    add("<h3>CPT（条件概率表）摘要</h3>")
    add("<p>每个证据节点的参数是 P(症状=是 | 疾病)。下表是 5 类疾病下每个症状的阳性概率。</p>")
    from src import bayes as bayes_mod
    network = data["models_raw"]["network"]
    matrix = bayes_mod.cpt_matrix(network, labels, features)
    rows = []
    for key, name in features.items():
        rows.append([key, name] + ["%.3f" % matrix[key][label] for label in labels])
    add(table(["编码", "症状/风险因素"] + [labels[key] for key in labels], rows))
    add(img("fig03_cpt_heatmap"))

    # ---------------- 3 推理实现 ----------------
    add("<h2 id='inference'>3. 推理实现与正确性验证</h2>")
    add("<p>推理用变量消元：把 CPT 转换为因子（factor），按顺序把含同一变量的因子相乘、"
        "对隐藏变量求和，最后归一化得到 P(Disease | evidence)。"
        "实现里另外写了枚举法作独立 oracle：直接对全部隐藏变量组合求和，"
        "两者结果应在机器精度内一致。</p>")
    rows = []
    for item in data["verification"]["ve_enum"]:
        rows.append([item["name"], "%.3f" % item["ve_ms"], "%.1f" % item["enum_ms"],
                     "%.1e" % item["max_posterior_diff"], "%.0f×" % item["speedup"]])
    add(table(["证据规模", "变量消元 (ms)", "枚举法 (ms)", "最大后验差", "加速比"], rows))
    add("<p>消元顺序对比（同一病例、同一次推理）：</p>")
    order_rows = []
    for run in data["verification"]["order"]["runs"]:
        order_rows.append([run["name"], "%.3f ms" % (run["elapsed_sec"] * 1000),
                           run["product_rows_total"], run["max_factor_rows"]])
    add(table(["消元顺序", "耗时", "相乘行数合计", "最大中间因子行数"], order_rows))
    add("<p>星形网络（所有证据只和 Disease 相连）里两种顺序的中间因子规模相同，"
        "结果一致——这说明消元顺序的收益取决于网络结构，不是任何情况下都有区别。</p>")
    add(img("fig09_order"))

    # ---------------- 4 决策树 ----------------
    add("<h2 id='tree'>4. 决策树的知识表示</h2>")
    add("<p>ID3：用信息增益选分裂特征，递归建树，用 <code>max_depth</code> 和 "
        "<code>min_leaf</code> 做预剪枝。超参数只在训练集内部切出的验证集（800 条）上选择，"
        "测试集不参与选择。</p>")
    chosen = evaluation["chosen_tree_params"]
    best = evaluation["validation_best"]
    add("<p>验证集选出的参数：max_depth=%s，min_leaf=%s，验证准确率 %s。</p>"
        % (esc(chosen["max_depth"]), esc(chosen["min_leaf"]),
           pct(best["val_accuracy"])))
    add(img("fig05_tree"))
    add("<h3>可解释的 IF–THEN 规则</h3>")
    add(img("fig11_rules"))

    # ---------------- 5 结果 ----------------
    add("<h2 id='results'>5. 实验结果</h2>")
    rows = []
    for name, metrics in models.items():
        size = metrics.get("size") or {}
        size_text = "%d 节点 / %d 叶 / 深度 %s" % (
            size.get("nodes", 0), size.get("leaves", "-"), size.get("depth", "-")) \
            if "leaves" in size else "%d 节点" % size.get("nodes", 0)
        rows.append([name, pct(metrics["accuracy"]), size_text,
                     "%.2f ms" % metrics["ms_per_case"]])
    add(table(["模型", "测试准确率", "规模", "单例推理耗时"], rows))
    add(img("fig06_confusion"))
    add(img("fig08_model_compare"))
    add(img("fig07_pruning"))

    # ---------------- 6 病例 ----------------
    add("<h2 id='cases'>6. 病例测试（典型 / 非典型 / 混淆）</h2>")
    rows = []
    for case in data["case_summary"]:
        rows.append([case["id"], case["case_type"], labels[case["gold"]],
                     labels[case["bn_top"]], pct(case["bn_top_prob"], 1),
                     labels[case["dt_top"]], pct(case["dt_confidence"], 1),
                     "是" if case["agree"] else "否"])
    add(table(["病例", "分型", "真实类别", "BN 判断", "BN 后验",
               "DT 判断", "DT 置信度", "两模型一致"], rows))
    add(img("fig04_cases"))

    # ---------------- 7 完整病例 ----------------
    add("<h2 id='full'>7. 两个病例的完整推理过程</h2>")
    add("<p>为了展示变量消元的逐步过程，下面两例都把其中一部分证据设为「未观测」"
        "（模拟实际诊断里没做的检查），这样才有隐藏变量可消；"
        "同时给出完整证据下的后验作对照。</p>")
    for item in data["full_cases"]:
        add("<h3>病例 %s（%s，真值：%s）</h3>" % (
            esc(item["id"]), esc(item["case_type"]), esc(labels[item["gold"]])))
        hidden_text = "、".join(
            features.get(key, key) for key in item["hidden"]) or "（无）"
        positive_text = "、".join(
            "%s" % esc(features.get(key, key))
            for key, value in item["evidence_partial"].items() if value == 1)
        add("<p><b>观测到的阳性证据：</b>%s；<b>设为未观测：</b>%s。%s，%s。</p>" % (
            positive_text or "（无）", esc(hidden_text),
            esc(item["demographics"]["age"]), esc(item["demographics"]["sex"])))
        rows = [[labels[value], pct(prob, 2)] for value, prob in item["elimination"]["posterior"]]
        add("<table class='tbl'><thead><tr><th>疾病类别</th><th>后验（部分证据）</th>"
            "<th>后验（完整证据，对照）</th></tr></thead><tbody>")
        full_map = {value: prob for value, prob in item["full_evidence_posterior"]}
        for value, prob in item["elimination"]["posterior"]:
            add("<tr><td>%s</td><td>%s</td><td>%s</td></tr>"
                % (esc(labels[value]), pct(prob, 2), pct(full_map.get(value, 0), 2)))
        add("</tbody></table>")
        add("<p><b>变量消元逐步记录</b>（每一步：消掉哪个变量、乘了哪些因子、产生多少行）：</p>")
        trace_rows = []
        for step in item["elimination"]["trace"]:
            trace_rows.append([step["variable"], " × ".join(
                "(" + ",".join(scope) + ")" for scope in step["input_scopes"]),
                step["product_rows"], step["result_rows"]])
        add(table(["消元变量", "相乘的因子（作用域）", "乘积行数", "结果行数"], trace_rows))
        add("<p><b>决策树判定路径（完整证据）：</b></p>")
        if item["dt_prediction"]["path"]:
            path_rows = [[step["feature"], step["value"], "是" if step["fallback"] else "否"]
                         for step in item["dt_prediction"]["path"]]
            add(table(["判定特征", "取值", "是否回退"], path_rows))
        else:
            add("<p>根节点直接给出分类。</p>")
        add("<p>决策树预测：%s，叶子置信度 %s（训练频率）。</p>" % (
            labels[item["dt_prediction"]["label"]],
            pct(item["dt_prediction"]["confidence"], 1)))

    # ---------------- 8 反事实 ----------------
    if data.get("counterfactual"):
        add("<h2 id='counterfactual'>8. 反事实实验：把证据改成「未观测」</h2>")
        cf = data["counterfactual"]
        add("<p>把病例 %s 的 %d 个阳性证据改为未观测后，后验分布变化如下：</p>" % (
            esc(data["cases"][0]["id"]), len(cf["hidden"])))
        rows = [[labels[value], pct(prob, 2)] for value, prob in cf["posterior"]]
        add(table(["疾病类别", "后验概率"], rows))

    # ---------------- 9 运行截图/日志 ----------------
    add("<h2 id='runtime'>9. 项目运行截图</h2>")
    add("<p>下面是把 <code>python run.py --all</code> 的真实终端输出渲染成的截图，"
        "以及本页面（由 <code>python report_html.py</code> 生成）本身。</p>")
    add(img("fig10_terminal"))

    add("<h2 id='conclusion'>10. 结论</h2>")
    add("<p>两种知识表示都完成了同一个诊断任务：贝叶斯网络用「图 + 概率表」表达不确定性，"
        "可解释性体现在概率与依赖结构上；决策树用「IF–THEN 规则」表达判断路径，"
        "可解释性体现在规则本身。准确率上 BN %s 略高于决策树（%s，验证集选参），"
        "但决策树只需 9 条规则（默认剪枝）就能把 85.8%% 的病例分对，"
        "在「让人读懂」这个维度上更有优势。</p>"
        % (pct(models["贝叶斯网络"]["accuracy"]),
           pct(models["决策树（验证集选参）"]["accuracy"])))
    add("<p class='muted'>%s</p>" % esc(NOTICE))

    html_text = "\n".join(parts)
    path = OUTPUTS / "report.html"
    path.write_text(html_text, encoding="utf-8")

    # 另外拆出两个「单章节」页面，方便截图工具直接截到对应内容
    # （无头浏览器截图总是从页面顶部开始，所以给截图单独准备页面更可靠）
    import re
    segments = re.split(r"(?=<h2 id=)", html_text)
    header, sections = segments[0], segments[1:]
    for anchor, filename in (("cases", "report_cases.html"), ("full", "report_full.html")):
        kept = [section for section in sections if section.startswith("<h2 id='%s'" % anchor)]
        if kept:
            (OUTPUTS / filename).write_text(
                header + "".join(kept) + "\n</body></html>", encoding="utf-8")
    return path


if __name__ == "__main__":
    from run import build_all
    build(build_all(verbose=True))
