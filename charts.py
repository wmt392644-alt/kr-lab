# -*- coding: utf-8 -*-
"""把所有实验结果画成报告用的图（matplotlib）。

只负责「画」：数据都从 run.build_all() 的结果里取，不在图里做任何计算之外的事情。
图会同时被 docx 报告和 HTML 报告引用。

注意：画图依赖 matplotlib（可选工具），算法本体仍然是标准库。
"""
import os
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

from src import tree as tree_mod

ROOT = Path(__file__).resolve().parent
FIGURES = ROOT / "figures"
FIGURES.mkdir(exist_ok=True)
COLORS = ["#2b6cb0", "#c53030", "#2f855a", "#b7791f", "#6b46c1",
          "#0987a0", "#b83280", "#744210"]
GRAY = "#718096"


def setup_style():
    for path in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"):
        if os.path.exists(path):
            font_manager.fontManager.addfont(path)
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 120
    plt.rcParams["savefig.dpi"] = 160
    plt.rcParams["axes.grid"] = True
    plt.rcParams["grid.alpha"] = 0.3
    plt.rcParams["grid.linestyle"] = "--"
    plt.rcParams["axes.spines.top"] = False
    plt.rcParams["axes.spines.right"] = False


def save(fig, name):
    path = FIGURES / (name + ".png")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print("  figures/%s.png" % name)
    return path


# ======================================================================
# 图 1：数据集概览
# ======================================================================
def fig_dataset(data):
    dataset = data["dataset"]
    labels = data["labels"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6),
                             gridspec_kw={"width_ratios": [1, 1.4]})
    counts = dataset["train_label_counts"]
    names = [labels[key] for key in labels]
    values = [counts[name] for name in names]
    axes[0].bar(range(len(names)), values, color=COLORS[:len(names)], alpha=0.85)
    axes[0].set_xticks(range(len(names)))
    axes[0].set_xticklabels(names, rotation=15, fontsize=9)
    axes[0].set_ylabel("训练集样本数")
    axes[0].set_title("五类疾病分布（每类 800 条，按病等量抽样）")
    for i, value in enumerate(values):
        axes[0].text(i, value + 10, str(value), ha="center", fontsize=9)

    prevalence = dataset["feature_prevalence"]
    names = list(prevalence.keys())
    values = [prevalence[name] * 100 for name in names]
    ypos = list(range(len(names)))
    axes[1].barh(ypos, values, color=COLORS[0], alpha=0.85)
    axes[1].set_yticks(ypos)
    axes[1].set_yticklabels(names, fontsize=8)
    axes[1].invert_yaxis()
    axes[1].set_xlabel("训练集中为「是」的比例（%）")
    axes[1].set_title("16 个症状 / 风险因素的阳性比例")
    save(fig, "fig01_dataset")


# ======================================================================
# 图 2：贝叶斯网络结构（朴素贝叶斯星形结构）
# ======================================================================
def fig_bn_structure(data):
    features = data["features"]
    labels = data["labels"]
    fig, ax = plt.subplots(figsize=(9.2, 7.4))
    import math
    n = len(features)
    ax.scatter([0], [0], s=2600, color=COLORS[0], alpha=0.18, zorder=1)
    ax.text(0, 0, "Disease\n（5 类）", ha="center", va="center", fontsize=11,
            fontweight="bold", zorder=3)
    radius = 1.0
    positions = []
    for i, (key, name) in enumerate(features.items()):
        angle = math.pi / 2 - 2 * math.pi * i / n
        x, y = radius * math.cos(angle), radius * math.sin(angle)
        positions.append((x, y))
        ax.plot([0, x], [0, y], color=GRAY, linewidth=0.9, zorder=1)
        ax.scatter([x], [y], s=380, color=COLORS[5], alpha=0.22, zorder=2)
        ax.text(x, y, "%s\n%s" % (key, textwrap.fill(name, 8)), ha="center", va="center",
                fontsize=7.4, zorder=3)
    ax.set_xlim(-1.45, 1.45)
    ax.set_ylim(-1.35, 1.35)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("贝叶斯网络结构：1 个五值疾病节点 + 16 个二值观测节点（星形）", fontsize=12)
    save(fig, "fig02_bn_structure")


