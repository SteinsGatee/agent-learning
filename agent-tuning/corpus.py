"""Build one-step demonstrations, keeping complete tasks in disjoint splits."""

from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path

import evolve
import multi
import personal

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"
DATA = ROOT / "datasets"
MODEL = ROOT / "models" / "Qwen3-0.6B"
DOMAINS = {"multi": multi, "personal": personal, "evolve": evolve}


@dataclass(frozen=True)
class Example:
    episode: str
    index: int
    observation: str
    letter: str


def system_text(domain):
    choices = "\n".join(f"{code}. {action}" for code, action in domain.ACTIONS.items())
    return f"你是{domain.NAME}的调度员。{domain.INSTRUCTION}\n{choices}\n从工具表中选择下一步。只输出一个大写字母。"


def messages(domain, observation):
    return [
        {"role": "system", "content": system_text(domain)},
        {"role": "user", "content": observation},
    ]


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False)


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".part")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    temp.replace(path)


def teacher(domain, cases):
    """Never invoked by the online runner. Only the visible pre-action state enters the prompt."""
    rows = []
    for case in cases:
        env = domain.Session(case)
        for index in range(8):
            text = env.observe()
            code = env.oracle()
            assert code in domain.ACTIONS and case["request"] in text
            rows.append(Example(case["id"], index, text, code))
            env.step(code)
            if env.done:
                break
        if not env.done or not env.success:
            raise ValueError("Reference policy failed: " + case["id"])
    return rows


def check_targets(rows):
    labels = {}
    for r in rows:
        if labels.setdefault(r.observation, r.letter) != r.letter:
            raise ValueError("同一可见状态出现冲突动作：" + r.episode)
    return labels


def build(key):
    domain = DOMAINS[key]
    folder = DATA / key
    folder.mkdir(parents=True, exist_ok=True)
    seen_ids, seen_prompts, seen_requests = set(), set(), set()
    counts = {}
    for split in ("train", "feedback", "dev", "test", "demo"):
        cases = domain.cases(split)
        assert cases == domain.cases(split)
        ids = {x["id"] for x in cases}
        requests = {x["request"] for x in cases}
        assert len(ids) == len(cases) and ids.isdisjoint(seen_ids)
        assert requests.isdisjoint(seen_requests), (key, split, "Repeated request")
        seen_ids.update(ids)
        seen_requests.update(requests)
        # Public prompts only. Keep test and demo labels out of the training material.
        (folder / (split + ".tasks.jsonl")).write_text("".join(dumps(c) + "\n" for c in cases))
        counts[split] = {"tasks": len(cases)}
        if split in ("test", "demo"):
            continue
        rows = teacher(domain, cases)
        targets = check_targets(rows)
        assert seen_prompts.isdisjoint(targets), (key, split, "Repeated visible state")
        seen_prompts.update(targets)
        counts[split].update(
            decisions=len(rows), actions=dict(sorted(Counter(r.letter for r in rows).items()))
        )
        (folder / (split + ".jsonl")).write_text(
            "".join(
                dumps(
                    {
                        "messages": messages(domain, r.observation)
                        + [{"role": "assistant", "content": r.letter}]
                    }
                )
                + "\n"
                for r in rows
            )
        )
    save_json(folder / "splits.json", counts)
    return counts


if __name__ == "__main__":
    for task in DOMAINS:
        print(task, dumps(build(task)))
