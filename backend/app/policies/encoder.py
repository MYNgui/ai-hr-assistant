from functools import lru_cache
from pathlib import Path
from threading import Lock

import numpy as np
import onnxruntime as ort
from tokenizers import Padding, Tokenizer, Truncation

ROOT = Path(__file__).resolve().parents[2] / "encoder"
lock = Lock()


@lru_cache(maxsize=1)
def encoder():
    tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
    tokenizer.truncation = Truncation(max_length=512)
    tokenizer.padding = Padding(pad_id=1, pad_token="<pad>")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    model = ort.InferenceSession(str(ROOT / "model_quantized.onnx"), options,
                                 providers=["CPUExecutionProvider"])
    return tokenizer.compile(), model


def embed(texts: list[str], *, query=False):
    prefix = "query: " if query else "passage: "
    vectors = []
    for start in range(0, len(texts), 4):
        with lock:
            tokenizer, model = encoder()
            tokens = tokenizer.encode_batch([prefix + t for t in texts[start:start + 4]])
            mask = np.array([t.attention_mask for t in tokens], dtype=np.int64)
            ids = np.array([t.ids for t in tokens], dtype=np.int64)
            hidden = model.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)})[0]
        # Mean pool non-padding tokens, then normalize each passage independently.
        pooled = (hidden * mask[..., None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
        vectors.extend((pooled / np.linalg.norm(pooled, axis=1, keepdims=True)).tolist())
    return vectors