# ======================================================================
# 图 3：CPT 热力图
# ======================================================================
def fig_cpt(data):
    from src import bayes
    network = data["models_raw"]["network"]
    features = data["features"]
    labels = data["labels"]
    matrix = bayes.cpt_matrix(network, labels, features)
    rows = [features[key] for key in features]
    cols = [labels[key] for key in labels]
    values = [[matrix[key][label] for label in labels] for key in features]
    fig, ax = plt.subplots(figsize=(8.6, 6.4))
    image = ax.imshow(values, cmap="Blues", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels(cols, rotation=15, fontsize=9)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(rows, fontsize=8)
    for i in range(len(rows)):
        for j in range(len(cols)):
            ax.text(j, i, "%.2f" % values[i][j], ha="center", va="center",
                    fontsize=7.4, color="#1a202c")
    ax.set_title("CPT 摘要：P(症状 = 是 | 疾病)（拉普拉斯平滑 α=1.0）")
    fig.colorbar(image, ax=ax, fraction=0.035, pad=0.02)
    save(fig, "fig03_cpt_heatmap")


# ======================================================================
# 图 4：十个实验病例的后验分布
# ======================================================================
def fig_cases(data):
    cases = data["cases"]
    labels = data["labels"]
    fig, axes = plt.subplots(2, 5, figsize=(15, 6.2))
    for ax, case in zip(axes.flat, cases):
        posterior = case["posterior"]
        names = [labels[value] for value, _ in posterior]
        values = [probability for _, probability in posterior]
        colors = [COLORS[1] if value == case["gold"] else COLORS[0] + "88"
                  for value, _ in posterior]
        ax.bar(range(len(names)), values, color=colors, alpha=0.9)
        ax.set_xticks(range(len(names)))
        ax.set_xticklabels(names, rotation=55, fontsize=6.4)
        ax.set_ylim(0, 1.05)
        ax.set_title("%s · %s\n真值：%s" % (case["id"].split("-")[1], case["case_type"],
                                          labels[case["gold"]]), fontsize=8)
        ax.tick_params(axis="y", labelsize=6.5)
    fig.suptitle("实验病例库：10 条病例的贝叶斯后验（红色 = 真实类别）", fontsize=13)
    save(fig, "fig04_cases")


# ======================================================================
# 图 5：可解释的决策树（默认剪枝参数 depth=4 / min_leaf=8）
# ======================================================================
def _tree_layout(node, depth=0, x=0.0, width=1.0, positions=None, edges=None):
    positions = {} if positions is None else positions
    edges = [] if edges is None else edges
    node_id = id(node)
    positions[node_id] = (x, -depth, node)
    if not node.get("leaf", True):
        children = list(node["children"].items())
        child_width = width / max(1, len(children))
        for index, (value, child) in enumerate(children):
            cx = x - width / 2 + child_width * (index + 0.5)
            edges.append((node_id, value))
            _tree_layout(child, depth + 1, cx, child_width, positions, edges)
    return positions, edges


def fig_tree(data):
    default_tree = data["models_raw"]["default_tree"]
    labels = data["labels"]
    positions, _ = _tree_layout(default_tree)
    fig, ax = plt.subplots(figsize=(14, 5.6))

    # 按父子关系画边（父子关系直接递归取，位置表只负责坐标）
    def walk(node):
        for value, child in node.get("children", {}).items():
            px, py, _ = positions[id(node)]
            cx, cy, _ = positions[id(child)]
            ax.plot([px, cx], [py, cy], color=GRAY, linewidth=1.0, zorder=1)
            ax.text((px + cx) / 2, (py + cy) / 2, str(value), fontsize=7,
                    color=COLORS[3], ha="center", va="center", zorder=3,
                    bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.85))
            walk(child)

    walk(default_tree)
    for node_id, (x, y, node) in positions.items():
        if node.get("leaf", True):
            color, text = COLORS[2], "%s\nn=%d" % (labels[node["label"]], node["n"])
        else:
            feature_name = data["features"].get(node["feature"], node["feature"])
            color, text = COLORS[0], "%s\nGain=%.3f" % (feature_name, node["gain"])
        ax.scatter([x], [y], s=1700 if node.get("leaf", True) else 1400,
                   color=color, alpha=0.18, zorder=2)
        ax.text(x, y, text, ha="center", va="center", fontsize=7, zorder=3)
    ax.set_title("可解释的决策树（预剪枝 depth=4 / min_leaf=8，9 叶、深度 4，测试准确率 85.8%）",
                 fontsize=12)
    ax.axis("off")
    ax.set_ylim(-4.6, 0.6)
    save(fig, "fig05_tree")


