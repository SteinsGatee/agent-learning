"""Export a static, honest replay. No model inference happens on GitHub Pages."""

import json

from corpus import DOMAINS, ROOT, RUNS, save_json
from scenarios import catalog, scenario
from serve import ABOUT


def export():
    import mlx.core as mx
    from evaluate import closed_loop
    from policy import Policy

    mx.set_cache_limit(512 * 1024**2)
    model = Policy()
    data = {"model": "Qwen3 0.6B", "method": "LoRA · rank 8", "trainable": model.trainable, "agents": []}
    results = json.loads((RUNS / "results.json").read_text())
    for key, domain in DOMAINS.items():
        config = json.loads((RUNS / key / "training.json").read_text())
        stats = results[key]
        assert config["selected"] == stats["selected"]
        item = {
            k: stats[k]
            for k in [
                "name",
                "train",
                "decisions",
                "rounds",
                "test",
                "before",
                "after",
                "selected",
                "challenge",
                "without_memory",
            ]
        }
        item.update(
            id=key, about=ABOUT[key], outcomes=stats["trained"]["outcomes"], feedback=config["feedback"]
        )
        item["blend"] = [
            {
                "weight": r["weight"],
                "passed": r["dev"]["passed"],
                "total": r["dev"]["total"],
                "lost": len(r["gate"]["lost"]),
            }
            for r in config.get("blend", {}).get("candidates", [])
        ]
        item["pairs"] = config.get("contrast", {}).get("pairs", 0)
        item["intervals"] = config.get("calendar", {}).get("pairs", 0)
        item["mixed"] = config.get("mixed", {}).get("pairs", 0)
        # Keep a failure visible at its original index. This is read only after
        # the selected checkpoints have been evaluated, never by the trainer.
        item["miss"] = None
        for file, pool in (("challenge", "另编挑战"), ("exam", "独立测试")):
            tested = json.loads((RUNS / key / (file + ".json")).read_text())["selected"]
            miss = next((t for t in tested if not t["success"]), None)
            if miss:
                item["miss"] = dict(
                    pool=pool,
                    id=miss["id"],
                    start=miss["steps"][0]["observation"],
                    summary=miss["summary"],
                    actions=[domain.ACTIONS[s["letter"]] for s in miss["steps"]],
                )
                break
        item["epochs"] = []
        item["checks"] = []
        for step, check in [
            ("纠偏", config.get("gate")),
            ("成对练习", config.get("contrast", {}).get("gate")),
            ("空档复习", config.get("calendar", {}).get("gate")),
            ("组合练习", config.get("mixed", {}).get("gate")),
        ]:
            if check:
                item["checks"].append(
                    dict(
                        stage=step,
                        accept=check["accept"],
                        gained=len(check["gained"]),
                        lost=len(check["lost"]),
                    )
                )
        for phase, name in [
            ("initial", "初训"),
            ("repair", "纠偏"),
            ("contrast", "成对练习"),
            ("calendar", "空档复习"),
            ("mixed", "组合练习"),
        ]:
            if phase not in config:
                continue
            for row in config[phase]["epochs"]:
                item["epochs"].append(
                    dict(
                        phase=name,
                        epoch=row["epoch"],
                        loss=row["train_nll"],
                        passed=row["dev"]["passed"],
                        total=row["dev"]["total"],
                        chosen=phase == stats["selected"] and row["epoch"] == config[phase]["epoch"],
                    )
                )
        model.use(domain)
        samples = catalog(key)
        inputs = [scenario(key, s["id"], {}) for s in samples]
        item["examples"] = [{"label": s["label"], "request": c["request"]} for s, c in zip(samples, inputs)]
        for version in ("base", "tuned"):
            tag = stats["selected"] if version == "tuned" else "base"
            model.activate(None if tag == "base" else RUNS / key / tag)
            for display, trace in zip(
                item["examples"],
                closed_loop(model, inputs, avoid_repeats=bool(stats.get("without_memory"))),
                strict=True,
            ):
                for step in trace["steps"]:
                    step["action"] = domain.ACTIONS[step["letter"]]
                display[version] = {k: trace[k] for k in ["success", "steps", "summary"]}
        print(
            domain.NAME,
            len(samples),
            "例，微调完成",
            sum(x["tuned"]["success"] for x in item["examples"]),
            flush=True,
        )
        data["agents"].append(item)
    save_json(RUNS / "demonstrations.json", data)
    export_html(data)


def export_html(data):
    source = (ROOT / "report-template.html").read_text()
    assert source.count("__RESULTS__") == 1
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    body = source.replace("__RESULTS__", raw.replace("<", r"\u003c"))
    folder = ROOT.parent / "docs" / "agent-atelier"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.html").write_text(body)


if __name__ == "__main__":
    export()
