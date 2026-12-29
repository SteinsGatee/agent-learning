"""Run a real model/tool loop. Scoring never feeds reference actions to the actor."""

from __future__ import annotations

from collections import Counter, defaultdict
from math import log
from time import perf_counter

from corpus import Example, teacher, DOMAINS, check_targets


def prediction(codes, probs, excluded=()):
    eligible = [i for i, code in enumerate(codes) if code not in excluded]
    return codes[max(eligible, key=probs.__getitem__)]


def run_tool(env, domain, code, excluded):
    outcome = env.step(code)
    if excluded:
        skipped = "、".join(domain.ACTIONS[c] for c in excluded)
        return f"同一规则已排除失败操作「{skipped}」。" + outcome
    return outcome


def run_once(policy, case, avoid_repeats=False, intervention=None):
    """Local interactive run. Nothing in this path requires a teacher."""
    started = perf_counter()
    env = policy.domain.Session(case)
    steps = []
    if intervention is not None:
        if (
            not isinstance(intervention, dict)
            or type(intervention.get("index")) is not int
            or not 0 <= intervention["index"] < 8
            or not isinstance(intervention.get("letter"), str)
            or intervention["letter"] not in policy.domain.ACTIONS
        ):
            raise ValueError("请选择要替换的步骤和工具。")
    for index in range(8):
        before = perf_counter()
        observation = env.observe()
        excluded = getattr(env, "failed_edits", ()) if avoid_repeats else ()
        ranking = policy.choose(observation, excluded) if excluded else policy.choose(observation)
        action = ranking[0]
        manual = intervention is not None and intervention["index"] == index
        if manual:
            code = intervention["letter"]
            if (
                action["letter"] != intervention.get("expected")
                or code == action["letter"]
                or code in excluded
            ):
                raise ValueError("原始步骤发生变化或工具已被排除，请重新选择。")
            action = {"letter": code, "action": policy.domain.ACTIONS[code]}
        result = run_tool(env, policy.domain, action["letter"], excluded)
        steps.append(
            {
                "letter": action["letter"],
                "action": action["action"],
                "manual": manual,
                "excluded": list(excluded),
                "observation": observation,
                "output": result,
                "choices": ranking,
                "ms": round(1000 * (perf_counter() - before), 1),
            }
        )
        if env.done:
            break
    if intervention is not None and len(steps) <= intervention["index"]:
        raise ValueError("任务已提前结束，请从现有步骤中选择。")
    return dict(
        success=bool(env.done and env.success),
        summary=env.summary,
        request=case["request"],
        steps=steps,
        ms=round(1000 * (perf_counter() - started), 1),
    )


def closed_loop(policy, cases, known=None, avoid_repeats=False):
    """On-policy evaluation, including errors after the first wrong action.

    Deterministic policies can reuse a distribution when the *full* visible
    observation is identical. No state identifier or answer is a policy input.
    """
    domain = policy.domain
    cache = {} if known is None else known
    sessions = [domain.Session(c) for c in cases]
    traces = [[] for _ in sessions]
    for _ in range(8):
        active = [(i, session.observe()) for i, session in enumerate(sessions) if not session.done]
        if not active:
            break
        missing = list(dict.fromkeys(t for _, t in active if t not in cache))
        if missing:
            cache.update(zip(missing, policy.score(missing), strict=True))
        for i, text in active:
            excluded = getattr(sessions[i], "failed_edits", ()) if avoid_repeats else ()
            code = prediction(policy.codes, cache[text], excluded)
            output = run_tool(sessions[i], domain, code, excluded)
            traces[i].append({"observation": text, "letter": code, "output": output})
    return [
        {
            "id": c["id"],
            "group": c["group"],
            "success": bool(s.done and s.success),
            "summary": s.summary,
            "steps": steps,
        }
        for c, s, steps in zip(cases, sessions, traces, strict=True)
    ]


def dispositions(domain, traces):
    # A verified handoff or a required rollback is a successful workflow.
    # Keep those separate from a direct release in all reports.
    outcomes = Counter()
    for t in traces:
        code = t["steps"][-1]["letter"]
        if not t["success"]:
            outcome = "未完成"
        elif domain is DOMAINS["evolve"]:
            outcome = {"I": "验收提交", "G": "安全撤回"}[code]
        elif domain is DOMAINS["multi"]:
            outcome = {"E": "达标报告", "F": "整改报告", "G": "转人工"}[code]
        elif code == "H":
            outcome = "批准后模拟投递"
        elif t["group"] in ("send", "refuse"):
            outcome = "拒绝后停止"
        else:
            outcome = "其他任务完成"
        outcomes[outcome] += 1
    return dict(sorted(outcomes.items()))


def metrics(policy, cases, references=None, avoid_repeats=False):
    # The teacher is used for a separate one-step metric, never for success.
    if references is None:
        references = teacher(policy.domain, cases)
    probs = policy.score([r.observation for r in references])
    loss = 0.0
    hits = 0
    confusion = Counter()
    known = {}
    for row, dist in zip(references, probs, strict=True):
        known[row.observation] = dist
        got = prediction(policy.codes, dist)
        hits += int(got == row.letter)
        if got != row.letter:
            confusion[row.letter + "→" + got] += 1
        loss -= log(max(1e-12, dist[policy.codes.index(row.letter)]))
    traces = closed_loop(policy, cases, known, avoid_repeats)
    groups = defaultdict(lambda: {"passed": 0, "total": 0})
    for trace in traces:
        bucket = groups[trace["group"]]
        bucket["total"] += 1
        bucket["passed"] += int(trace["success"])
    return {
        "passed": sum(t["success"] for t in traces),
        "total": len(cases),
        "decisions": len(references),
        "hits": hits,
        "nll": round(loss / len(references), 6),
        "by_group": dict(groups),
        "confusion": dict(confusion.most_common()),
        "outcomes": dispositions(policy.domain, traces),
    }, traces


def repair_examples(domain, feedback, traces):
    """Mine errors only from a dedicated feedback split, including off-policy states."""
    failed = {r["id"]: r for r in traces if not r["success"]}
    selected = [c for c in feedback if c["id"] in failed]
    correction = {}
    for c in selected:
        session = domain.Session(c)
        for i, event in enumerate(failed[c["id"]]["steps"]):
            obs = session.observe()
            assert obs == event["observation"]
            target = session.oracle()
            chosen = event["letter"]
            previous = getattr(session, "results", None)
            session.step(chosen)
            if target == chosen or session.success:
                continue
            # Fact lookup and preference lookup commute. A legal out-of-order
            # lookup should not be punished for a later mistake.
            if domain is DOMAINS["personal"] and not session.done:
                continue
            if domain is DOMAINS["evolve"] and previous is not None and chosen in "BCDEF":
                # Respect alternative repairs which strictly improve the public
                # suite. No independent orders are consulted in this decision.
                after = session.results
                if sum(after) > sum(previous) and all(not a or b for a, b in zip(previous, after)):
                    continue
            if obs in correction and correction[obs].letter != target:
                raise ValueError("纠偏样本冲突：" + c["id"])
            correction[obs] = Example(c["id"], i, obs, target)
    original = teacher(domain, selected)
    check_targets(original + list(correction.values()))
    return original, list(correction.values())


def gate(prior, candidate):
    """Accept only a strict superset of previously solved development tasks."""
    assert {t["id"] for t in prior} == {t["id"] for t in candidate}
    old = {t["id"] for t in prior if t["success"]}
    new = {t["id"] for t in candidate if t["success"]}
    return {"accept": old < new, "gained": sorted(new - old), "lost": sorted(old - new)}
