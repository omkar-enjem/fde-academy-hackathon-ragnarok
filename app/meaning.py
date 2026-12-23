"""Search by meaning: a small embedding model (all-MiniLM-L6-v2, 8-bit) turns text into vectors on this machine, so no
key and no internet are needed. Off unless SEARCH=hybrid. Build the files once with: python tools/build_meaning.py"""
import hashlib
import os

import numpy as np

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache", "meaning")
MAX_TOKENS = 256      # the model reads no further, so a longer chunk is cut into pieces and its best piece counts


class Meaning:
    def __init__(self, folder=HERE):
        import onnxruntime
        from tokenizers import Tokenizer
        self.tokenizer = Tokenizer.from_file(os.path.join(folder, "tokenizer.json"))
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()
        opts = onnxruntime.SessionOptions()
        opts.intra_op_num_threads = 1       # Vercel's free plan gives one processor
        self.session = onnxruntime.InferenceSession(os.path.join(folder, "model.onnx"), opts, providers=["CPUExecutionProvider"])
        self.vectors = {}
        saved = os.path.join(folder, "vectors.npz")
        if os.path.exists(saved):
            z = np.load(saved)
            for key, vec in zip(z["keys"], z["vectors"].astype(np.float32)):
                self.vectors.setdefault(str(key), []).append(vec)

    def embed(self, ids):
        ids = np.array([ids], dtype=np.int64)
        ones = np.ones_like(ids)
        out = self.session.run(None, {"input_ids": ids, "attention_mask": ones, "token_type_ids": np.zeros_like(ids)})[0][0]
        v = out.mean(axis=0)
        return v / np.linalg.norm(v)

    def pieces(self, text):
        ids = self.tokenizer.encode(text).ids
        start, end, body, size = ids[0], ids[-1], ids[1:-1], MAX_TOKENS - 2
        return [self.embed([start] + body[i:i + size] + [end]) for i in range(0, max(len(body), 1), size)]

    @staticmethod
    def key(text):
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

    def scores(self, question, chunks):
        """Closeness of the question to each chunk, from -1 to 1. A chunk without a saved vector is embedded on first use."""
        q = self.pieces(question)[0]
        out = []
        for c in chunks:
            k = self.key(c["text"])
            if k not in self.vectors:
                self.vectors[k] = self.pieces(c["text"])
            out.append(max(float(q @ v) for v in self.vectors[k]))
        return np.array(out)
