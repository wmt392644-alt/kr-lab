# -*- coding: utf-8 -*-
"""把所有结果整理成 JSON 可序列化的结构（报告生成和 HTML 报告共用）。"""
import json
import os
import time
from pathlib import Path

from src import bayes, cases, evaluate, loader, tree

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
OUTPUTS.mkdir(exist_ok=True)
NOTICE = "仅用于教学，不构成医疗建议或临床决策依据。"


def export_network(network):
    """把网络转成 JSON（CPT 的元组键拼成字符串）。"""
    out = {}
    for name, node in network.items():
        cpt = {}
        for key, probability in node["cpt"].items():
            cpt["|".join(str(value) for value in key)] = round(probability, 6)
        out[name] = {
            "parents": list(node["parents"]),
            "domain": [str(value) for value in node["domain"]],
            "cpt": cpt,
        }
    return out


def export_tree(decision_tree):
    return tree.tree_to_dict(decision_tree)


def verify_implementation(network, features, verbose=True):
    """实现正确性校验：变量消元 vs 枚举法（独立 oracle）+ 消元顺序对比。"""
    feature_keys = list(features)
    evidence_sets = [
        ("单一证据", {feature_keys[4]: 1}),
        ("四条证据", {feature_keys[4]: 1, feature_keys[0]: 1,
                       feature_keys[2]: 0, feature_keys[3]: 1}),
        ("半量证据", {key: (index % 2) for index, key in enumerate(feature_keys[:8])}),
    ]
    rows = []
    for name, evidence in evidence_sets:
        started = time.perf_counter()
        ve = bayes.variable_elimination(network, bayes.DISEASE, evidence)
        ve_sec = time.perf_counter() - started
        started = time.perf_counter()
        enum_posterior, _ = bayes.enumerate_posterior(network, bayes.DISEASE, evidence)
        enum_sec = time.perf_counter() - started
        diff = max(abs(a[1] - b[1]) for a, b in zip(ve["posterior"], enum_posterior))
        rows.append({
            "name": name,
            "evidence": evidence,
            "ve_ms": ve_sec * 1000,
            "enum_ms": enum_sec * 1000,
            "max_posterior_diff": diff,
            "ve_top": ve["posterior"][0][0],
            "enum_top": enum_posterior[0][0],
            "speedup": (enum_sec / ve_sec) if ve_sec else None,
        })
    order = bayes.compare_orders(network, bayes.DISEASE, evidence_sets[1][1])
    if verbose:
        for row in rows:
            print("  校验 %-6s: VE %6.3f ms vs 枚举 %7.1f ms，最大后验差 %.2e，加速 %.0f×"
                  % (row["name"], row["ve_ms"], row["enum_ms"], row["max_posterior_diff"],
                     row["speedup"] or 0))
        print("  消元顺序：%s 与 %s 的 top1 %s" % (
            order["runs"][0]["name"], order["runs"][1]["name"],
            "一致" if order["same_top1"] else "不一致"))
    return {"ve_enum": rows, "order": order}


def build_all(verbose=True):
    """加载数据 → 选参 → 重训 → 测试集评估 → 病例挑选 → 实现校验。"""
    data = {}
    data["train"], data["test"], features, labels = loader.load_dataset()
    data["features"] = features
    data["labels"] = labels
    data["dataset"] = loader.describe_dataset(data["train"], data["test"], features, labels)

    if verbose:
        print("[1/5] 数据：train=%d, test=%d, 特征=%d（+年龄/性别）, 类别=%d"
              % (len(data["train"]), len(data["test"]), len(features), len(labels)))

    started = time.perf_counter()
    evaluation = evaluate.run_full_evaluation(data["train"], data["test"],
                                              features, labels, verbose=verbose)
    data["evaluation"] = evaluation
    data["models_raw"] = evaluation.pop("models_raw")
    data["predict_fns"] = evaluation.pop("predict_fns")

    network = data["models_raw"]["network"]
    decision_tree = data["models_raw"]["tree"]

    if verbose:
        print("[2/5] 模型已训练：BN %d 节点，决策树 %d 节点"
              % (len(network), tree.tree_size(decision_tree)["nodes"]))

    analyzed = cases.analyze_test_cases(data["test"], network, decision_tree, features, labels)
    picked = cases.pick_cases(analyzed)
    data["case_analysis"] = analyzed
    data["cases"] = picked
    data["case_summary"] = cases.summarize_cases(picked)
    if verbose:
        print("[3/5] 病例分型：典型 %d / 非典型 %d / 混淆 %d"
              % (sum(1 for c in picked if c["case_type"] == "典型"),
                 sum(1 for c in picked if c["case_type"] == "非典型"),
                 sum(1 for c in picked if c["case_type"] == "混淆")))

    # 两个「完整过程」病例：典型里后验最高的 + 混淆里模型分歧最大的。
    # 为了让变量消元真正有「隐藏变量」可消，每个病例额外把一部分证据设为未观测。
    feature_keys = list(features)
    typical = [c for c in picked if c["case_type"] == "典型"]
    confusing = [c for c in picked if c["case_type"] == "混淆"]
    full_cases = []
    if typical:
        full_cases.append(cases.full_process(typical[0], network, decision_tree,
                                             features, labels, hide=feature_keys[2:7]))
    if confusing:
        confusing.sort(key=lambda c: (c["agree"], abs(c["bn_top_prob"] - c["dt_confidence"])))
        full_cases.append(cases.full_process(confusing[0], network, decision_tree,
                                             features, labels, hide=feature_keys[4:10]))
    data["full_cases"] = full_cases

    # 反事实：把某个典型病例的 3 个阳性证据改成未观测，看后验变化
    if typical:
        positives = [key for key, value in typical[0]["evidence"].items() if value == 1]
        data["counterfactual"] = cases.counterfactual(
            typical[0], network, features, labels, hide=positives[:3])

    if verbose:
        print("[4/5] 完整过程病例 %d 个，反事实对照 1 组" % len(full_cases))

    data["verification"] = verify_implementation(network, features, verbose=verbose)
    if verbose:
        print("[5/5] 实现校验完成。")
    return data


