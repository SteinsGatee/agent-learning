"""Fit Qwen3 action policies, then learn from failed feedback rollouts.

This program deliberately does not read the held-out test set. Run exam.py on
the frozen adapters only after all training and model selection have finished.
"""

import argparse
import math
from random import Random
import time

from corpus import DOMAINS, RUNS, teacher, save_json, check_targets
from evaluate import closed_loop, gate, metrics, repair_examples
from policy import Policy, BATCH, batches, suffix_logits

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim


def learn_epochs(
    policy, rows, dev, references, directory, *, epochs, rate, seed, incumbent=None, paired=False
):
    """Train only the adapter leaves. A given group is padded on the right."""
    model = policy.model
    rng = Random(seed)
    optimizer = optim.AdamW(learning_rate=rate, weight_decay=0.01)
    best, records, step = None, [], 0
    policy.prefill([r.observation for r in rows], progress=True)
    order = sorted(rows, key=lambda r: len(policy.ids[r.observation]))
    buckets = list(batches(order, BATCH * 5))
    if paired:
        assert len(rows) % BATCH == 0
        buckets = list(batches(rows, BATCH))
    total = sum(math.ceil(len(group) / BATCH) for group in buckets) * epochs
    warmup = min(12, max(1, total // 10))

    def loss_fn(net, hidden, positions, target):
        logits = suffix_logits(net, hidden, positions, policy.head, policy.layer_count)
        return nn.losses.cross_entropy(logits, target, reduction="mean")

    value_grad = nn.value_and_grad(model, loss_fn)
    for epoch in range(1, epochs + 1):
        started = time.monotonic()
        model.train()
        # Shuffle both length buckets and their contents on each epoch.
        groups = []
        for bucket in buckets:
            rng.shuffle(bucket)
            groups.extend(batches(bucket))
        rng.shuffle(groups)
        losses = 0
        for group in groups:
            step += 1
            fraction = max(0, step - warmup) / max(1, total - warmup)
            optimizer.learning_rate = (
                rate * min(1, step / warmup) * (0.22 + 0.78 * math.cos(fraction * math.pi / 2) ** 2)
            )
            hidden, positions = policy.features([r.observation for r in group])
            target = mx.array([policy.codes.index(r.letter) for r in group])
            loss, gradients = value_grad(model, hidden, positions, target)
            gradients, _ = optim.clip_grad_norm(gradients, 1.0)
            optimizer.update(model, gradients)
            mx.eval(model.trainable_parameters(), optimizer.state, loss)
            batch_loss = float(loss.item())
            if not math.isfinite(batch_loss):
                raise ValueError(f"Non-finite loss at update {step}.")
            losses += batch_loss * len(group)
            if step == 1 or step % 20 == 0:
                print(f"  更新 {step}/{total}，批次交叉熵 {batch_loss:.4f}", flush=True)
        model.eval()
        stat, traces = metrics(policy, dev, references)
        decision = gate(incumbent, traces) if incumbent is not None else None
        checkpoint = dict(
            epoch=epoch,
            updates=step,
            train_nll=round(losses / len(order), 6),
            dev=stat,
            seconds=round(time.monotonic() - started, 1),
            gate=decision,
        )
        records.append(checkpoint)
        print(
            f"  第 {epoch} 轮，训练损失 {checkpoint['train_nll']:.4f}，开发集任务 "
            f"{stat['passed']}/{stat['total']}，参考决策 {stat['hits']}/{stat['decisions']}，"
            f"{checkpoint['seconds']} 秒",
            flush=True,
        )
        # With corrections, a single regression on the development tasks
        # disqualifies the new candidate. Do not trade old skills for new ones.
        score = (decision is None or decision["accept"], stat["passed"], stat["hits"], -stat["nll"])
        if best is None or score > best[0]:
            best = (score, checkpoint, traces)
            policy.save(directory)
        save_json(directory / "epochs.json", records)

    policy.activate(directory)
    check, checked = metrics(policy, dev, references)
    # Real inference outcomes, not in-memory optimizer state, determine release.
    assert [r["success"] for r in checked] == [r["success"] for r in best[2]]
    save_json(directory / "dev.json", checked)
    return dict(epoch=best[1]["epoch"], dev=check, epochs=records), checked


def fit(domain_id):
    start = time.monotonic()
    domain = DOMAINS[domain_id]
    root = RUNS / domain_id
    policy = Policy()
    policy.use(domain)
    train = domain.cases("train")
    dev = domain.cases("dev")
    feedback = domain.cases("feedback")
    train_rows = teacher(domain, train)
    dev_rows = teacher(domain, dev)
    print(
        f"\n{domain.NAME}，{len(train)} 项任务，{len(train_rows)} 次决策，训练 {policy.trainable:,} 个参数",
        flush=True,
    )
    difference = policy.check_projection(dev_rows[0].observation)
    baseline, base_traces = metrics(policy, dev, dev_rows)
    save_json(root / "base" / "dev.json", base_traces)
    print("  初始开发集任务", baseline["passed"], "/", baseline["total"], flush=True)

    initial, previous = learn_epochs(
        policy, train_rows, dev, dev_rows, root / "initial", epochs=4, rate=0.00024, seed=37
    )
    version = "initial" if initial["dev"]["passed"] > baseline["passed"] else "base"
    retained = previous if version == "initial" else base_traces
    if version == "base":
        policy.activate()
    sampled = closed_loop(policy, feedback)
    failed, repairs = repair_examples(domain, feedback, sampled)
    save_json(root / "feedback.json", sampled)
    save_json(root / "corrections.json", [r.__dict__ for r in repairs])
    info = {
        "domain": domain_id,
        "train": len(train),
        "decisions": len(train_rows),
        "dev_tasks": len(dev),
        "trainable": policy.trainable,
        "projection_delta": difference,
        "base": baseline,
        "initial": initial,
        "feedback": {
            "total": len(feedback),
            "failed": sum(not t["success"] for t in sampled),
            "correction_states": len(repairs),
            "reference_rows": len(failed),
        },
    }
    print("  反馈任务", info["feedback"], flush=True)
    if repairs:
        # Rehearse original tasks while emphasizing the learner's concrete errors.
        correction_set = train_rows + failed * 2 + repairs * 4
        check_targets(correction_set)
        repaired, contender = learn_epochs(
            policy,
            correction_set,
            dev,
            dev_rows,
            root / "repair",
            epochs=2,
            rate=0.00011,
            seed=89,
            incumbent=retained,
        )
        decision = gate(retained, contender)
        info.update(repair=repaired, gate=decision)
        if decision["accept"]:
            version = "repair"
            retained = contender
    info["selected"] = version
    info["rounds"] = 2 if repairs else 1
    info["dev_passed"] = sum(t["success"] for t in retained)
    info["seconds"] = round(time.monotonic() - start, 1)
    info["peak_gib"] = round(mx.get_peak_memory() / 1024**3, 3)
    print("  选定", version, "耗时", info["seconds"], "秒，MLX 峰值", info["peak_gib"], "GiB", flush=True)
    save_json(root / "training.json", info)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("agent", choices=tuple(DOMAINS))
    args = parser.parse_args()
    mx.set_cache_limit(512 * 1024**2)
    fit(args.agent)
