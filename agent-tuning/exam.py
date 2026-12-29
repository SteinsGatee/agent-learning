"""Score the frozen checkpoint on held-out missions once, outside training."""

import json
from collections import Counter
from time import monotonic

import mlx.core as mx
from corpus import DOMAINS, RUNS, teacher, save_json
from evaluate import metrics, closed_loop, dispositions
from challenge import cases as challenge_cases
from policy import Policy


def summarize(before, after):
    old = {t["id"]: t["success"] for t in before}
    assert set(old) == {t["id"] for t in after}
    counts = Counter((old[t["id"]], t["success"]) for t in after)
    return dict(
        gained=counts[False, True],
        lost=counts[True, False],
        both=counts[True, True],
        neither=counts[False, False],
    )


def check_split(key, refs, extra, selection):
    """Compare the actual material, including remediation, against both held-out sets."""
    from contrast import paired_rows, request_groups, calendar_groups, rule_groups, mixed_groups

    domain = DOMAINS[key]
    states = {
        r.observation
        for split in ("train", "feedback", "dev")
        for r in teacher(domain, domain.cases(split))
    }
    fixes = RUNS / key / "corrections.json"
    states.update(row["observation"] for row in json.loads(fixes.read_text()))
    if "contrast" in selection:
        groups = {"multi": paired_rows, "personal": request_groups, "evolve": rule_groups}
        states.update(r.observation for r in groups[key]()[0])
    if "calendar" in selection:
        states.update(r.observation for r in calendar_groups()[0])
    if "mixed" in selection:
        states.update(r.observation for r in mixed_groups()[0])
    control = {r.observation for r in refs}
    extra_states = {r.observation for r in teacher(domain, extra)}
    if states.intersection(control | extra_states) or control.intersection(extra_states):
        raise ValueError("开发材料与保留场景存在重复观察。")
    return dict(
        development_states=len(states),
        test_states=len(control),
        challenge_states=len(extra_states),
        overlap=0,
    )


def exam():
    # Read all promotion decisions before any test observations are evaluated.
    choices = {key: json.loads((RUNS / key / "training.json").read_text()) for key in DOMAINS}
    policy = Policy()
    report = {}
    for key, domain in DOMAINS.items():
        start = monotonic()
        info, folder = choices[key], RUNS / key
        selected = info["selected"]
        policy.use(domain)
        policy.activate()
        cases = domain.cases("test")
        more = challenge_cases(key)
        valid = {c["id"] for c in cases}
        assert len(more) == 12
        assert valid.isdisjoint(c["id"] for c in more)
        known = {c["id"] for split in ("train", "dev", "feedback") for c in domain.cases(split)}
        assert valid.isdisjoint(known)
        assert known.isdisjoint(c["id"] for c in more)
        known_prompts = {
            c["request"]
            for split in ("train", "dev", "feedback", "test", "demo")
            for c in domain.cases(split)
        }
        assert known_prompts.isdisjoint(c["request"] for c in more)
        refs = teacher(domain, cases)
        split_checked = check_split(key, refs, more, info)
        memory = info.get("memory", {}).get("enabled", False)
        plain = None
        if memory:
            plain = dict(base=closed_loop(policy, cases), challenge_base=closed_loop(policy, more))
        baseline, control = metrics(policy, cases, refs, avoid_repeats=memory)
        extra_base = closed_loop(policy, more, avoid_repeats=memory)
        if selected != "base":
            policy.activate(folder / selected)
        if memory:
            plain.update(tuned=closed_loop(policy, cases), challenge_tuned=closed_loop(policy, more))
            save_json(folder / "without-memory.json", plain)
        result, trials = metrics(policy, cases, refs, avoid_repeats=memory)
        extra_tuned = closed_loop(policy, more, avoid_repeats=memory)
        extra = {
            "total": len(more),
            "before": sum(t["success"] for t in extra_base),
            "after": sum(t["success"] for t in extra_tuned),
            "paired": summarize(extra_base, extra_tuned),
            "outcomes": dispositions(domain, extra_tuned),
        }
        record = {
            "name": domain.NAME,
            "selected": selected,
            "train": info["train"],
            "decisions": info["decisions"],
            "rounds": info["rounds"],
            "test": len(cases),
            "before": baseline["passed"],
            "after": result["passed"],
            "challenge": extra,
            "split_check": split_checked,
            "without_memory": (
                {k: sum(t["success"] for t in rows) for k, rows in plain.items()} if plain else None
            ),
            "raw": baseline,
            "trained": result,
            "paired": summarize(control, trials),
            "failed": [r["id"] for r in trials if not r["success"]],
            "elapsed": round(monotonic() - start, 1),
        }
        report[key] = record
        save_json(folder / "exam.json", {"base": control, "selected": trials})
        save_json(folder / "challenge.json", {"base": extra_base, "selected": extra_tuned})
        print(
            f"{domain.NAME} | {record['before']} → {record['after']} / {len(cases)} | "
            f"单步命中 {baseline['hits']} → {result['hits']} / {result['decisions']} | 另编 {extra['before']} → {extra['after']} / {len(more)} | {selected}",
            flush=True,
        )
    save_json(RUNS / "results.json", report)


if __name__ == "__main__":
    mx.set_cache_limit(512 * 1024**2)
    exam()
