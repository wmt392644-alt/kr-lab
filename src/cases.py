# -*- coding: utf-8 -*-
"""挑选实验病例：覆盖「典型 / 非典型 / 混淆」三类，并生成完整推理过程。

分型规则（教学筛选，不是临床标注）：
    典型   : 两个模型都分对，贝叶斯最高后验 >= 0.85，决策树叶置信度 >= 0.7，
             且至少有 3 个症状/风险因素是「存在」的（证据充分、判断一致）。
    非典型 : 两个模型都分对，但贝叶斯最高后验 < 0.6（证据弱、后验不集中），
             或者观测到的阳性证据 <= 2 个。
    混淆   : 贝叶斯和决策树给出不同类别，或者至少有一个模型分错——
             用来观察「两种知识表示为什么不一定一致」以及错误长什么样。

注意：测试标签只用于事后评估和挑选病例，不参与任何训练或推理。
"""
import statistics

from . import bayes, tree
#: 挑选规则用到的阈值（写进报告，便于复现）
TYPICAL_MIN_POSTERIOR = 0.85
TYPICAL_MIN_LEAF_CONF = 0.70
TYPICAL_MIN_POSITIVE = 3
ATYPICAL_MAX_POSTERIOR = 0.60
ATYPICAL_MAX_POSITIVE = 2


def analyze_test_cases(test_rows, network, decision_tree, features, labels):
    """对测试集逐条推理一次，记录每条病例的分类结果与特征。"""
    analyzed = []
    for row in test_rows:
        binary_evidence = {key: row["x"][key] for key in features}
        result = bayes.variable_elimination(network, bayes.DISEASE, binary_evidence,
                                            collect_steps=False)
        posterior = result["posterior"]
        top_label, top_prob = posterior[0]
        second_prob = posterior[1][1] if len(posterior) > 1 else 0.0
        prediction = tree.predict(decision_tree, row["x"])
        positives = sum(1 for key in features if row["x"][key] == 1)
        analyzed.append({
            "id": row["id"],
            "gold": row["label"],
            "evidence": {key: row["x"][key] for key in features},
            "demographics": {"age": row["x"]["age"], "sex": row["x"]["sex"]},
            "posterior": posterior,
            "bn_top": top_label,
            "bn_top_prob": top_prob,
            "bn_margin": top_prob - second_prob,
            "dt_top": prediction["label"],
            "dt_confidence": prediction["confidence"],
            "dt_path": prediction["path"],
            "dt_fallback": prediction["fallback"],
            "n_positive": positives,
            "bn_correct": top_label == row["label"],
            "dt_correct": prediction["label"] == row["label"],
            "agree": top_label == prediction["label"],
        })
    return analyzed


def classify_case(case):
    """按规则给病例分型。"""
    both_correct = case["bn_correct"] and case["dt_correct"]
    if both_correct and case["bn_top_prob"] >= TYPICAL_MIN_POSTERIOR \
            and case["dt_confidence"] >= TYPICAL_MIN_LEAF_CONF \
            and case["n_positive"] >= TYPICAL_MIN_POSITIVE:
        return "典型"
    if both_correct and (case["bn_top_prob"] < ATYPICAL_MAX_POSTERIOR
                         or case["n_positive"] <= ATYPICAL_MAX_POSITIVE):
        return "非典型"
    if not case["agree"] or not case["bn_correct"] or not case["dt_correct"]:
        return "混淆"
    return None


