# -*- coding: utf-8 -*-
"""examples/demo.py —— CyberForge 任务包守卫演示（路径自举）。"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import cf_task_guard as g

TASK = {
    "task_id": "CF-T-E01-001",
    "spec_version": "0.1",
    "station": "welding",
    "task_type": "operation",
    "initial_state": [{"asset_id": "CF-048", "pose": [-6, 0, 0], "state": "idle"}],
    "goal": {"text": "转运白车身至总装", "accept": ["asset CF-048 pose.x ∈ [5.5, 6.5]"]},
    "timeout_s": 600,
    "scoring": {"result_correct": 0.6, "process_compliance": 0.3, "safety_compliance": 0.1},
}

if __name__ == "__main__":
    print("validate:", g.validate_task(TASK) or "通过")
    print("reconcile:", g.reconcile([TASK], ["CF-%03d" % i for i in range(1, 53)]))
    sealed = g.seal(TASK, "demo")
    g.verify(TASK, "demo", sealed)
    print("seal/verify: ok")
