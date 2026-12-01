# -*- coding: utf-8 -*-
"""贝叶斯网络：从训练计数估计 CPT，用因子 + 变量消元做精确推理。

模型结构（知识表示）：
    17 个节点 = 1 个五值疾病类别节点 Disease + 16 个二值观测节点
    每条边都是 Disease -> 证据节点，即条件独立的朴素贝叶斯结构。
    它不是多个可共病疾病节点组成的网络；这一点在报告里有专门的「简化说明」。

推理：
    * 变量消元（variable elimination）：把 CPT 转成因子，按给定顺序逐个
      相乘再求和消元，得到 P(查询变量 | 证据)。
    * 枚举法（enumerate_posterior）：直接对联合分布求和，速度慢但结果精确，
      用作变量消元实现的独立校验（oracle）。

本模块只用 Python 标准库。
"""
import math
import time
from collections import Counter, defaultdict
from functools import reduce

DISEASE = "Disease"


# ======================================================================
# 一、知识表示：节点与 CPT
# ======================================================================
def estimate_network(rows, features, labels, alpha=1.0):
    """用训练集的计数 + 拉普拉斯平滑估计每个节点的 CPT。

    参数
    ----
    rows      : 训练记录（每条含 x 与 label）
    features  : 二元特征名列表（不含 age / sex，与课件一致）
    labels    : 疾病代码列表，决定 Disease 的取值域
    alpha     : 平滑系数（>=0，默认 1.0 防止零概率）

    返回 network：{节点名: {"parents": (...), "domain": (...), "cpt": {取值元组: 概率}}}
    """
    if not rows:
        raise ValueError("训练集为空")
    if alpha <= 0:
        raise ValueError("平滑系数 alpha 必须为正数")

    totals = Counter(row["label"] for row in rows)
    positives = Counter(
        (row["label"], feature) for row in rows for feature in features
        if row["x"][feature] == 1
    )
    n_rows = len(rows)
    n_labels = len(labels)

    # 根节点：疾病先验 P(Disease = d)，加 alpha 平滑
    prior = {
        (label,): (totals[label] + alpha) / (n_rows + alpha * n_labels)
        for label in labels
    }
    network = {DISEASE: {"parents": (), "domain": tuple(labels), "cpt": prior}}

    # 证据节点：P(feature = 1 | Disease = d)，用「阳性计数 / 该病总计数」估计
    for feature in features:
        cpt = {}
        for label in labels:
            # 分子加 alpha、分母加 2*alpha，保证「是 / 否」两个概率和为 1
            p_yes = (positives[label, feature] + alpha) / (totals[label] + 2 * alpha)
            cpt[(label, 0)] = 1.0 - p_yes
            cpt[(label, 1)] = p_yes
        network[feature] = {"parents": (DISEASE,), "domain": (0, 1), "cpt": cpt}
    return network


def network_summary(network):
    """导出网络的节点/父节点/取值域/CPT 摘要，方便写进报告。"""
    summary = {
        "n_nodes": len(network),
        "nodes": [
            {
                "node": name,
                "parents": list(node["parents"]) or ["（根节点）"],
                "domain": list(node["domain"]),
                "cpt_entries": len(node["cpt"]),
            }
            for name, node in network.items()
        ],
    }
    return summary


def cpt_matrix(network, labels, features):
    """把 16 个证据节点的 CPT 整理成「疾病 × 特征」的阳性概率矩阵。"""
    matrix = {}
    for feature in features:
        cpt = network[feature]["cpt"]
        matrix[feature] = {label: cpt[(label, 1)] for label in labels}
    return matrix


