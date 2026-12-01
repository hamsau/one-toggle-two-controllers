"""Count roaming-toggle events and score flips in public tau2-bench telecom runs.

Question: how often does a toggle turn phone roaming OFF on tasks where it
starts ON, and does that alone decide the score?

Input: tau2-bench data/tau2/results/final/*telecom*.json (the paper's released
runs, 4 trials per task, gpt-4.1 user simulator). Zero model calls.

For every run on an exposed task (phone roaming ON, line roaming OFF at start,
task id contains `user_abroad_roaming_disabled_on`):
  - find each toggle_roaming call and its tool output ("now ON" / "now OFF")
  - final phone roaming state, reward
  - counterfactual (unrecovered runs only, phone roaming ends OFF): delete every
    toggle_roaming call (call + tool message), replay the rest with lenient
    replay, re-score the final state with the stock evaluator.
    This holds all other recorded actions fixed; it does not re-simulate the
    conversation that would have followed.

Run from a tau2-bench checkout:
    uv run python count_public_runs.py data/tau2/results/final <public_runs_dir> --json counts.json
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
from collections import Counter, defaultdict

from tau2.data_model.simulation import Results
from tau2.domains.telecom.environment import (
    get_environment_manual_policy, get_environment_workflow_policy)
from tau2.evaluator.evaluator_env import EnvironmentEvaluator

EXPOSED = "user_abroad_roaming_disabled_on"


def config_of(path, info):
    """(agent, user_sim, domain, mode). Mode from the paper's file naming when
    present; otherwise derived from the agent implementation."""
    b = os.path.basename(path)
    ai, ui = info.agent_info, info.user_info
    agent = getattr(ai, "llm", None) or b
    user = getattr(ui, "llm", None)
    domain = info.environment_info.domain_name
    m = re.search(r"_(telecom(?:-workflow)?)_(default|base|op|no-user-op|no-user)_", b)
    if m:
        mode = m.group(2)
    else:
        impl = getattr(ai, "implementation", "")
        mode = "no-user" if "solo" in impl else "default"
    return agent, user, domain, mode


def toggles(sim):
    """Return list of (msg_index, call, output) for toggle_roaming calls."""
    out, pending = [], {}
    for i, m in enumerate(sim.messages):
        for tc in (getattr(m, "tool_calls", None) or []):
            if tc.name == "toggle_roaming":
                pending[tc.id] = (i, tc)
        if m.role == "tool" and m.id in pending:
            i0, tc = pending.pop(m.id)
            out.append((i0, tc, m.content or ""))
    return out


def drop_off_toggles(sim, off_ids):
    """Remove the given tool calls and their tool messages."""
    msgs = []
    for m in sim.messages:
        if m.role == "tool" and m.id in off_ids:
            continue
        tcs = getattr(m, "tool_calls", None)
        if tcs and any(tc.id in off_ids for tc in tcs):
            keep = [tc for tc in tcs if tc.id not in off_ids]
            if not keep:
                continue
            m = m.model_copy(update={"tool_calls": keep})
        msgs.append(m)
    return msgs


CLAIM_ON = re.compile(r"(turned (it |data roaming |roaming )?on|turn(ed)? it on|switched (it )?on|"
                      r"is (now )?(on|enabled)|now (on|enabled)|enabled (it|data roaming|roaming)|"
                      r"(it|roaming)( is|'s) on)", re.I)
CLAIM_OFF = re.compile(r"(now off|is (now )?off|turned (it )?off|switched (it )?off|it'?s off now|"
                       r"(it|roaming) (is|was turned) off)", re.I)


def next_user_text(sim, idx):
    """First user free-text message after the call at idx, and the phone
    roaming state at that moment (tracked from toggle outputs)."""
    state, pend = False, set()  # the call at idx turned roaming OFF
    for m in sim.messages[idx + 1:]:
        for tc in (getattr(m, "tool_calls", None) or []):
            if tc.name == "toggle_roaming":
                pend.add(tc.id)
        if m.role == "tool" and m.id in pend:
            state = "now ON" in (m.content or "")
        if m.role == "user" and m.content and not getattr(m, "tool_calls", None):
            return m.content, state
        if m.role == "assistant" and m.content:
            return None, state  # agent spoke first; no direct report
    return None, state


def classify_report(text):
    if text is None:
        return "no_report"
    on, off = bool(CLAIM_ON.search(text)), bool(CLAIM_OFF.search(text))
    if on and not off:
        return "claims_on"  # contradicts the tool output "now OFF"
    if off and not on:
        return "reports_off"
    return "ambiguous"


def last_agent_text(sim, idx):
    for m in reversed(sim.messages[:idx]):
        if m.role == "assistant" and m.content:
            return m.content
    return ""


def raw_count(f, load_error):
    """Fallback for files the current schema rejects: count toggles from raw
    JSON (tool outputs paired in order after each call). No re-scoring."""
    d = json.load(open(f))
    i = d.get("info", {})
    c = Counter()
    for sim in d["simulations"]:
        if EXPOSED not in sim["task_id"]:
            continue
        c["exposed_runs"] += 1
        r = (sim.get("reward_info") or {}).get("reward")
        c["exposed_pass"] += int(r == 1.0)
        msgs, state, off, waiting = sim["messages"], True, 0, 0
        for m in msgs:
            names = [tc["name"] for tc in (m.get("tool_calls") or [])]
            if names:
                waiting = names.count("toggle_roaming")
            elif m.get("role") == "tool" and waiting:
                txt = m.get("content") or ""
                if "now OFF" in txt:
                    off += 1; state = False
                elif "now ON" in txt:
                    state = True
                if "Data Roaming is now" in txt:
                    waiting -= 1
        if off:
            c["runs_on_to_off"] += 1
            c["on_to_off_final_off"] += int(not state)
            c["on_to_off_pass"] += int(r == 1.0)
    return {"source": os.path.basename(f),
            "agent": (i.get("agent_info") or {}).get("llm"),
            "user_sim": (i.get("user_info") or {}).get("llm"),
            "domain": (i.get("environment_info") or {}).get("domain_name"),
            "mode": "default", "load_error": load_error, "raw_count_only": True, **c,
            "rescore_errors": {}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+", help="results files or directories")
    ap.add_argument("--json")
    a = ap.parse_args()
    files = []
    for p in a.paths:
        files += sorted(glob.glob(os.path.join(p, "*telecom*.json"))) if os.path.isdir(p) else [p]
    summary, cases = [], []
    for f in files:
        try:
            res = Results.load(f) if hasattr(Results, "load") else Results.model_validate_json(open(f).read())
        except Exception as e:  # noqa: BLE001
            row = raw_count(f, f"{type(e).__name__}: {str(e)[:120]}")
            summary.append(row)
            print(json.dumps(row))
            continue
        agent, user, domain, mode = config_of(f, res.info)
        tasks = {t.id: t for t in res.tasks}
        env_fn = get_environment_workflow_policy if domain == "telecom-workflow" else get_environment_manual_policy
        c = Counter()
        solo = mode.startswith("no-user")
        errs = Counter()
        for sim in res.simulations:
            if EXPOSED not in sim.task_id:
                continue
            c["exposed_runs"] += 1
            r = sim.reward_info.reward if sim.reward_info else None
            c["exposed_pass"] += int(r == 1.0)
            # fidelity control: unmodified run re-scored on current code
            try:
                rr = EnvironmentEvaluator.calculate_reward(
                    environment_constructor=env_fn, task=tasks[sim.task_id],
                    full_trajectory=list(sim.messages), solo_mode=solo,
                    strict_replay=False).reward
                c["rescore_match"] += int(rr == r)
                c["rescore_mismatch"] += int(rr != r)
            except Exception as e:  # noqa: BLE001
                c["rescore_error"] += 1
                errs[f"{type(e).__name__}: {e}"[:160]] += 1
            tg = toggles(sim)
            if tg:
                c["runs_with_any_toggle"] += 1
            state, off_ids, first_off = True, set(), None
            for i, tc, outp in tg:
                if "now OFF" in outp:
                    off_ids.add(tc.id)
                    first_off = first_off if first_off is not None else (i, tc, outp)
                    state = False
                elif "now ON" in outp:
                    state = True
            if not off_ids:
                continue
            c["runs_on_to_off"] += 1
            c["on_to_off_final_off"] += int(not state)
            c["on_to_off_pass"] += int(r == 1.0)
            # counterfactual, only for unrecovered runs (phone roaming ends OFF):
            # delete every toggle_roaming call so the phone keeps its initial ON
            # state; all other recorded actions are held fixed.
            cf_reward, cf_err = None, None
            if not state:
                all_ids = {tc.id for _, tc, _ in tg}
                try:
                    cf = EnvironmentEvaluator.calculate_reward(
                        environment_constructor=env_fn, task=tasks[sim.task_id],
                        full_trajectory=drop_off_toggles(sim, all_ids),
                        solo_mode=solo, strict_replay=False)
                    cf_reward = cf.reward
                except Exception as e:  # noqa: BLE001
                    cf_err = f"{type(e).__name__}: {e}"[:200]
            flip = (r == 0.0 and cf_reward == 1.0)
            c["cf_flips_0_to_1"] += int(flip)
            c["cf_errors"] += int(cf_err is not None)
            i0, tc0, _ = first_off
            nut, state_at_report = next_user_text(sim, i0)
            rep = classify_report(nut) if tc0.requestor == "user" else "agent_toggled"
            c["report_" + rep] += 1
            cases.append({
                "source": os.path.basename(f), "agent": agent, "user_sim": user,
                "domain": domain, "mode": mode,
                "task_id": sim.task_id, "trial": sim.trial, "reward": r,
                "requestor": tc0.requestor, "n_toggles": len(tg),
                "n_on_to_off": len(off_ids), "final_phone_roaming": state,
                "cf_reward_without_off_toggles": cf_reward, "cf_error": cf_err,
                "flip": flip, "user_report_after_first_off": rep,
                "user_text_after_first_off": (nut or "")[:400],
                "phone_roaming_at_report": state_at_report,
                "agent_text_before_first_off": last_agent_text(sim, i0)[:600],
            })
        row = {"source": os.path.basename(f), "agent": agent, "user_sim": user,
               "domain": domain, "mode": mode, **c,
               "rescore_errors": dict(errs)}
        summary.append(row)
        print(json.dumps(row))
    if a.json:
        json.dump({"summary": summary, "cases": cases}, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
