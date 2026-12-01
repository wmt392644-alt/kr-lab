# -*- coding: utf-8 -*-
"""读取 DDXPlus 课程教学子集，并把原始位掩码解码成「特征名 -> 取值」的字典。

数据文件格式（老师提供的 data/ddxplus.js）：
    window.DDXPLUS = { "meta": ..., "features": [{k, n}, ...],
                       "diseases": [{k, n}, ...],
                       "train": [[age, sex, label_index, mask], ...],
                       "test":  [[age, sex, label_index, mask], ...] }

* features：16 个二元症状/风险因素的编码（k）和中文名（n）
* diseases：5 种呼吸道疾病（k 是英文代码，n 是中文名）
* mask：16 位整数，第 bit 位为 1 表示第 bit 个特征「存在」，0 表示「不存在」
  （注意：这是本教学文件的约定，不等于临床上的「阴性」）
* age：岁数；sex：1 男 / 0 女

本模块只用 Python 标准库（json / pathlib）。
"""
import json
from pathlib import Path

#: 连续年龄在离散模型里的分箱（课件约定的固定分箱，不参与训练）
AGE_BINS = [
    (0, 18, "未成年"),
    (18, 40, "18–39"),
    (40, 65, "40–64"),
    (65, 200, "65+"),
]


def age_group(age):
    """把连续年龄映射到 4 个年龄段之一。"""
    for low, high, name in AGE_BINS:
        if low <= age < high:
            return name
    return "65+"


def load_dataset(path=None):
    """读取课程数据文件，返回 (train, test, binary_features, labels)。

    train / test 的每个元素是：
        {"id": 本地行号, "x": {特征名: 取值/年龄段/性别}, "label": 疾病代码}

    只解析 JSON 文本，不执行文件里的 JavaScript。
    """
    if path is None:
        path = Path(__file__).resolve().parents[1] / "data" / "ddxplus.js"
    source = Path(path).read_text(encoding="utf-8")
    _, found, payload = source.partition("window.DDXPLUS =")
    if not found:
        raise ValueError("没有在数据文件里找到 window.DDXPLUS 的 JSON 内容")
    raw = json.loads(payload.strip().removesuffix(";"))

    features = {item["k"]: item["n"] for item in raw["features"]}
    labels = {item["k"]: item["n"] for item in raw["diseases"]}
    label_keys = list(labels)  # 保持原文件顺序：索引 i 对应 labels[label_keys[i]]

    def decode(split):
        rows = []
        for index, (age, sex, label_index, mask) in enumerate(raw[split]):
            x = {key: (mask >> bit) & 1 for bit, key in enumerate(features)}
            x["age"] = age_group(age)
            x["sex"] = "男" if sex else "女"
            rows.append({
                "id": "%s-%d" % (split, index),
                "x": x,
                "label": label_keys[label_index],
            })
        return rows

    return decode("train"), decode("test"), features, labels


def describe_dataset(train, test, features, labels):
    """返回数据集的基本统计，供报告和命令行输出使用。"""
    from collections import Counter

    train_counts = Counter(row["label"] for row in train)
    test_counts = Counter(row["label"] for row in test)
    prevalence = {
        key: sum(1 for row in train if row["x"][key] == 1) / len(train)
        for key in features
    }
    return {
        "n_features": len(features),
        "n_labels": len(labels),
        "train_rows": len(train),
        "test_rows": len(test),
        "train_label_counts": {labels[k]: train_counts[k] for k in labels},
        "test_label_counts": {labels[k]: test_counts[k] for k in labels},
        "feature_prevalence": {features[k]: round(v, 4) for k, v in
                               sorted(prevalence.items(), key=lambda kv: -kv[1])},
        "age_counts": dict(Counter(row["x"]["age"] for row in train)),
        "sex_counts": dict(Counter(row["x"]["sex"] for row in train)),
    }