# ======================================================================
# 二、因子运算（变量消元的基础）
# ======================================================================
class Factor(object):
    """离散因子：scope 是列名顺序，table 把「各列取值元组」映射到权重。"""

    __slots__ = ("scope", "table")

    def __init__(self, scope, table):
        self.scope = tuple(scope)
        self.table = dict(table)

    def restrict(self, evidence):
        """把已观测变量固定成证据值（删掉这些列）。"""
        fixed = [(i, evidence[key]) for i, key in enumerate(self.scope) if key in evidence]
        remaining = [i for i, value in enumerate(self.scope) if value not in evidence]
        scope = tuple(self.scope[i] for i in remaining)
        table = {}
        for values, weight in self.table.items():
            if all(values[i] == value for i, value in fixed):
                table[tuple(values[i] for i in remaining)] = weight
        return Factor(scope, table)

    def multiply(self, other):
        """两张因子相乘：共享变量取相同值的行才能相乘。"""
        common = [(i, other.scope.index(key)) for i, key in enumerate(self.scope)
                  if key in other.scope]
        extra = [i for i, key in enumerate(other.scope) if key not in self.scope]
        scope = self.scope + tuple(other.scope[i] for i in extra)
        table = {}
        for a, weight_a in self.table.items():
            for b, weight_b in other.table.items():
                if all(a[i] == b[j] for i, j in common):
                    table[a + tuple(b[i] for i in extra)] = weight_a * weight_b
        return Factor(scope, table)

    def sum_out(self, variable):
        """对某一列求和（边缘化该变量）。"""
        index = self.scope.index(variable)
        scope = self.scope[:index] + self.scope[index + 1:]
        table = defaultdict(float)
        for values, weight in self.table.items():
            table[values[:index] + values[index + 1:]] += weight
        return Factor(scope, dict(table))

    def copy(self):
        return Factor(self.scope, self.table)

    def __repr__(self):
        return "Factor(scope=%r, rows=%d)" % (self.scope, len(self.table))


def factors_from_network(network, evidence):
    """把每个 CPT 转成「已代入证据」的因子。"""
    factors = []
    for name, node in network.items():
        scope = node["parents"] + (name,)
        factor = Factor(scope, node["cpt"]).restrict(evidence)
        factors.append(factor)
    return factors


# ======================================================================
# 三、精确推理：变量消元
# ======================================================================
def default_hidden_order(network, query, evidence):
    """默认消元顺序：按网络里的节点顺序（Disease 之外、非查询、非证据）。"""
    return [key for key in network if key != query and key not in evidence]


def variable_elimination(network, query, evidence, order=None, collect_steps=True):
    """变量消元：返回后验、归一化常数和消元过程记录。

    参数
    ----
    network  : estimate_network 的结果
    query    : 查询变量（本实验固定为 "Disease"）
    evidence : {变量: 取值}，未观测的变量不要放进来
    order    : 隐藏变量的消元顺序；None 表示用网络顺序
    """
    if query not in network:
        raise ValueError("查询变量不在网络里")
    if query in evidence:
        raise ValueError("查询变量不能同时作为证据")
    for key, value in evidence.items():
        if key not in network or value not in network[key]["domain"]:
            raise ValueError("非法证据：%s=%r" % (key, value))

    hidden = default_hidden_order(network, query, evidence)
    order = list(hidden) if order is None else list(order)
    if len(order) != len(hidden) or set(order) != set(hidden):
        raise ValueError("消元顺序必须恰好包含全部隐藏变量各一次")

    factors = factors_from_network(network, evidence)
    trace = []
    multiply_rows_total = 0
    max_factor_rows = max(len(f.table) for f in factors)

    for variable in order:
        bucket = [factor for factor in factors if variable in factor.scope]
        if not bucket:
            continue
        product = reduce(lambda left, right: left.multiply(right), bucket)
        multiply_rows_total += len(product.table)
        result = product.sum_out(variable)
        max_factor_rows = max(max_factor_rows, len(product.table), len(result.table))
        if collect_steps:
            trace.append({
                "variable": variable,
                "input_scopes": [list(f.scope) for f in bucket],
                "product_rows": len(product.table),
                "result_scope": list(result.scope),
                "result_rows": len(result.table),
                "result_top": [
                    {"values": list(values), "weight": round(weight, 6)}
                    for values, weight in sorted(result.table.items(),
                                                 key=lambda kv: -kv[1])[:5]
                ],
            })
        factors = [factor for factor in factors if variable not in factor.scope]
        factors.append(result)

    final = reduce(lambda left, right: left.multiply(right), factors)
    normalizer = sum(final.table.values())
    if normalizer <= 0:
        raise ValueError("证据的联合概率为 0，后验无定义")
    posterior = [
        (value, final.table.get((value,), 0.0) / normalizer)
        for value in network[query]["domain"]
    ]
    posterior.sort(key=lambda item: -item[1])
    return {
        "query": query,
        "evidence": dict(evidence),
        "posterior": [[value, probability] for value, probability in posterior],
        "normalizer": normalizer,
        "order": order,
        "trace": trace,
        "stats": {
            "n_factors": len(factors_from_network(network, evidence)),
            "product_rows_total": multiply_rows_total,
            "max_factor_rows": max_factor_rows,
            "n_hidden": len(hidden),
        },
    }