# ======================================================================
# 图 6：混淆矩阵
# ======================================================================
def fig_confusion(data):
    labels = data["labels"]
    models = data["evaluation"]["models"]
    picks = ["贝叶斯网络", "决策树（验证集选参）"]
    names = [labels[key] for key in labels]
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.8))
    for ax, model_name in zip(axes, picks):
        metrics = models[model_name]
        matrix = metrics["matrix"]
        image = ax.imshow(matrix, cmap="Blues")
        ax.set_xticks(range(len(names)))
        ax.set_xticklabels(names, rotation=20, fontsize=8)
        ax.set_yticks(range(len(names)))
        ax.set_yticklabels(names, fontsize=8)
        ax.set_xlabel("预测类别")
        ax.set_ylabel("真实类别")
        for i in range(len(names)):
            for j in range(len(names)):
                value = matrix[i][j]
                ax.text(j, i, value, ha="center", va="center", fontsize=8,
                        color="white" if value > max(map(max, matrix)) * 0.6 else "#1a202c")
        size = metrics.get("size") or {}
        detail = ""
        if "leaves" in size:
            detail = "，%d 叶 / 深度 %s" % (size["leaves"], size["depth"])
        ax.set_title("%s（准确率 %.2f%%%s）" % (model_name, metrics["accuracy"] * 100, detail))
        fig.colorbar(image, ax=ax, fraction=0.04, pad=0.03)
    fig.suptitle("测试集（1000 条）混淆矩阵", fontsize=13)
    save(fig, "fig06_confusion")


# ======================================================================
# 图 7：剪枝对照（深度 × 最小叶样本）
# ======================================================================
def fig_pruning(data):
    grid = data["evaluation"]["grid"]
    labels = data["labels"]
    # 用验证集准确率排序后的结果，画「树规模 vs 准确率」散点
    sizes = [item["nodes"] for item in grid]
    accuracies = [item["val_accuracy"] * 100 for item in grid]
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 4.6))
    axes[0].scatter(sizes, accuracies, c=[item["max_depth"] or 20 for item in grid],
                    cmap="viridis", s=34)
    axes[0].set_xscale("log")
    axes[0].set_xlabel("决策树节点数（对数刻度）")
    axes[0].set_ylabel("验证集准确率（%）")
    axes[0].set_title("预剪枝的取舍：树越大准确率越高，但收益递减")
    chosen = data["evaluation"]["chosen_tree_params"]
    axes[0].annotate("选中的参数\n(depth=%s, min_leaf=%s)" % (
        chosen["max_depth"], chosen["min_leaf"]), xy=(0.55, 0.28),
        xycoords="axes fraction", fontsize=8,
        bbox=dict(boxstyle="round", fc="white", ec=GRAY))

    depths = sorted({item["max_depth"] for item in grid},
                    key=lambda value: (value is None, value or 0))
    for min_leaf in sorted({item["min_leaf"] for item in grid}):
        xs = [d for d in depths]
        ys = []
        for depth in depths:
            match = [item for item in grid
                     if item["max_depth"] == depth and item["min_leaf"] == min_leaf]
            ys.append(match[0]["val_accuracy"] * 100 if match else None)
        axes[1].plot(range(len(xs)), ys, marker="o", markersize=3.5,
                     label="min_leaf=%d" % min_leaf, linewidth=1.2)
    axes[1].set_xticks(range(len(depths)))
    axes[1].set_xticklabels(["不限" if d is None else str(d) for d in depths])
    axes[1].set_xlabel("max_depth")
    axes[1].set_ylabel("验证集准确率（%）")
    axes[1].set_title("深度上限与最小叶样本的联合影响")
    axes[1].legend(fontsize=7, ncol=2)
    save(fig, "fig07_pruning")


# ======================================================================
# 图 8：两种模型对比
# ======================================================================
def fig_models(data):
    models = data["evaluation"]["models"]
    names = ["贝叶斯网络", "决策树（验证集选参）", "决策树（默认参数对照）", "决策树（不剪枝基线）"]
    accuracies = [models[name]["accuracy"] * 100 for name in names]
    colors = [COLORS[0], COLORS[2], COLORS[3], COLORS[1]]
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 4.4))
    axes[0].bar(range(len(names)), accuracies, color=colors, alpha=0.88)
    axes[0].set_xticks(range(len(names)))
    axes[0].set_xticklabels([name.replace("（", "\n（") for name in names], fontsize=8)
    axes[0].set_ylabel("测试集准确率（%）")
    axes[0].set_ylim(80, 100)
    axes[0].set_title("测试集准确率对比")
    for i, value in enumerate(accuracies):
        axes[0].text(i, value + 0.4, "%.2f%%" % value, ha="center", fontsize=9)

    sizes = []
    for name in names:
        size = models[name].get("size") or {}
        sizes.append(size.get("nodes", 0))
    axes[1].bar(range(len(names)), sizes, color=colors, alpha=0.88)
    axes[1].set_xticks(range(len(names)))
    axes[1].set_xticklabels([name.replace("（", "\n（") for name in names], fontsize=8)
    axes[1].set_ylabel("模型规模（节点数）")
    axes[1].set_title("模型规模对比（越小越容易解释）")
    for i, value in enumerate(sizes):
        axes[1].text(i, value + 4, str(value), ha="center", fontsize=9)
    save(fig, "fig08_model_compare")


