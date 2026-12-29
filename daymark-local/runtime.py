"""Shared Qwen3 backbone and independent adapters. The application does not download or upload data."""
from pathlib import Path
import sys
import os

ROOT = Path(__file__).resolve().parent
ATELIER=ROOT.parent/'agent-tuning'
RUNS=ROOT/'runs'
sys.path.insert(0,str(ATELIER))
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TOKENIZERS_PARALLELISM']='false'


def load_policy():
    import mlx.core as mx
    from policy import Policy
    mx.set_cache_limit(384*1024**2)
    return Policy(101)