def top_label(posterior):
    """取后验里的最大类别。"""
    return posterior[0][0]


# ======================================================================
# 四、枚举法（独立校验用）
# ======================================================================
def enumerate_posterior(network, query, evidence, max_combinations=2000000):
    """直接用联合分布求和（枚举所有隐藏变量组合），作为变量消元的校验。

    仅适合小网络：本网络隐藏变量最多 16 个二值节点 × 1 个五值疾病节点，
    最多 5 × 2^16 = 327 680 种组合，可以接受。
    """
    hidden = [key for key in network if key != query and key not in evidence]
    sizes = [len(network[key]["domain"]) for key in hidden]
    total = 1
    for size in sizes:
        total *= size
    if total * len(network[query]["domain"]) > max_combinations:
        raise ValueError("组合数过大，枚举法不适用")

    domains = [network[key]["domain"] for key in hidden]
    totals = {value: 0.0 for value in network[query]["domain"]}
    indices = [0] * len(hidden)

    def value_of(key):
        """取某个非查询变量的当前取值：证据变量用证据值，隐藏变量用枚举下标。"""
        if key in evidence:
            return evidence[key]
        position = hidden.index(key)
        return domains[position][indices[position]]

    def joint_weight(query_value):
        weight = network[query]["cpt"][(query_value,)]
        for key, node in network.items():
            if key == query:
                continue
            value = value_of(key)
            parents = node["parents"]
            parent_values = tuple(query_value if p == query else value_of(p) for p in parents)
            weight *= node["cpt"][parent_values + (value,)]
        return weight

    while True:
        for query_value in network[query]["domain"]:
            totals[query_value] += joint_weight(query_value)
        # 手动进位，遍历所有隐藏变量组合
        position = len(hidden) - 1
        while position >= 0:
            indices[position] += 1
            if indices[position] < sizes[position]:
                break
            indices[position] = 0
            position -= 1
        if position < 0:
            break

    normalizer = sum(totals.values())
    if normalizer <= 0:
        raise ValueError("证据的联合概率为 0，后验无定义")
    posterior = sorted(
        ((value, weight / normalizer) for value, weight in totals.items()),
        key=lambda item: -item[1],
    )
    return [[value, probability] for value, probability in posterior], normalizer


# ======================================================================
# 五、消元顺序对比
# ======================================================================
def compare_orders(network, query, evidence):
    """对比默认顺序与逆序的耗时和中间因子大小。"""
    hidden = default_hidden_order(network, query, evidence)
    results = []
    for name, order in (("网络顺序", hidden), ("逆顺序", list(reversed(hidden)))):
        started = time.perf_counter()
        result = variable_elimination(network, query, evidence, order=order)
        elapsed = time.perf_counter() - started
        results.append({
            "name": name,
            "order": order,
            "elapsed_sec": elapsed,
            "product_rows_total": result["stats"]["product_rows_total"],
            "max_factor_rows": result["stats"]["max_factor_rows"],
            "posterior": result["posterior"],
        })
    same = results[0]["posterior"][0][0] == results[1]["posterior"][0][0]
    return {"same_top1": same, "runs": results}
