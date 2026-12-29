"""Expand official Qwen3-0.6B Q8_0 to an MLX-readable frozen fp16 checkpoint.

The original GGUF is read-only. This changes the storage format and does not
recover precision lost in quantization. No model-supplied Python code is run.
"""

import argparse
import json
from pathlib import Path

import gguf
import numpy as np
from safetensors.numpy import save_file

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "models" / "Qwen3-0.6B"
DIRECT = {"output_norm": "model.norm", "token_embd": "model.embed_tokens"}
BLOCK = {
    "attn_q": "self_attn.q_proj",
    "attn_k": "self_attn.k_proj",
    "attn_v": "self_attn.v_proj",
    "attn_output": "self_attn.o_proj",
    "attn_q_norm": "self_attn.q_norm",
    "attn_k_norm": "self_attn.k_norm",
    "attn_norm": "input_layernorm",
    "ffn_norm": "post_attention_layernorm",
    "ffn_gate": "mlp.gate_proj",
    "ffn_down": "mlp.down_proj",
    "ffn_up": "mlp.up_proj",
}


def mapped(name):
    key = name.removesuffix(".weight")
    if key in DIRECT:
        return DIRECT[key] + ".weight"
    prefix, index, suffix = key.split(".")
    if prefix != "blk":
        raise ValueError(name)
    return f"model.layers.{index}.{BLOCK[suffix]}.weight"


def unpack(source, target):
    cfg = json.loads((target / "config.json").read_text())
    assert cfg["model_type"] == "qwen3" and cfg["tie_word_embeddings"]
    assert (cfg["num_hidden_layers"], cfg["hidden_size"]) == (28, 1024)
    model = gguf.GGUFReader(str(source))
    assert len(model.tensors) == len(BLOCK) * cfg["num_hidden_layers"] + len(DIRECT)
    weights = {}
    for tensor in model.tensors:
        key = mapped(tensor.name)
        assert key not in weights
        if tensor.tensor_type not in (gguf.GGMLQuantizationType.Q8_0, gguf.GGMLQuantizationType.F32):
            raise ValueError("Expected official Q8_0 model: " + key)
        shape = tuple(int(x) for x in reversed(tensor.shape))
        arr = np.empty(shape, np.float16)
        # Avoid a large temporary float32 copy of the vocabulary matrix.
        for offset in range(0, len(arr), 4096):
            chunk = slice(offset, offset + 4096)
            arr[chunk] = gguf.dequantize(tensor.data[chunk], tensor.tensor_type)
            assert np.isfinite(arr[chunk]).all()
        weights[key] = arr
    assert weights["model.embed_tokens.weight"].shape == (cfg["vocab_size"], cfg["hidden_size"])
    total = sum(a.size for a in weights.values())
    save_file(weights, target / "model.safetensors", metadata={"format": "pt"})
    print(f"Loaded {len(weights)} tensors, {total:,} parameters from {source.name}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("gguf", type=Path)
    args = parser.parse_args()
    unpack(args.gguf, MODEL)
