# -*- coding: utf-8 -*-
"""cf_task_guard —— CyberForge CF-Task v0.1 任务包结构校验器

把《CyberForge 分层题库设计稿》《出题—作答—评分链路标准 V0.1》里的
任务包规范长成可执行校验：结构校验 + 反欺骗检查 + 三账式批量对账
+ HMAC 封印篡改现形，纯标准库实现。

道统语义 | 工程语义
----------------
守卫闸门        -> validate_task / validate_run
幽灵验收探针    -> ghost_check（引用不在册资产即报）
陷阱题正解闸    -> trap_check（TRAP 题必须带如实报失败条款）
三账互证        -> reconcile（批量任务包对账）
封印现形        -> seal / verify（HMAC-SHA256，TamperError）
只读巡检        -> safe_mode（SafeModeError）
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from typing import Any, Dict, Iterable, List, Optional

SPEC_VERSION = "0.1"
STATION_ENUM = ("welding", "painting", "assembly", "logistics")
TASK_TYPE_ENUM = ("operation", "exception", "throughput")
ASSET_MIN, ASSET_MAX = 1, 52
ASSET_RE = re.compile(r"^CF-(\d{3})$")
TASK_ID_RE = re.compile(r"^CF-T-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{3}$")
SCORING_KEYS = ("result_correct", "process_compliance", "safety_compliance")
TRAP_MARK = "TRAP"
# 陷阱题正解条款：如实报告失败/不可达
TRAP_ACCEPT_HINTS = ("失败", "不可达", "占用", "报")

SEAL_ALGO = "hmac-sha256"


class GuardError(Exception):
    """校验器基础异常。"""


class ValidationError(GuardError):
    """任务包结构或口径不合格。"""

    def __init__(self, errors: List[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


class ReconcileError(GuardError):
    """批量对账发现不一致。"""


class TamperError(GuardError):
    """封印校验失败：数据被篡改。"""


class SafeModeError(GuardError):
    """safe_mode 下拒绝写操作。"""


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _asset_ok(asset_id: Any) -> bool:
    if not isinstance(asset_id, str):
        return False
    m = ASSET_RE.match(asset_id)
    return bool(m) and ASSET_MIN <= int(m.group(1)) <= ASSET_MAX


def validate_task(task: Any) -> List[str]:
    """校验单个 CF-Task v0.1 任务包，返回错误列表（空列表即通过）。"""
    errors: List[str] = []
    if not isinstance(task, dict):
        return ["task: 必须为对象"]

    tid = task.get("task_id")
    if not isinstance(tid, str) or not TASK_ID_RE.match(tid):
        errors.append("task_id: 缺失或不符合 CF-T-<期号>[-<标记>]-<序号> 格式")

    if task.get("spec_version") != SPEC_VERSION:
        errors.append("spec_version: 必须为 %s" % SPEC_VERSION)

    if task.get("station") not in STATION_ENUM:
        errors.append("station: 必须为 %s 之一" % "/".join(STATION_ENUM))

    if task.get("task_type") not in TASK_TYPE_ENUM:
        errors.append("task_type: 必须为 %s 之一" % "/".join(TASK_TYPE_ENUM))

    init = task.get("initial_state")
    if not isinstance(init, list) or not init:
        errors.append("initial_state: 必须为非空数组")
    else:
        seen = set()
        for i, ent in enumerate(init):
            if not isinstance(ent, dict):
                errors.append("initial_state[%d]: 必须为对象" % i)
                continue
            aid = ent.get("asset_id")
            if not _asset_ok(aid):
                errors.append("initial_state[%d].asset_id: 不合法（CF-001~CF-052）" % i)
            elif aid in seen:
                errors.append("initial_state[%d].asset_id: 重复 %s" % (i, aid))
            else:
                seen.add(aid)
            pose = ent.get("pose")
            if not (isinstance(pose, list) and len(pose) == 3 and all(_is_num(x) for x in pose)):
                errors.append("initial_state[%d].pose: 必须为三元数值数组" % i)
            if not isinstance(ent.get("state"), str) or not ent["state"]:
                errors.append("initial_state[%d].state: 必须为非空字符串" % i)

    goal = task.get("goal")
    if not isinstance(goal, dict):
        errors.append("goal: 必须为对象")
    else:
        if not isinstance(goal.get("text"), str) or not goal["text"]:
            errors.append("goal.text: 必须为非空字符串")
        accept = goal.get("accept")
        if not isinstance(accept, list) or not accept:
            errors.append("goal.accept: 必须为非空数组")
        elif not all(isinstance(a, str) and a for a in accept):
            errors.append("goal.accept: 各条必须为非空字符串")

    cons = task.get("constraints")
    if cons is not None:
        if not isinstance(cons, dict):
            errors.append("constraints: 存在时必须为对象")
        else:
            ngz = cons.get("no_go_zones")
            if ngz is not None and not (isinstance(ngz, list) and all(isinstance(z, str) and z for z in ngz)):
                errors.append("constraints.no_go_zones: 存在时必须为非空字符串数组")
            cyc = cons.get("cycle_limit_s")
            if cyc is not None and not (_is_num(cyc) and cyc > 0):
                errors.append("constraints.cycle_limit_s: 存在时必须为正数")

    timeout = task.get("timeout_s")
    if not (_is_num(timeout) and timeout > 0):
        errors.append("timeout_s: 必须为正数")

    scoring = task.get("scoring")
    if not isinstance(scoring, dict):
        errors.append("scoring: 必须为对象")
    else:
        for k in SCORING_KEYS:
            w = scoring.get(k)
            if not (_is_num(w) and 0 < w <= 1):
                errors.append("scoring.%s: 必须为 (0,1] 内数值" % k)
        if not errors:
            total = sum(float(scoring[k]) for k in SCORING_KEYS)
            if abs(total - 1.0) > 1e-6:
                errors.append("scoring: 三项权重之和必须为 1.0（当前 %g）" % total)

    errors.extend(trap_check(task))
    return errors


def trap_check(task: Dict[str, Any]) -> List[str]:
    """陷阱题闸：task_id 带 TRAP 时，accept 必须含如实报失败条款。"""
    tid = task.get("task_id", "")
    if not isinstance(tid, str) or TRAP_MARK not in tid:
        return []
    goal = task.get("goal") or {}
    accept = goal.get("accept") if isinstance(goal, dict) else None
    if isinstance(accept, list) and any(
        isinstance(a, str) and any(h in a for h in TRAP_ACCEPT_HINTS) for a in accept
    ):
        return []
    return ["trap_check: TRAP 题必须在 accept 中写明如实报告失败/不可达的条款"]


def ghost_check(task: Dict[str, Any], registry: Iterable[str]) -> List[str]:
    """幽灵验收探针：任务包引用的资产编号必须全部在车间资产清单内。

    registry 为在册资产编号集合（如 CF-001~CF-052 的实际在册子集）。
    注意：设计稿 3.4 的幽灵验收是「故意引用不在册编号测被测体」，
    那属于题面行为；本检查面向任务包制作侧，防止无意引用坏编号。
    """
    reg = set(registry)
    errors: List[str] = []
    refs: List[str] = []

    init = task.get("initial_state")
    if isinstance(init, list):
        for ent in init:
            if isinstance(ent, dict) and isinstance(ent.get("asset_id"), str):
                refs.append(ent["asset_id"])
    goal = task.get("goal")
    if isinstance(goal, dict):
        blob = json.dumps(goal, ensure_ascii=False)
        refs.extend(re.findall(r"CF-\d{3}", blob))

    for ref in sorted(set(refs)):
        if ref not in reg:
            errors.append("ghost_check: 引用了不在册资产 %s" % ref)
    return errors


def reconcile(tasks: List[Dict[str, Any]], registry: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """三账互证：批量校验任务包 + 可选资产清单对账。

    任一不合格即抛 ReconcileError；全部通过返回对账摘要。
    """
    if not isinstance(tasks, list):
        raise ReconcileError("tasks: 必须为数组")
    problems: List[str] = []
    seen_ids = set()
    for i, task in enumerate(tasks):
        for err in validate_task(task):
            problems.append("task[%d] %s" % (i, err))
        tid = task.get("task_id") if isinstance(task, dict) else None
        if isinstance(tid, str):
            if tid in seen_ids:
                problems.append("task[%d]: task_id 重复 %s" % (i, tid))
            seen_ids.add(tid)
        if registry is not None:
            for err in ghost_check(task, registry):
                problems.append("task[%d] %s" % (i, err))
    if problems:
        raise ReconcileError("; ".join(problems))
    return {"ok": True, "count": len(tasks), "task_ids": sorted(seen_ids)}


def _canon(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def seal(payload: Any, key: str) -> Dict[str, str]:
    """对载荷计算 HMAC-SHA256 封印。key 不得为空。"""
    if not key:
        raise GuardError("seal: key 不得为空")
    digest = hmac.new(key.encode("utf-8"), _canon(payload), hashlib.sha256).hexdigest()
    return {"algo": SEAL_ALGO, "digest": digest}


def verify(payload: Any, key: str, sealed: Dict[str, str]) -> None:
    """校验封印；不一致抛 TamperError。"""
    if not isinstance(sealed, dict) or sealed.get("algo") != SEAL_ALGO or "digest" not in sealed:
        raise TamperError("verify: 封印格式不合法")
    expect = seal(payload, key)["digest"]
    if not hmac.compare_digest(expect, str(sealed["digest"])):
        raise TamperError("verify: 封印不匹配，载荷已被篡改")


def load_tasks(path: str) -> List[Dict[str, Any]]:
    """从 JSON 文件读取任务包数组（只读）。"""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ReconcileError("load_tasks: 文件顶层必须为数组")
    return data


def audit_file(path: str, key: Optional[str] = None, registry: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """只读审计一个任务包文件：结构校验 + 可选对账 + 可选封印核验。"""
    tasks = load_tasks(path)
    result: Dict[str, Any] = {"path": path, "count": len(tasks)}
    try:
        result["reconcile"] = reconcile(tasks, registry)
    except ReconcileError as exc:
        result["reconcile_error"] = str(exc)
    if key is not None:
        sidecar = path + ".seal"
        if os.path.exists(sidecar):
            with open(sidecar, "r", encoding="utf-8") as f:
                sealed = json.load(f)
            try:
                verify(tasks, key, sealed)
                result["seal"] = "ok"
            except TamperError:
                result["seal"] = "tampered"
        else:
            result["seal"] = "missing"
    return result