def to_jsonable(data):
    """只保留能写进 JSON 的部分。"""
    out = {
        "notice": NOTICE,
        "dataset": data["dataset"],
        "features": data["features"],
        "labels": data["labels"],
        "evaluation": data["evaluation"],
        "network": export_network(data["models_raw"]["network"]),
        "tree": export_tree(data["models_raw"]["tree"]),
        "baseline_tree": export_tree(data["models_raw"]["baseline_tree"]),
        "rules": tree.extract_rules(data["models_raw"]["tree"]),
        "feature_usage": tree.feature_usage(data["models_raw"]["tree"]),
        "cases": data["case_summary"],
        "verification": data["verification"],
        "full_cases": [
            {
                "id": item["id"],
                "case_type": item["case_type"],
                "gold": item["gold"],
                "hidden": item["hidden"],
                "evidence_full": item["evidence_full"],
                "evidence_partial": item["evidence_partial"],
                "demographics": item["demographics"],
                "posterior": item["elimination"]["posterior"],
                "full_evidence_posterior": item["full_evidence_posterior"],
                "normalizer": item["elimination"]["normalizer"],
                "order_compare": item["order_compare"],
                "elimination_trace": item["elimination"]["trace"],
                "dt_prediction": item["dt_prediction"],
            }
            for item in data["full_cases"]
        ],
        "counterfactual": data.get("counterfactual"),
    }
    return out


def save_json(data, filename="results.json"):
    path = OUTPUTS / filename
    payload = to_jsonable(data)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def save_raw_json(data, filename="cases_raw.json"):
    """病例逐条分析结果（数据量大，单独存）。"""
    path = OUTPUTS / filename
    path.write_text(json.dumps(data["case_analysis"], ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return path


def main():
    import argparse
    import contextlib
    import io

    parser = argparse.ArgumentParser(description="知识表达与推理实验：贝叶斯网络 + 决策树")
    parser.add_argument("--all", action="store_true",
                        help="训练 + 评估 + 病例 + 图表 + HTML 报告（一条命令跑完）")
    parser.add_argument("--quiet", action="store_true", help="少打印一些过程")
    parser.add_argument("--github", default="", help="GitHub 仓库链接（写进 HTML 报告）")
    parser.add_argument("--no-charts", action="store_true", help="跳过 matplotlib 图表")
    args = parser.parse_args()

    log = io.StringIO()
    if args.all:
        with contextlib.redirect_stdout(log):
            data = build_all(verbose=not args.quiet)
        text = log.getvalue()
        print(text)
        print("结果已写入：", save_json(data), save_raw_json(data))
        if not args.no_charts:
            try:
                import charts
                charts.make_all(data, terminal_log=text)
            except ImportError as error:
                print("跳过图表（需要 matplotlib）：", error)
        try:
            import report_html
            print("HTML 报告：", report_html.build(data, github_url=args.github))
        except Exception as error:  # noqa: BLE001
            print("HTML 报告生成失败：", error)
    else:
        data = build_all(verbose=not args.quiet)
        print("结果已写入：", save_json(data), save_raw_json(data))
        print("提示：加 --all 可以一次生成图表和 HTML 报告。")


if __name__ == "__main__":
    main()
