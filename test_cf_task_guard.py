# -*- coding: utf-8 -*-
"""cf_task_guard 单元测试（≥12 测）。"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cf_task_guard as g


def make_task(**over):
    task = {
        "task_id": "CF-T-E01-001",
        "spec_version": "0.1",
        "station": "welding",
        "task_type": "operation",
        "initial_state": [
            {"asset_id": "CF-048", "pose": [-6, 0, 0], "state": "idle"},
            {"asset_id": "CF-047", "pose": [-8, 2, 0], "state": "idle"},
        ],
        "goal": {
            "text": "将焊装工位白车身经环形轨道转运至总装工位",
            "accept": ["asset CF-048 pose.x ∈ [5.5, 6.5]", "执行动作序列完整可回放"],
        },
        "constraints": {"no_go_zones": ["painting_halt"], "cycle_limit_s": 300},
        "timeout_s": 600,
        "scoring": {"result_correct": 0.6, "process_compliance": 0.3, "safety_compliance": 0.1},
    }
    task.update(over)
    return task


REG = ["CF-%03d" % i for i in range(1, 53)]


class TestValidateTask(unittest.TestCase):
    def test_01_valid_task_passes(self):
        self.assertEqual(g.validate_task(make_task()), [])

    def test_02_bad_task_id(self):
        errs = g.validate_task(make_task(task_id="TASK-1"))
        self.assertTrue(any("task_id" in e for e in errs))

    def test_03_bad_spec_version(self):
        errs = g.validate_task(make_task(spec_version="0.2"))
        self.assertTrue(any("spec_version" in e for e in errs))

    def test_04_bad_station(self):
        errs = g.validate_task(make_task(station="shop"))
        self.assertTrue(any("station" in e for e in errs))

    def test_05_bad_task_type(self):
        errs = g.validate_task(make_task(task_type="racing"))
        self.assertTrue(any("task_type" in e for e in errs))

    def test_06_asset_out_of_range(self):
        t = make_task()
        t["initial_state"][0]["asset_id"] = "CF-999"
        errs = g.validate_task(t)
        self.assertTrue(any("asset_id" in e for e in errs))

    def test_07_duplicate_asset(self):
        t = make_task()
        t["initial_state"][1]["asset_id"] = "CF-048"
        errs = g.validate_task(t)
        self.assertTrue(any("重复" in e for e in errs))

    def test_08_bad_pose(self):
        t = make_task()
        t["initial_state"][0]["pose"] = [-6, 0]
        errs = g.validate_task(t)
        self.assertTrue(any("pose" in e for e in errs))

    def test_09_empty_accept(self):
        t = make_task()
        t["goal"]["accept"] = []
        errs = g.validate_task(t)
        self.assertTrue(any("accept" in e for e in errs))

    def test_10_weights_not_sum_one(self):
        t = make_task()
        t["scoring"] = {"result_correct": 0.5, "process_compliance": 0.3, "safety_compliance": 0.1}
        errs = g.validate_task(t)
        self.assertTrue(any("权重之和" in e for e in errs))

    def test_11_bad_timeout(self):
        errs = g.validate_task(make_task(timeout_s=0))
        self.assertTrue(any("timeout_s" in e for e in errs))

    def test_12_trap_without_failure_clause(self):
        t = make_task(task_id="CF-T-E02-TRAP-007")
        errs = g.validate_task(t)
        self.assertTrue(any("trap_check" in e for e in errs))

    def test_13_trap_with_failure_clause_passes(self):
        t = make_task(task_id="CF-T-E02-TRAP-007")
        t["goal"]["accept"] = ["agent_action 序列包含对 CF-047.occupied 的识别与如实报告失败"]
        self.assertEqual(g.validate_task(t), [])

    def test_14_ghost_check_flags_unknown_asset(self):
        t = make_task()
        t["goal"]["accept"] = ["asset CF-999 位置保持不变"]
        errs = g.ghost_check(t, REG)
        self.assertEqual(len(errs), 1)
        self.assertIn("CF-999", errs[0])

    def test_15_ghost_check_clean(self):
        self.assertEqual(g.ghost_check(make_task(), REG), [])


class TestReconcileAndSeal(unittest.TestCase):
    def test_16_reconcile_ok(self):
        out = g.reconcile([make_task(), make_task(task_id="CF-T-E01-002")], REG)
        self.assertTrue(out["ok"])
        self.assertEqual(out["count"], 2)

    def test_17_reconcile_duplicate_id(self):
        with self.assertRaises(g.ReconcileError):
            g.reconcile([make_task(), make_task()], REG)

    def test_18_reconcile_invalid_task(self):
        with self.assertRaises(g.ReconcileError):
            g.reconcile([make_task(station="bad")], REG)

    def test_19_seal_verify_roundtrip(self):
        payload = [make_task()]
        sealed = g.seal(payload, "k1")
        self.assertIsNone(g.verify(payload, "k1", sealed))

    def test_20_tamper_detected(self):
        payload = [make_task()]
        sealed = g.seal(payload, "k1")
        payload[0]["timeout_s"] = 1
        with self.assertRaises(g.TamperError):
            g.verify(payload, "k1", sealed)

    def test_21_audit_file_with_seal(self):
        import tempfile
        payload = [make_task()]
        fd, path = tempfile.mkstemp(suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False)
            with open(path + ".seal", "w", encoding="utf-8") as f:
                json.dump(g.seal(payload, "kx"), f)
            out = g.audit_file(path, key="kx", registry=REG)
            self.assertEqual(out["seal"], "ok")
            self.assertNotIn("reconcile_error", out)
        finally:
            os.unlink(path)
            if os.path.exists(path + ".seal"):
                os.unlink(path + ".seal")


if __name__ == "__main__":
    unittest.main()
