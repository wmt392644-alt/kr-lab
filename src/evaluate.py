# -*- coding: utf-8 -*-
"""模型评估：留出集准确率、混淆矩阵、逐类指标、剪枝对照与两路线比较。

评估纪律（写进报告）：
1. 测试集（1000 条）只用于最终评估，不参与任何参数选择；
2. 决策树的超参数（max_depth / min_leaf）只在训练集内部再切出的
   验证集（800 条）上选择，选完再用全部 4000 条训练集重训；
3. 预剪枝的「剪枝前后对照」同时报告验证集与测试集结果，但结论以测试集为准。
"""
import random
import time
from collections import Counter, defaultdict

from . import bayes, tree

#: 决策树默认超参数（白皮书的默认值，仅作为对照起点）
DEFAULT_TREE = {"max_depth": 4, "min_leaf": 8}


# ======================================================================
# 一、基础指标
# ======================================================================
def confusion_matrix(rows, labels, predict_fn):
    """行 = 真实类别，列 = 预测类别；对角线是分对的样本。"""
    pairs = Counter((row["label"], predict_fn(row["x"])) for row in rows)
    matrix = [[pairs[actual, predicted] for predicted in labels] for actual in labels]
    correct = sum(matrix[i][i] for i in range(len(labels)))
    return {
        "accuracy": correct / len(rows),
        "correct": correct,
        "total": len(rows),
        "matrix": matrix,
    }


def per_class_metrics(matrix, labels):
    """由混淆矩阵算每个类别的 precision / recall / F1。"""
    n = len(labels)
    out = {}
    for i, label in enumerate(labels):
        tp = matrix[i][i]
        predicted = sum(matrix[r][i] for r in range(n))
        actual = sum(matrix[i])
        precision = tp / predicted if predicted else 0.0
        recall = tp / actual if actual else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        out[label] = {"precision": precision, "recall": recall, "f1": f1, "support": actual}
    return out


def split_train_validation(train, val_ratio=0.2, seed=42):
    """把训练集按类别分层切成「训练 / 验证」两份，保证类比例不变。"""
    by_label = defaultdict(list)
    for row in train:
        by_label[row["label"]].append(row)
    rng = random.Random(seed)
    fit, val = [], []
    for label, rows in by_label.items():
        rows = list(rows)
        rng.shuffle(rows)
        cut = int(round(len(rows) * (1 - val_ratio)))
        fit.extend(rows[:cut])
        val.extend(rows[cut:])
    return fit, val


# ======================================================================
# 二、两种模型的预测器
# ======================================================================
def build_models(train_rows, features, labels, tree_params=None):
    """训练贝叶斯网络和决策树，返回预测函数和模型本身。"""
    tree_params = dict(DEFAULT_TREE, **(tree_params or {}))
    started = time.perf_counter()
    network = bayes.estimate_network(train_rows, features, labels)
    bn_train_sec = time.perf_counter() - started

    all_features = dict(features, age="年龄段", sex="性别")
    started = time.perf_counter()
    decision_tree = tree.build_tree(train_rows, all_features, **tree_params)
    dt_train_sec = time.perf_counter() - started

    def predict_bn(x):
        evidence = {key: x[key] for key in features}
        result = bayes.variable_elimination(network, bayes.DISEASE, evidence,
                                            collect_steps=False)
        return result["posterior"][0][0]

    def predict_bn_full(x):
        evidence = {key: x[key] for key in features}
        return bayes.variable_elimination(network, bayes.DISEASE, evidence)

    def predict_dt(x):
        return tree.predict(decision_tree, x)["label"]

    return {
        "network": network,
        "tree": decision_tree,
        "tree_params": tree_params,
        "predict_bn": predict_bn,
        "predict_bn_full": predict_bn_full,
        "predict_dt": predict_dt,
        "bn_train_sec": bn_train_sec,
        "dt_train_sec": dt_train_sec,
    }


# ======================================================================
# 三、选择决策树超参数（只在训练集内部的验证集上做）
# ======================================================================
#: 候选网格：深度 0~8 或 None，最小叶样本 1~40
TREE_GRID = {
    "max_depth": [2, 3, 4, 5, 6, 8, None],
    "min_leaf": [1, 2, 4, 8, 16, 32],
}


def tune_tree(fit_rows, val_rows, features, labels, grid=None):
    """在验证集上选决策树超参数：优先准确率高，其次树更小。"""
    grid = grid or TREE_GRID
    all_features = dict(features, age="年龄段", sex="性别")
    results = []
    for depth in grid["max_depth"]:
        for min_leaf in grid["min_leaf"]:
            model = tree.build_tree(fit_rows, all_features, max_depth=depth, min_leaf=min_leaf)
            metrics = confusion_matrix(val_rows, labels,
                                       lambda x, m=model: tree.predict(m, x)["label"])
            size = tree.tree_size(model)
            results.append({
                "max_depth": depth,
                "min_leaf": min_leaf,
                "val_accuracy": metrics["accuracy"],
                "nodes": size["nodes"],
                "leaves": size["leaves"],
                "depth": size["depth"],
                "tree": model,
            })
    # 排序：准确率高优先；同准确率时节点少优先
    results.sort(key=lambda item: (-item["val_accuracy"], item["nodes"]))
    best = results[0]
    return best, results


