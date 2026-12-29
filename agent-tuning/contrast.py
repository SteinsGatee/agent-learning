"""Counterfactual practice based only on the initial training tasks.

Keep the two independently calculated sources fixed. Build a passing and a
failing threshold on either side of the SAME value, mixing in equality cases.
The two examples share a mini-batch, not a prompt.
"""

from copy import deepcopy
import json
import random
import time

from corpus import RUNS, DOMAINS, save_json, check_targets, teacher, Example
from evaluate import gate


def boundary_pairs(cases):
    multi = DOMAINS["multi"]
    pairs = []
    for original in cases:
        if not original["id"].startswith("crew-train-"):
            raise ValueError("Counterfactuals use only training records.")
        env = multi.Session(original)
        while not env.done and env.stage != "verified":
            env.step(env.oracle())
        if env.done:
            continue
        value = env.evidence[0].value
        cash = original["group"] == "cash"
        old = original["target"]
        old_text = env._show(old)
        assert old_text in original["request"]
        for gap in (1, 83 if cash else 7):
            pair = []
            for direction in (1, -1):
                # Equality passes for both upper and lower bounds.
                margin = 0 if gap == 1 and direction == 1 else gap * direction
                c = deepcopy(original)
                c["target"] = value - margin if cash else value + margin
                c["request"] = original["request"].replace(old_text, env._show(c["target"]))
                c["id"] = original["id"] + f"-contrast-{margin}"
                row = teacher(multi, [c])[-1]
                pair.append(row)
            assert [r.letter for r in pair] == ["E", "F"]
            pairs.append(pair)
    return pairs


def paired_rows():
    module = DOMAINS["multi"]
    data = module.cases("train")
    pairs = boundary_pairs(data)
    anchors = [r for r in teacher(module, data) if r.letter not in ("E", "F")]
    rng = random.Random(83)
    rng.shuffle(pairs)
    rows = []
    # Two positive/negative contrasts and four previously seen actions per batch.
    for i in range(0, len(pairs), 2):
        rows.extend(pairs[i] + pairs[i + 1] + rng.sample(anchors, 4))
    check_targets(rows)
    return rows, len(pairs)


def request_groups():
    """Same contact and note. Vary the user's scope; mask the approval until step G."""
    import paraphrase

    module = DOMAINS["personal"]
    notes = paraphrase.cases()
    anchors = teacher(module, module.cases("train"))
    rng = random.Random(93)
    rows = []
    for i in range(0, len(notes), 4):
        group = {c["group"]: teacher(module, [c]) for c in notes[i : i + 4]}
        quote, draft, send, deny = (group[k] for k in ("cite", "draft", "send", "refuse"))
        assert [r.observation for r in send[:-1]] == [r.observation for r in deny[:-1]]
        rows.extend([quote[1], draft[1], send[1], draft[2], draft[3], send[2], send[3], deny[3]])
        rows.extend([quote[0], draft[0], send[0], *rng.sample(anchors, 5)])
    check_targets(rows)
    return rows, len(notes) // 4


def rule_groups():
    """Five one-change ablations on the same contract, plus correction and rehearsal."""
    from dataclasses import asdict

    module = DOMAINS["evolve"]
    data = module.cases("train")
    anchors = teacher(module, data)
    rng = random.Random(367)
    samples = rng.sample(data, 72)
    rows = []
    for i, c in enumerate(samples):
        reference = module.Rule(**c["spec"])
        for action in "BCDEF":
            candidate = asdict(module._patch(reference, action, c["increment"]))
            session = module.Session({**c, "candidate": candidate})
            session.step("A")
            code = session.oracle()
            assert code in "BCDEF" and session.gate_runs == 0
            rows.append(Example(c["id"] + "-contrast-" + action, 1, session.observe(), code))
            if action == "BCDEF"[i % 5]:
                # Apply a different, unhelpful modification. Collect an undo
                # example only following an actual failed regression check.
                for other in "BCDEF":
                    if other == code:
                        continue
                    trial = deepcopy(session)
                    trial.step(other)
                    if trial.oracle() == "G":
                        undo = Example(c["id"] + "-contrast-revert", 2, trial.observe(), "G")
                        assert trial.gate_runs == 0
                        trial.step("G")
                        assert trial.oracle() == code
                        restored = Example(c["id"] + "-contrast-resume", 3, trial.observe(), code)
                        break
                else:
                    raise RuntimeError("未构造出可撤销的失败候选。")
        rows.extend([undo, restored, rng.choice(anchors)])
    check_targets(rows)
    return rows, len(samples)


