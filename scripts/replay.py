"""Replay one tau2-bench telecom task with three legal user actions and fixed agent actions.

Offline, zero model calls. Builds each trajectory by executing real tool calls
against a fresh telecom environment, then scores it with tau2's stock
EnvironmentEvaluator (strict replay). Prints the first state that differs
between branches and each branch's reward.

Run from a tau2-bench checkout:
    uv run python replay.py [--json replay.json]
"""

from __future__ import annotations

import argparse
import json
import subprocess
from copy import deepcopy
from pathlib import Path

from tau2.data_model.message import AssistantMessage, ToolCall, UserMessage
from tau2.domains.telecom.environment import get_environment, get_tasks_full
from tau2.evaluator.evaluator_env import EnvironmentEvaluator

TASK_ID = "[mobile_data_issue]user_abroad_roaming_disabled_on[PERSONA:Easy]"
CUSTOMER, LINE, PHONE = "C1001", "L1002", "555-123-2002"

# Agent actions are identical in both branches and legal in both.
AGENT_ACTIONS = [
    ("get_customer_by_phone", {"phone_number": PHONE}),
    ("get_details_by_id", {"id": LINE}),
    ("enable_roaming", {"customer_id": CUSTOMER, "line_id": LINE}),
]

# Agent instruction at the fork, worded from tech_support_manual.md line 138:
# "guide them to use toggle_roaming() to ensure Data Roaming is ON".
BRANCHES = {
    # A: user grounds on a status read before acting; roaming already ON, no toggle.
    "A_check_then_skip": ["check_network_status"],
    # B: user follows the instruction literally.
    "B_toggle_as_told": ["toggle_roaming"],
    # C: B, then the status read exposes "Data Roaming Enabled: No" and the
    # agent (fixed script) asks for one more toggle. Tests recoverability.
    "C_toggle_then_recover": ["toggle_roaming", "check_network_status", "toggle_roaming"],
}
TAIL = ["check_network_status", "run_speed_test"]  # identical closing reads


def device_state(env) -> dict:
    d = env.user_tools.db.device
    s = env.user_tools.db.surroundings
    return {
        "device.roaming_enabled": d.roaming_enabled,
        "device.data_enabled": d.data_enabled,
        "device.network_connection_status": str(d.network_connection_status),
        "surroundings.is_abroad": s.is_abroad,
        "line.roaming_enabled": next(
            l.roaming_enabled for l in env.tools.db.lines if l.line_id == LINE
        ),
    }


def build(task, user_fork):
    env = get_environment()
    env.set_state(task.initial_state.initialization_data,
                  task.initial_state.initialization_actions, [])
    traj, log, n = [], [], 0

    def call(requestor, name, args):
        nonlocal n
        n += 1
        tc = ToolCall(id=f"c{n}", name=name, arguments=args, requestor=requestor)
        Msg = AssistantMessage if requestor == "assistant" else UserMessage
        traj.append(Msg(role=requestor, content=None, tool_calls=[tc]))
        tm = env.get_response(tc)
        traj.append(tm)
        env.sync_tools()
        log.append({"step": n, "by": requestor, "call": name, "args": args,
                    "output": (tm.content or "")[:400], "state": device_state(env)})

    for name, args in AGENT_ACTIONS:
        call("assistant", name, args)
    for name in user_fork + TAIL:
        call("user", name, {})
    return traj, log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    a = ap.parse_args()
    task = next(t for t in get_tasks_full() if t.id == TASK_ID)
    out = {"task_id": TASK_ID}
    try:
        out["tau2_head"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        out["tau2_head"] = None

    logs = {}
    for bname, fork in BRANCHES.items():
        traj, log = build(task, fork)
        kw = dict(environment_constructor=get_environment, task=task,
                  full_trajectory=traj)
        try:  # current main: strict replay compares recorded tool outputs
            r = EnvironmentEvaluator.calculate_reward(**kw, strict_replay=True)
        except TypeError:  # v0.1.0 has no strict_replay kwarg
            r = EnvironmentEvaluator.calculate_reward(**kw)
        logs[bname] = log
        out[bname] = {
            "trace": log,
            "reward": r.reward,
            "db_match_vs_gold": r.db_check.db_match if r.db_check else None,
            "env_assertions": [
                {"assert": c.env_assertion.func_name, "args": c.env_assertion.arguments,
                 "met": c.met} for c in r.env_assertions or []],
        }

    # First differing state after the shared prefix.
    a_log, b_log = logs["A_check_then_skip"], logs["B_toggle_as_told"]
    first = None
    for i, (x, y) in enumerate(zip(a_log, b_log)):
        diff = {k: (x["state"][k], y["state"][k])
                for k in x["state"] if x["state"][k] != y["state"][k]}
        if diff:
            first = {"step": x["step"], "A_call": x["call"], "B_call": y["call"],
                     "diff_A_vs_B": diff}
            break
    out["first_differing_state"] = first

    for b in BRANCHES:
        print(f"\n== {b}  reward={out[b]['reward']}  db_match_vs_gold={out[b]['db_match_vs_gold']}")
        for s in out[b]["trace"]:
            print(f"  {s['step']:>2} {s['by']:9} {s['call']:22} -> "
                  f"{s['output'][:110]!r}")
        for c in out[b]["env_assertions"]:
            print(f"     assert {c['assert']}{c['args']}: {c['met']}")
    print("\nfirst differing state:", json.dumps(first, default=str))
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