# ======================================================================
# 四、完整评估流程
# ======================================================================
def run_full_evaluation(train, test, features, labels, verbose=True):
    """跑完整实验：切分 → 选参 → 重训 → 测试集评估 → 输出结构化结果。"""
    fit_rows, val_rows = split_train_validation(train)
    if verbose:
        print("  训练集切分：训练 %d / 验证 %d（分层、seed=42）" % (len(fit_rows), len(val_rows)))

    best_params, grid_results = tune_tree(fit_rows, val_rows, features, labels)
    tree_params = {"max_depth": best_params["max_depth"], "min_leaf": best_params["min_leaf"]}
    if verbose:
        print("  验证集选出的决策树参数：max_depth=%s, min_leaf=%s（验证准确率 %.2f%%）"
              % (tree_params["max_depth"], tree_params["min_leaf"],
                 best_params["val_accuracy"] * 100))

    # 用全部训练集重训两个模型
    models = build_models(train, features, labels, tree_params)
    all_features = dict(features, age="年龄段", sex="性别")

    # ---- 测试集评估 ----
    started = time.perf_counter()
    bn_metrics = confusion_matrix(test, labels, models["predict_bn"])
    bn_eval_sec = time.perf_counter() - started

    started = time.perf_counter()
    dt_metrics = confusion_matrix(test, labels, models["predict_dt"])
    dt_eval_sec = time.perf_counter() - started

    # 未剪枝基线（深度/叶数不设限）
    baseline_tree = tree.build_tree(train, all_features, max_depth=None, min_leaf=1)
    baseline_metrics = confusion_matrix(
        test, labels, lambda x: tree.predict(baseline_tree, x)["label"])

    # 默认参数（未做验证集选参）作为对照
    default_tree = tree.build_tree(train, all_features, **DEFAULT_TREE)
    default_metrics = confusion_matrix(
        test, labels, lambda x: tree.predict(default_tree, x)["label"])

    result = {
        "split": {"train_fit": len(fit_rows), "validation": len(val_rows), "test": len(test)},
        "chosen_tree_params": tree_params,
        "validation_best": {
            "max_depth": best_params["max_depth"],
            "min_leaf": best_params["min_leaf"],
            "val_accuracy": best_params["val_accuracy"],
        },
        "grid": [
            {key: item[key] for key in ("max_depth", "min_leaf", "val_accuracy",
                                        "nodes", "leaves", "depth")}
            for item in grid_results
        ],
        "models": {
            "贝叶斯网络": _pack(bn_metrics, labels, models["network"], None,
                               models["bn_train_sec"], bn_eval_sec, len(test)),
            "决策树（验证集选参）": _pack(dt_metrics, labels, None, models["tree"],
                                        models["dt_train_sec"], dt_eval_sec, len(test)),
            "决策树（默认参数对照）": _pack(default_metrics, labels, None, default_tree,
                                          models["dt_train_sec"], dt_eval_sec, len(test)),
            "决策树（不剪枝基线）": _pack(baseline_metrics, labels, None, baseline_tree,
                                          models["dt_train_sec"], dt_eval_sec, len(test)),
        },
        "models_raw": {
            "network": models["network"],
            "tree": models["tree"],
            "baseline_tree": baseline_tree,
            "default_tree": default_tree,
        },
        "predict_fns": {
            "bn": models["predict_bn"],
            "dt": models["predict_dt"],
        },
    }
    if verbose:
        for name, metrics in result["models"].items():
            size = metrics.get("size") or {}
            detail = ""
            if "leaves" in size:
                detail = "（%d 节点 / %d 叶 / 深度 %s）" % (
                    size["nodes"], size["leaves"], size["depth"])
            elif "nodes" in size:
                detail = "（%d 节点）" % size["nodes"]
            print("  %-22s 测试准确率 %6.2f%%%s" % (name, metrics["accuracy"] * 100, detail))
    return result


def _pack(metrics, labels, network, decision_tree, train_sec, eval_sec, n_test):
    packed = {
        "accuracy": metrics["accuracy"],
        "correct": metrics["correct"],
        "total": metrics["total"],
        "matrix": metrics["matrix"],
        "per_class": per_class_metrics(metrics["matrix"], labels),
        "train_sec": train_sec,
        "eval_sec": eval_sec,
        "ms_per_case": eval_sec / n_test * 1000,
    }
    if decision_tree is not None:
        packed["size"] = tree.tree_size(decision_tree)
        packed["rules"] = tree.extract_rules(decision_tree)
        packed["feature_usage"] = tree.feature_usage(decision_tree)
    if network is not None:
        packed["size"] = {"nodes": len(network)}
    return packed
