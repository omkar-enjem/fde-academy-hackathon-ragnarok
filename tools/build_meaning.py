"""Build the files that search by meaning needs, in app/cache/meaning. Run once, and again when the documents change.

  pip install -r app/requirements.txt -r tools/requirements-hybrid.txt
  python tools/build_meaning.py

It downloads all-MiniLM-L6-v2 (Apache 2.0, 83 MB) from the address Chroma uses, and shrinks it to 8-bit numbers."""
import hashlib
import io
import os
import sys
import tarfile
import tempfile
import urllib.request

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
URL = "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz"
SHA256 = "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3"
OUT = os.path.join(ROOT, "app", "cache", "meaning")


def model():
    from onnxruntime.quantization import QuantType, quantize_dynamic
    raw = urllib.request.urlopen(URL).read()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        sys.exit("The downloaded model is not the expected file; nothing was written.")
    os.makedirs(OUT, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar, tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(OUT, "tokenizer.json"), "wb") as f:
            f.write(tar.extractfile("onnx/tokenizer.json").read())
        full = os.path.join(tmp, "full.onnx")
        with open(full, "wb") as f:
            f.write(tar.extractfile("onnx/model.onnx").read())
        quantize_dynamic(full, os.path.join(OUT, "model.onnx"), weight_type=QuantType.QUInt8)


if __name__ == "__main__":
    if not os.path.exists(os.path.join(OUT, "model.onnx")):
        model()
    import ingest
    import meaning
    chunks, _ = ingest.load_chunks(os.environ.get("DATA_DIR", os.path.join(ROOT, "data")))
    m = meaning.Meaning()
    keys, vectors = [], []
    for text in dict.fromkeys(c["text"] for c in chunks):
        for v in m.pieces(text):
            keys.append(m.key(text)); vectors.append(v)
    np.savez_compressed(os.path.join(OUT, "vectors.npz"), keys=np.array(keys), vectors=np.array(vectors, dtype=np.float16))
    print(f"{len(chunks)} chunks, {len(vectors)} vectors in {OUT}")
