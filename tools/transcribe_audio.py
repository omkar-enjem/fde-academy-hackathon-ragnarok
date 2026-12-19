"""Transcribe helpline recordings once with local Whisper and cache the transcript by file hash.
Usage: python tools/transcribe_audio.py [data_dir]
"""
import glob, hashlib, json, os, sys, wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, "app", "cache", "media")

def load_wav(path):
    with wave.open(path) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        a = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    if sr != 16000:  # linear resample to 16 kHz for Whisper
        a = np.interp(np.linspace(0, len(a), int(len(a) * 16000 / sr), endpoint=False), np.arange(len(a)), a)
    return a.astype(np.float32)

def main():
    import whisper
    model = whisper.load_model("base")
    for path in glob.glob(f"{DATA}/documents/**/*.wav", recursive=True):
        h = hashlib.sha256(open(path, "rb").read()).hexdigest()
        out = os.path.join(CACHE, h + ".json")
        if os.path.exists(out):
            continue
        r = model.transcribe(load_wav(path), language="en", fp16=False)
        json.dump({"file": os.path.basename(path), "engine": "openai-whisper base (local)", "text": r["text"].strip(),
                   "segments": [{"start": s["start"], "end": s["end"], "text": s["text"]} for s in r["segments"]]},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("transcribed", path)

if __name__ == "__main__":
    main()
