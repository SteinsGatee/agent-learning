"""Combine two same-base LoRA *updates*, then compress each to its original rank.

The score gate is applied on development tasks only. Neither task labels from
the exam nor challenge cases participate in checkpoint selection.
"""

import json
import time

from corpus import RUNS, DOMAINS, teacher, save_json
from evaluate import gate, metrics


def compress(a, b, c, d, weight):
    import numpy as np

    # (1-w) A B + w C D = [A C] [(1-w)B ; wD].
    # Only the small product of R factors requires decomposition.
    rank = a.shape[1]
    assert a.shape == c.shape and b.shape == d.shape and b.shape[0] == rank
    left = np.concatenate([a, c], axis=1)
    right = np.concatenate([b * (1 - weight), d * weight], axis=0)
    q1, r1 = np.linalg.qr(left, mode="reduced")
    q2, r2 = np.linalg.qr(right.T, mode="reduced")
    u, s, vt = np.linalg.svd(r1 @ r2.T, full_matrices=False)
    root = np.sqrt(s[:rank])
    return (q1 @ u[:, :rank]) * root[None, :], (vt[:rank] @ q2.T) * root[:, None]


def compose(first, second, weight):
    import numpy as np

    assert first.keys() == second.keys() and 0 <= weight <= 1
    merged = {}
    for a in first:
        if not a.endswith("lora_a"):
            continue
        b = a[:-1] + "b"
        A, B = compress(
            *[
                np.asarray(matrix, dtype=np.float32)
                for matrix in (first[a], first[b], second[a], second[b])
            ],
            weight
        )
        merged[a], merged[b] = np.ascontiguousarray(A), np.ascontiguousarray(B)
    assert merged.keys() == first.keys()
    return merged


def blend():
    import mlx.core as mx
    from policy import Policy

    start = time.monotonic()
    mx.set_cache_limit(512 * 1024**2)
    folder = RUNS / "evolve"
    meta = json.loads((folder / "training.json").read_text())
    if "blend" in meta:
        raise RuntimeError("已做过合并对照。")
    deployed = meta["selected"]
    incumbent = json.loads((folder / deployed / "dev.json").read_text())
    domain = DOMAINS["evolve"]
    dev = domain.cases("dev")
    examples = teacher(domain, dev)
    policy = Policy()
    policy.use(domain)
    policy.prefill([r.observation for r in examples])
    sources = ("contrast", "repair")
    matrices = [mx.load(str(folder / src / "adapters.safetensors")) for src in sources]
    rows = []
    best = None
    for weight in (0.25, 0.5, 0.75):
        new = compose(*matrices, weight)
        policy.model.load_weights([(k, mx.array(v)) for k, v in new.items()], strict=False)
        stats, traces = metrics(policy, dev, examples)
        verdict = gate(incumbent, traces)
        trial = dict(weight=weight, dev=stats, gate=verdict)
        rows.append(trial)
        score = (verdict["accept"], stats["passed"], stats["hits"], -stats["nll"])
        print(
            "纠偏权重比重",
            weight,
            "开发流程",
            stats["passed"],
            "/",
            stats["total"],
            "退步",
            len(verdict["lost"]),
            "换版合格",
            verdict["accept"],
            flush=True,
        )
        if best is None or score > best[0]:
            best = score, trial
            policy.save(folder / "blend")
    trial = best[1]
    policy.activate(folder / "blend")
    stats, traces = metrics(policy, dev, examples)
    assert gate(incumbent, traces) == trial["gate"]
    save_json(folder / "blend" / "dev.json", traces)
    meta["blend"] = dict(trial, sources=sources, compared=deployed, candidates=rows)
    if trial["gate"]["accept"]:
        meta["selected"] = "blend"
        meta["dev_passed"] = stats["passed"]
    meta["seconds"] = round(meta["seconds"] + time.monotonic() - start, 1)
    save_json(folder / "training.json", meta)
    print("选定", meta["selected"], meta["dev_passed"], "/", len(dev), flush=True)


if __name__ == "__main__":
    blend()
