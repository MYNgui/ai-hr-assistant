"""Fetch the pinned multilingual E5 export during setup, never during requests."""
from pathlib import Path
from urllib.request import urlopen
from shutil import copyfileobj
from hashlib import sha256

BASE = "https://huggingface.co/Xenova/multilingual-e5-small/resolve/761b726dd34fb83930e26aab4e9ac3899aa1fa78/"
target = Path(__file__).parent / "encoder"
target.mkdir(exist_ok=True)
for name, expected in {
    "onnx/model_quantized.onnx": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}.items():
    dest = target / Path(name).name
    with urlopen(BASE + name, timeout=120) as source, dest.open("wb") as output:
        copyfileobj(source, output)
    if sha256(dest.read_bytes()).hexdigest() != expected:
        dest.unlink()
        raise ValueError(f"Unexpected checksum for {name}")