# ======================================================================
# 图 9：消元顺序与中间因子
# ======================================================================
def fig_order(data):
    full_cases = data["full_cases"]
    if not full_cases:
        return
    case = full_cases[0]
    compare = case["order_compare"]["runs"]
    names = [item["name"] for item in compare]
    times = [item["elapsed_sec"] * 1000 for item in compare]
    rows = [item["max_factor_rows"] for item in compare]
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.0))
    axes[0].bar(range(len(names)), times, color=[COLORS[0], COLORS[2]], alpha=0.88)
    axes[0].set_xticks(range(len(names)))
    axes[0].set_xticklabels(names, fontsize=9)
    axes[0].set_ylabel("推理耗时（毫秒）")
    axes[0].set_title("两种消元顺序的耗时")
    for i, value in enumerate(times):
        axes[0].text(i, value + max(times) * 0.03, "%.2f ms" % value, ha="center", fontsize=9)
    axes[1].bar(range(len(names)), rows, color=[COLORS[0], COLORS[2]], alpha=0.88)
    axes[1].set_xticks(range(len(names)))
    axes[1].set_xticklabels(names, fontsize=9)
    axes[1].set_ylabel("最大中间因子行数")
    axes[1].set_title("中间因子规模（星形网络两种顺序相近）")
    for i, value in enumerate(rows):
        axes[1].text(i, value + 0.3, str(value), ha="center", fontsize=9)
    save(fig, "fig09_order")


# ======================================================================
# 图 10：项目运行截图（终端风格）
# ======================================================================
def fig_terminal(log_text):
    lines = log_text.strip().splitlines()
    lines = [line[:110] for line in lines]
    height = 0.34 * len(lines) + 1.2
    fig, ax = plt.subplots(figsize=(13, min(height, 9)))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, len(lines) + 1.6)
    ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), 10, len(lines) + 1.6, color="#1e2229", zorder=0))
    ax.add_patch(plt.Rectangle((0, len(lines) + 0.9), 10, 0.7, color="#2d333b", zorder=1))
    for i, color in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        ax.scatter(0.18 + i * 0.22, len(lines) + 1.25, s=90, color=color, zorder=2)
    ax.text(1.0, len(lines) + 1.22, "PowerShell — python run.py --all", color="#c9d1d9",
            fontsize=9, family="Consolas", va="center", zorder=2)
    for index, line in enumerate(lines):
        ax.text(0.15, len(lines) - index, line, color="#d7dde5", fontsize=8.2,
                family="Consolas", va="center", zorder=2)
    save(fig, "fig10_terminal")


# ======================================================================
# 图 11：规则卡（可解释决策树的 IF–THEN 规则）
# ======================================================================
def fig_rules(data):
    labels = data["labels"]
    features = data["features"]
    rules = tree_mod.extract_rules(data["models_raw"]["default_tree"])
    lines = ["可解释决策树的 9 条 IF–THEN 规则（depth=4 / min_leaf=8）", ""]
    for index, rule in enumerate(rules, 1):
        conditions = " 且 ".join(
            "%s=%s" % (features.get(key, key), {1: "是", 0: "否"}.get(value, value))
            for key, value in rule["conditions"]
        ) or "（无条件）"
        lines.append("%d. IF %s" % (index, conditions))
        lines.append("   THEN %s   [覆盖 %d 条，置信度 %.1f%%]"
                     % (labels[rule["label"]], rule["n"], rule["confidence"] * 100))
    height = 0.36 * len(lines) + 0.6
    fig, ax = plt.subplots(figsize=(11, min(height, 8.5)))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, len(lines) + 1)
    ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), 1, len(lines) + 1, color="#f7f9fc",
                               ec="#cbd5e0", zorder=0))
    for index, line in enumerate(lines):
        weight = "bold" if index == 0 else "normal"
        size = 10.5 if index == 0 else 8.6
        ax.text(0.02, len(lines) - index + 0.2, line, fontsize=size, family="Microsoft YaHei",
                va="center", fontweight=weight, color="#1a202c", zorder=2)
    save(fig, "fig11_rules")


def make_all(data, terminal_log=None):
    """生成报告需要的全部图。"""
    setup_style()
    print("[图] 正在生成 ...")
    fig_dataset(data)
    fig_bn_structure(data)
    fig_cpt(data)
    fig_cases(data)
    fig_tree(data)
    fig_confusion(data)
    fig_pruning(data)
    fig_models(data)
    fig_order(data)
    fig_rules(data)
    if terminal_log:
        fig_terminal(terminal_log)
    print("[图] 完成，共 %d 张" % len(list(FIGURES.glob("*.png"))))
