"""Post-training ablation: remember publicly rejected edits on the same rule.

Only a policy already selected by the no-regression gate is tested. Never
inspect the hidden test suite to veto an action. No gradient updates here.
"""

import json
from corpus import DOMAINS, RUNS, save_json, teacher
from evaluate import metrics, gate


def check_memory():
    from policy import Policy
    import mlx.core as mx

    mx.set_cache_limit(512 * 1024**2)
    root = RUNS / "evolve"
    config = json.loads((root / "training.json").read_text())
    domain = DOMAINS["evolve"]
    dev = domain.cases("dev")
    reference = teacher(domain, dev)
    model = Policy()
    model.use(domain)
    result = {}
    for label, tag in [("base", "base"), ("tuned", config["selected"])]:
        model.activate(None if tag == "base" else root / tag)
        before, plain = metrics(model, dev, reference, avoid_repeats=False)
        after, guarded = metrics(model, dev, reference, avoid_repeats=True)
        result[label] = {
            "plain": before["passed"],
            "remember": after["passed"],
            "gate": gate(plain, guarded),
        }
        save_json(root / ("memory-" + label + ".json"), guarded)
        print(
            label, before["passed"], "→", after["passed"], "/", len(dev), result[label]["gate"], flush=True
        )
    result["enabled"] = result["tuned"]["gate"]["accept"] and not result["base"]["gate"]["lost"]
    config["memory"] = result
    save_json(root / "training.json", config)


if __name__ == "__main__":
    check_memory()
