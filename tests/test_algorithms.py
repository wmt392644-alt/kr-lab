# -*- coding: utf-8 -*-
"""算法自测：验证 CPT、变量消元、决策树规则这几件事没写错。

运行：python -m unittest discover -s tests -v
（只用标准库 unittest，不装第三方测试框架）
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import bayes, loader, tree  # noqa: E402


class TestData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train, cls.test, cls.features, cls.labels = loader.load_dataset()
        cls.network = bayes.estimate_network(cls.train, cls.features, cls.labels)

    def test_dataset_size(self):
        self.assertEqual(len(self.train), 4000)
        self.assertEqual(len(self.test), 1000)
        self.assertEqual(len(self.features), 16)
        self.assertEqual(len(self.labels), 5)

    def test_rows_are_valid(self):
        for row in self.train[:100]:
            self.assertIn(row["label"], self.labels)
            for key in self.features:
                self.assertIn(row["x"][key], (0, 1))


class TestBayesNetwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train, cls.test, cls.features, cls.labels = loader.load_dataset()
        cls.network = bayes.estimate_network(cls.train, cls.features, cls.labels)

    def test_cpt_normalized(self):
        """每个节点在父节点每个取值下，子节点取值的概率之和必须为 1。"""
        for name, node in self.network.items():
            if name == bayes.DISEASE:
                self.assertAlmostEqual(sum(node["cpt"].values()), 1.0, places=9)
                continue
            for label in self.labels:
                total = node["cpt"][(label, 0)] + node["cpt"][(label, 1)]
                self.assertAlmostEqual(total, 1.0, places=9)

    def test_ve_matches_enumeration(self):
        """变量消元与枚举法的后验必须一致（这是实现正确性的核心校验）。"""
        evidence_sets = [
            {list(self.features)[4]: 1},
            {list(self.features)[4]: 1, list(self.features)[0]: 0},
            {list(self.features)[0]: 1, list(self.features)[2]: 1,
             list(self.features)[5]: 0, list(self.features)[7]: 1},
        ]
        for evidence in evidence_sets:
            ve = bayes.variable_elimination(self.network, bayes.DISEASE, evidence)
            enum_posterior, _ = bayes.enumerate_posterior(
                self.network, bayes.DISEASE, evidence)
            for (value_a, prob_a), (value_b, prob_b) in zip(
                    sorted(ve["posterior"]), sorted(enum_posterior)):
                self.assertEqual(value_a, value_b)
                self.assertAlmostEqual(prob_a, prob_b, places=9)

    def test_illegal_evidence_rejected(self):
        with self.assertRaises(ValueError):
            bayes.variable_elimination(self.network, bayes.DISEASE, {"不存在": 1})
        with self.assertRaises(ValueError):
            bayes.variable_elimination(self.network, bayes.DISEASE, {"E_201": 7})

    def test_posterior_sums_to_one(self):
        evidence = {list(self.features)[0]: 1, list(self.features)[1]: 1}
        result = bayes.variable_elimination(self.network, bayes.DISEASE, evidence)
        self.assertAlmostEqual(sum(prob for _, prob in result["posterior"]), 1.0, places=9)


class TestDecisionTree(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train, cls.test, cls.features, cls.labels = loader.load_dataset()
        cls.all_features = dict(cls.features, age="年龄段", sex="性别")
        cls.tree = tree.build_tree(cls.train, cls.all_features, max_depth=4, min_leaf=8)

    def test_tree_complexity(self):
        size = tree.tree_size(self.tree)
        self.assertGreater(size["nodes"], 1)
        self.assertLessEqual(size["depth"], 4)

    def test_rules_cover_training_rows(self):
        """所有 IF–THEN 规则的覆盖样本数之和应等于整棵树的训练样本数。"""
        rules = tree.extract_rules(self.tree)
        self.assertEqual(sum(rule["n"] for rule in rules), len(self.train))
        for rule in rules:
            self.assertGreaterEqual(rule["confidence"], 0.0)
            self.assertLessEqual(rule["confidence"], 1.0)

    def test_predict_returns_known_label(self):
        for row in self.test[:50]:
            prediction = tree.predict(self.tree, row["x"])
            self.assertIn(prediction["label"], self.labels)

    def test_fallback_on_missing_feature(self):
        """遇到未知 / 缺失取值时应该回退到当前节点多数类，而不是崩溃。"""
        prediction = tree.predict(self.tree, {"age": "18–39", "sex": "男"})
        self.assertIn(prediction["label"], self.labels)
        self.assertTrue(prediction["fallback"])


if __name__ == "__main__":
    unittest.main()