def pick_cases(analyzed, counts=("典型", 3, "非典型", 3, "混淆", 4)):
    """从分析结果里按分型挑病例。

    挑选原则：
    * 每个分型内部尽量覆盖不同的真实类别（别让 10 条全是一个病）；
    * 典型：后验越集中越优先；非典型：后验越分散、阳性证据越少越优先；
    * 混淆：优先「两模型分歧」的，再补「至少一个模型分错」的，
      并且尽量保证里面有一条「两个模型都分错」的病例。
    """
    wanted = {counts[i]: counts[i + 1] for i in range(0, len(counts), 2)}
    buckets = {case_type: [] for case_type in wanted}
    for case in analyzed:
        case_type = classify_case(case)
        if case_type in buckets:
            buckets[case_type].append(case)

    buckets["典型"].sort(key=lambda c: (-c["bn_top_prob"], -c["dt_confidence"]))
    buckets["非典型"].sort(key=lambda c: (c["bn_top_prob"], c["n_positive"]))
    buckets["混淆"].sort(key=lambda c: (c["agree"], c["bn_correct"] and c["dt_correct"],
                                       -abs(c["bn_top_prob"] - c["dt_confidence"])))

    def diverse(bucket, number):
        """先保证真实类别不重复，再补足数量。"""
        chosen, seen = [], set()
        for case in bucket:
            if len(chosen) >= number:
                break
            if case["gold"] not in seen:
                chosen.append(case)
                seen.add(case["gold"])
        for case in bucket:
            if len(chosen) >= number:
                break
            if case not in chosen:
                chosen.append(case)
        return chosen

    picked = []
    for case_type, number in wanted.items():
        bucket = buckets[case_type]
        if case_type == "混淆":
            # 先塞一条「两个模型都错」的（如果有），让报告能看到真正的错误案例
            both_wrong = [c for c in bucket if not c["bn_correct"] and not c["dt_correct"]]
            chosen = []
            if both_wrong:
                chosen.append(both_wrong[0])
            for case in diverse(bucket, number):
                if len(chosen) >= number:
                    break
                if case not in chosen:
                    chosen.append(case)
            picked.extend(chosen[:number])
        else:
            picked.extend(diverse(bucket, number))
    for case in picked:
        case["case_type"] = classify_case(case)
    return picked


def full_process(case, network, decision_tree, features, labels, hide=None):
    """给一个病例生成「完整推理过程」：贝叶斯消元逐步记录 + 决策树整条路径。

    为了真正展示变量消元（而不是只剩 16 个因子相乘），可以传入 hide 列表，
    把其中一部分证据设为「未观测」——这正是实际诊断里「某些检查没做」的情况。
    同时保留「完整证据下的后验」作为对照。

    这是 A 路线要求「至少两病例完整过程」的数据来源。
    """
    hide = list(hide or [])
    evidence_full = {key: case["evidence"][key] for key in features
                     if key in case["evidence"]}
    evidence_partial = {key: value for key, value in evidence_full.items()
                        if key not in hide}
    elimination = bayes.variable_elimination(network, bayes.DISEASE, evidence_partial)
    full_posterior = bayes.variable_elimination(
        network, bayes.DISEASE, evidence_full)["posterior"]
    order_compare = bayes.compare_orders(network, bayes.DISEASE, evidence_partial)
    prediction = tree.predict(decision_tree, dict(case["evidence"], **case["demographics"]))
    rules = tree.extract_rules(decision_tree)
    return {
        "id": case["id"],
        "case_type": case["case_type"],
        "gold": case["gold"],
        "hidden": hide,
        "evidence_full": evidence_full,
        "evidence_partial": evidence_partial,
        "demographics": case["demographics"],
        "elimination": elimination,
        "full_evidence_posterior": full_posterior,
        "order_compare": order_compare,
        "dt_prediction": prediction,
        "all_rules": rules,
    }


def counterfactual(case, network, features, labels, hide=None):
    """模拟「把部分证据改成未观测」：看后验怎么变（对照 playground 的交互）。"""
    evidence = {key: case["evidence"][key] for key in features}
    hide = hide or []
    for key in hide:
        evidence.pop(key, None)
    result = bayes.variable_elimination(network, bayes.DISEASE, evidence)
    return {
        "hidden": hide,
        "posterior": result["posterior"],
        "top": result["posterior"][0][0],
        "normalizer": result["normalizer"],
    }


def summarize_cases(cases):
    """给报告用的病例汇总表。"""
    rows = []
    for case in cases:
        rows.append({
            "id": case["id"],
            "case_type": case["case_type"],
            "gold": case["gold"],
            "evidence": case["evidence"],
            "demographics": case["demographics"],
            "posterior": case["posterior"],
            "bn_top": case["bn_top"],
            "bn_top_prob": round(case["bn_top_prob"], 4),
            "dt_top": case["dt_top"],
            "dt_confidence": round(case["dt_confidence"], 4),
            "n_positive": case["n_positive"],
            "agree": case["agree"],
            "bn_correct": case["bn_correct"],
            "dt_correct": case["dt_correct"],
        })
    return rows
