# -*- coding: utf-8 -*-
"""决策树：信息增益 + ID3 建树 + 预剪枝 + 预测 + 规则抽取。

为什么用 ID3：本实验的特征都是离散的（16 个二值症状 + 年龄段 + 性别），
ID3 用信息增益选分裂特征，不需要连续阈值搜索；连续年龄已经按课件约定
分成 4 个年龄段，因此天然适配。

预剪枝：在建树时直接拒绝不合格的分裂——
    * max_depth：根到叶的边数上限；
    * min_leaf：每个候选分支至少要有的训练样本数。
（这比「先长满再剪」省计算，但两者在报告里都做了对照。）

本模块只用 Python 标准库。
"""
from collections import Counter, defaultdict
from math import log2


# ======================================================================
# 一、信息增益
# ======================================================================
def entropy(rows):
    """经验熵 H(D) = -Σ p_i log2 p_i。"""
    counts = Counter(row["label"] for row in rows)
    total = len(rows)
    return -sum((count / total) * log2(count / total) for count in counts.values())


def split_groups(rows, feature):
    """按某个特征的取值把训练集分组。"""
    groups = defaultdict(list)
    for row in rows:
        groups[row["x"][feature]].append(row)
    return dict(groups)


def information_gain(rows, feature):
    """Gain(D, a) = H(D) - Σ (|D_v|/|D|) H(D_v)。"""
    base = entropy(rows)
    groups = split_groups(rows, feature)
    weighted = sum(len(group) / len(rows) * entropy(group) for group in groups.values())
    return base - weighted, groups


# ======================================================================
# 二、ID3 建树（带预剪枝）
# ======================================================================
def build_tree(rows, features, max_depth=4, min_leaf=8):
    """递归建树。

    返回的节点结构：
        叶子：{"label", "counts", "n", "leaf": True}
        内部：{"label", "counts", "n", "feature", "gain", "children": {取值: 子树}}
    """
    if not rows:
        raise ValueError("训练集为空")
    if min_leaf < 1:
        raise ValueError("min_leaf 至少为 1")
    if max_depth is not None and max_depth < 0:
        raise ValueError("max_depth 不能为负数")

    def grow(subset, available, depth):
        counts = Counter(row["label"] for row in subset)
        # 节点里的多数类：既用于分类，也用于「未知取值」时回退
        majority = min(counts, key=lambda key: (-counts[key], key))
        node = {"label": majority, "counts": dict(counts), "n": len(subset)}
        pure = len(counts) == 1
        too_deep = max_depth is not None and depth >= max_depth
        if pure or too_deep or not available:
            node["leaf"] = True
            return node

        best_gain, best_feature, best_groups = 1e-9, None, None
        for feature in available:
            gain, groups = information_gain(subset, feature)
            # 预剪枝：必须真的分裂成 >=2 组，且每个分支样本数 >= min_leaf
            if len(groups) < 2:
                continue
            if min(len(group) for group in groups.values()) < min_leaf:
                continue
            if gain > best_gain:
                best_gain, best_feature, best_groups = gain, feature, groups
        if best_feature is None:
            node["leaf"] = True
            return node

        remaining = [key for key in available if key != best_feature]
        node.update({
            "feature": best_feature,
            "gain": best_gain,
            "leaf": False,
            "children": {
                value: grow(group, remaining, depth + 1)
                for value, group in best_groups.items()
            },
        })
        return node

    return grow(rows, list(features), 0)


# ======================================================================
# 三、预测与规则
# ======================================================================
def predict(node, evidence):
    """沿树走到叶子完成分类；遇到缺失/未见取值时回退当前节点多数类。"""
    path = []
    while not node.get("leaf", True):
        feature = node["feature"]
        value = evidence.get(feature)
        child = node["children"].get(value)
        step = {"feature": feature, "value": value,
                "fallback": child is None,
                "node_label": node["label"], "node_n": node["n"]}
        path.append(step)
        if child is None:
            break
        node = child
    confidence = node["counts"][node["label"]] / node["n"]
    return {
        "label": node["label"],
        "path": path,
        "counts": node["counts"],
        "n": node["n"],
        "confidence": confidence,
        "fallback": bool(path and path[-1]["fallback"]),
    }


def extract_rules(node, conditions=()):
    """把每一条「根 → 叶」路径变成一条 IF–THEN 规则。

    规则的覆盖数 n 是到达该叶的训练样本数；
    置信度是其中多数类的比例（训练频率，不是临床确诊概率）。
    """
    if node.get("leaf", True):
        return [{
            "conditions": list(conditions),
            "label": node["label"],
            "n": node["n"],
            "confidence": node["counts"][node["label"]] / node["n"],
            "counts": dict(node["counts"]),
        }]
    out = []
    for value, child in node["children"].items():
        out.extend(extract_rules(child, conditions + ((node["feature"], value),)))
    return out


def tree_size(node):
    """节点数 / 叶子数 / 最大深度（根到叶的边数）。"""
    if node.get("leaf", True):
        return {"nodes": 1, "leaves": 1, "depth": 0}
    children = [tree_size(child) for child in node["children"].values()]
    return {
        "nodes": 1 + sum(child["nodes"] for child in children),
        "leaves": sum(child["leaves"] for child in children),
        "depth": 1 + max(child["depth"] for child in children),
    }


def feature_usage(node, depth=0, usage=None):
    """统计每个特征在树的第几层被用到，用于分析「知识怎么被表示」。"""
    usage = {} if usage is None else usage
    if node.get("leaf", True):
        return usage
    feature = node["feature"]
    usage.setdefault(feature, []).append(depth)
    for child in node["children"].values():
        feature_usage(child, depth + 1, usage)
    return usage


def tree_to_dict(node):
    """转成 JSON 可序列化的结构（叶子里带分布和置信度）。"""
    out = {
        "label": node["label"],
        "n": node["n"],
        "counts": node["counts"],
    }
    if node.get("leaf", True):
        out["leaf"] = True
        out["confidence"] = node["counts"][node["label"]] / node["n"]
    else:
        out["leaf"] = False
        out["feature"] = node["feature"]
        out["gain"] = round(node["gain"], 6)
        out["children"] = {
            str(value): tree_to_dict(child) for value, child in node["children"].items()
        }
    return out
