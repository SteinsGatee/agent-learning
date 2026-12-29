"""The same policy runs during training, closed-loop evaluation and local demos.

Each action code is one Qwen token. Score only the advertised tools. The model
has no access to a reference action, hidden scene metadata, future observations
or verifier results before tools publish them.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import os
from pathlib import Path
import time

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

import mlx.core as mx
import mlx.nn as nn
from mlx.utils import tree_flatten
from mlx_lm import load
from mlx_lm.models.base import create_attention_mask
from mlx_lm.tuner.utils import linear_to_lora_layers

from corpus import MODEL, messages, save_json

# Right-padding is future context. Causal attention excludes it at the selected row.
CONFIG = {
    "fine_tune_type": "lora",
    "num_layers": 6,
    "lora_parameters": {
        "keys": ["self_attn.q_proj", "self_attn.v_proj", "self_attn.o_proj"],
        "rank": 8,
        "scale": 4.0,
        "dropout": 0.0,
    },
}
BATCH = 8


def weight_map(model):
    return dict(tree_flatten(model.trainable_parameters()))


def batches(items, size=BATCH):
    for i in range(0, len(items), size):
        yield items[i : i + size]


def padded(items):
    lengths = [len(x) for x in items]
    width = math.ceil(max(lengths) / 16) * 16
    x = mx.array([ids + [0] * (width - len(ids)) for ids in items], dtype=mx.int32)
    return x, mx.array(lengths) - 1


def suffix_logits(model, hidden, positions, action_head, layer_count):
    mask = create_attention_mask(hidden)
    for layer in model.layers[-layer_count:]:
        hidden = layer(hidden, mask)
    final = model.model.norm(hidden[mx.arange(len(positions)), positions])
    # Qwen3-0.6B ties input embeddings and output weights. This is the same
    # projection as the full LM head indexed at the allowed action ids.
    return (final @ action_head.T).astype(mx.float32)


@dataclass
class Feature:
    hidden: mx.array
    position: int


class Policy:
    def __init__(self, seed=37):
        if not (MODEL / "model.safetensors").exists():
            raise FileNotFoundError("先按 README 准备 Qwen3-0.6B 权重。")
        mx.random.seed(seed)
        self.model, self.tokenizer = load(str(MODEL))
        if not self.model.args.tie_word_embeddings or self.model.args.model_type != "qwen3":
            raise ValueError("需要使用共享输入输出嵌入的 Qwen3 底座。")
        self.model.freeze()
        self.layer_count = CONFIG["num_layers"]
        linear_to_lora_layers(self.model, self.layer_count, CONFIG["lora_parameters"])
        self.model.eval()
        self.base = weight_map(self.model)
        assert self.base and all(k.endswith((".lora_a", ".lora_b")) for k in self.base)
        assert len(self.base) == 2 * self.layer_count * len(CONFIG["lora_parameters"]["keys"])
        mx.eval(self.base)
        self.trainable = sum(w.size for w in self.base.values())
        self.domain = None
        self.cache = {}
        self.ids = {}
        self.head = None
        self.codes = ()

    def use(self, domain):
        self.domain = domain
        self.cache.clear()
        self.ids.clear()
        self.codes = tuple(domain.ACTIONS)
        ids = [self.tokenizer.encode(code, add_special_tokens=False) for code in self.codes]
        if any(len(i) != 1 for i in ids):
            raise ValueError("每项动作须对应一个 token。")
        self.action_ids = [i[0] for i in ids]
        assert len(set(self.action_ids)) == len(self.action_ids)
        self.head = self.model.model.embed_tokens.weight[mx.array(self.action_ids)]
        mx.eval(self.head)

    def activate(self, adapter=None):
        desired = self.base if adapter is None else mx.load(str(Path(adapter) / "adapters.safetensors"))
        if set(desired) != set(self.base) or any(desired[k].shape != w.shape for k, w in self.base.items()):
            raise ValueError("适配器与当前底座不匹配。")
        self.model.load_weights(list(desired.items()), strict=False)
        self.model.eval()
        mx.eval(weight_map(self.model))

    def save(self, folder):
        folder.mkdir(parents=True, exist_ok=True)
        save_json(folder / "adapter_config.json", CONFIG)
        mx.save_safetensors(str(folder / "adapters.safetensors"), weight_map(self.model))

    def encode(self, observation):
        if observation not in self.ids:
            rendered = self.tokenizer.apply_chat_template(
                messages(self.domain, observation),
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
            ids = self.tokenizer.encode(rendered, add_special_tokens=False)
            if len(ids) > 1024:
                raise ValueError("当前状态超过 1024 tokens，请精简输入。")
            self.ids[observation] = list(ids)
        return self.ids[observation]

    def prefill(self, observations, progress=False):
        """Cache only frozen-layer outputs. They remain valid across LoRA updates."""
        missing = [s for s in dict.fromkeys(observations) if s not in self.cache]
        missing.sort(key=lambda s: len(self.encode(s)))
        start = time.monotonic()
        for group in batches(missing):
            tokens, pos = padded([self.ids[s] for s in group])
            h = self.model.model.embed_tokens(tokens)
            mask = create_attention_mask(h)
            for layer in self.model.layers[: -self.layer_count]:
                h = layer(h, mask)
            h = mx.stop_gradient(h)
            mx.eval(h)
            for i, text in enumerate(group):
                n = len(self.ids[text])
                self.cache[text] = Feature(h[i, :n], n - 1)
            if progress and len(self.cache) % 80 < len(group):
                print(
                    "  已编码",
                    len(self.cache),
                    "条可见状态，用时",
                    round(time.monotonic() - start, 1),
                    "秒",
                    flush=True,
                )

    def features(self, texts):
        feats = [self.cache[t] for t in texts]
        width = math.ceil(max(f.position + 1 for f in feats) / 16) * 16
        h = mx.stack([mx.pad(f.hidden, [(0, width - f.position - 1), (0, 0)]) for f in feats])
        return h, mx.array([f.position for f in feats])

    def score(self, texts):
        self.prefill(texts)
        outputs = []
        for batch in batches(texts):
            h, pos = self.features(batch)
            logits = suffix_logits(self.model, h, pos, self.head, self.layer_count)
            probs = mx.softmax(logits, axis=-1, precise=True)
            outputs.extend(probs.tolist())
        return outputs

    def choose(self, observation, excluded=()):
        probs = self.score([observation])[0]
        eligible = [i for i, code in enumerate(self.codes) if code not in excluded]
        ranked = sorted(eligible, key=probs.__getitem__, reverse=True)
        remaining = sum(probs[i] for i in eligible)
        if remaining > 0:
            probs = [p / remaining for p in probs]
        return [
            {"letter": self.codes[i], "action": self.domain.ACTIONS[self.codes[i]], "p": round(probs[i], 6)}
            for i in ranked[:3]
        ]

    def check_projection(self, observation):
        ids = self.encode(observation)
        raw = self.model(mx.array([ids]))[0, -1][mx.array(self.action_ids)].astype(mx.float32)
        full = mx.softmax(raw, axis=-1).tolist()
        short = self.score([observation])[0]
        diff = max(abs(x - y) for x, y in zip(full, short))
        if diff > 0.035 or max(range(len(full)), key=full.__getitem__) != max(
            range(len(short)), key=short.__getitem__
        ):
            raise AssertionError(("action projection mismatch", diff, full, short))
        return diff