def calendar_groups():
    """Equal request, equal duration, adjacent end times. Only one proposal fits."""
    import paraphrase

    module = DOMAINS["personal"]
    scenes = [c for c in module.cases("train") if c["group"] in ("slot", "plan")]
    followups = teacher(module, paraphrase.cases())
    rehearsal = teacher(module, module.cases("train"))
    approval = [r for r in followups if r.letter in "GH"]
    rows = []
    rng = random.Random(843)
    for index, c in enumerate(scenes):
        start = 780 + (index % 9) * 10
        request = c["request"].replace(module._clock(c["start"]), module._clock(start))
        if c["group"] == "slot":
            length = c["length"]
        else:
            length = sum(t[2] for t in module._items(c["documents"][c["title"]]))
        pair = []
        for short in (0, 1):
            reserved = start + length - short
            assert reserved < c["calendar"]["close"]
            updated = {
                **c,
                "start": start,
                "id": c["id"] + "-calendar-" + str(short),
                "request": request,
                "calendar": {**c["calendar"], "busy": [[720, 780], [reserved, c["calendar"]["close"]]]},
            }
            pair.append(teacher(module, [updated]))
        free, busy = pair
        assert free[-2].letter == "D" and busy[-1].letter == "I"
        assert free[-3].observation == busy[-2].observation
        rows.extend(
            [
                free[-2],
                busy[-1],
                free[-1],
                busy[-2],
                rng.choice(approval),
                rng.choice(followups),
                *rng.sample(rehearsal, 2),
            ]
        )
    check_targets(rows)
    return rows, len(scenes)


def mixed_groups():
    """Disentangle threshold and inclusivity while coupon or region also differs."""
    from dataclasses import asdict

    domain = DOMAINS["evolve"]
    sources = domain.cases("train")
    rng = random.Random(903)
    contracts = rng.sample(sources, 60)
    anchors = teacher(domain, sources)
    rows = []
    for i, c in enumerate(contracts):
        other = ("D", "E", "DE")[i % 3]
        focus = ("B", "C", "F")[(i // 3) % 3]
        for defect in "BCF":
            candidate = domain.Rule(**c["spec"])
            for edit in defect + other:
                candidate = domain._patch(candidate, edit, c["increment"])
            session = domain.Session({**c, "candidate": asdict(candidate)})
            session.step("A")
            target = session.oracle()
            name = c["id"] + "-mixed-" + defect + other
            rows.append(Example(name, 1, session.observe(), target))
            assert target in "BCF"
            if defect != focus:
                continue
            for wrong in "FBC":
                if wrong == target:
                    continue
                probe = deepcopy(session)
                probe.step(wrong)
                if probe.oracle() == "G":
                    break
            else:
                raise ValueError("未构造出公开用例回归。")
            undo = Example(name, 2, probe.observe(), "G")
            probe.step("G")
            assert probe.oracle() == target
            resume = Example(name, 3, probe.observe(), target)
            probe.step(target)
            assert probe.gate_runs == 0 and probe.oracle() in "DE"
            follow = Example(name, 4, probe.observe(), probe.oracle())
        rows.extend([undo, resume, follow, *rng.sample(anchors, 2)])
    check_targets(rows)
    return rows, len(contracts)


def refine(mode):
    key = {"calendar": "personal", "mixed": "evolve"}.get(mode, mode)
    stage = mode if mode in ("calendar", "mixed") else "contrast"
    import mlx.core as mx
    from policy import Policy
    from train import learn_epochs

    domain = DOMAINS[key]
    root = RUNS / key
    meta = json.loads((root / "training.json").read_text())
    if stage in meta:
        raise ValueError("已完成对照训练。要重新实验，请从初训开始。")
    prior = meta["selected"]
    if prior == "base":
        raise ValueError("需要一个已通过开发集检查的初始版本。")
    start = time.monotonic()
    mx.set_cache_limit(512 * 1024**2)
    policy = Policy()
    policy.use(domain)
    # A rejected checkpoint may be a starting point for a new experiment.
    # It stays isolated from the active selection until checked again.
    start_version = "contrast" if stage == "calendar" else prior
    policy.activate(root / start_version)
    retained = json.loads((root / prior / "dev.json").read_text())
    rows, n_pairs = {
        "multi": paired_rows,
        "personal": request_groups,
        "evolve": rule_groups,
        "calendar": calendar_groups,
        "mixed": mixed_groups,
    }[mode]()
    dev = domain.cases("dev")
    dev_rows = teacher(domain, dev)
    assert set(r.observation for r in rows).isdisjoint(r.observation for r in dev_rows)
    print(
        "训练对照",
        n_pairs,
        "组，含回放共",
        len(rows),
        "次动作，起点",
        start_version,
        "已启用",
        prior,
        flush=True,
    )
    improved, outcomes = learn_epochs(
        policy,
        rows,
        dev,
        dev_rows,
        root / stage,
        epochs=4,
        rate={
            "multi": 0.00014,
            "personal": 0.00010,
            "evolve": 0.00012,
            "calendar": 0.000065,
            "mixed": 0.000065,
        }[mode],
        seed=187,
        incumbent=retained,
        paired=True,
    )
    test = gate(retained, outcomes)
    if test["accept"]:
        meta["selected"] = stage
        meta["dev_passed"] = sum(t["success"] for t in outcomes)
    meta["rounds"] += 1
    meta["seconds"] += round(time.monotonic() - start, 1)
    meta["peak_gib"] = max(meta["peak_gib"], round(mx.get_peak_memory() / 1024**3, 3))
    meta[stage] = dict(improved, source=start_version, compared=prior, pairs=n_pairs, gate=test)
    save_json(root / "training.json", meta)
    print(
        "对照训练选定",
        meta["selected"],
        "开发任务",
        meta["dev_passed"],
        "/",
        len(dev),
        "回退",
        len(test["lost"]),
        flush=True,
    )


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser()
    cli.add_argument("agent", choices=("multi", "personal", "evolve", "calendar", "mixed"))
    refine(cli.parse_args().agent)
