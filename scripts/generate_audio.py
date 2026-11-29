"""Generate local development MP3s using the eSpeak NG British and American voices."""

import ctypes as ct
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import espeakng_loader as loader
import lameenc
from backend.db import ROOT, engine, rows, words

out = ROOT / "data/media/audio"
out.mkdir(parents=True, exist_ok=True)
lib = loader.load_library()
rate = lib.espeak_Initialize(2, 0, loader.get_data_path().encode(), 0)
if rate <= 0:
    raise RuntimeError("speech initialization failed")
blocks = []


@ct.CFUNCTYPE(ct.c_int, ct.POINTER(ct.c_short), ct.c_int, ct.c_void_p)
def receive(buf, n, _):
    if buf and n:
        blocks.append(ct.string_at(buf, n * 2))
    return 0


lib.espeak_SetSynthCallback(receive)
lib.espeak_SetParameter(1, 145, 0)
with engine.connect() as c:
    lex = rows(c, words)
for w in lex:
    for kind, voice, phrase in [
        ("uk", "en", w["term"]),
        ("us", "en-US", w["term"]),
        ("example", "en", w["en"]),
    ]:
        digest = sha256(phrase.encode()).hexdigest()[:12]
        target = out / f"{w['id']}-{kind}-{digest}.mp3"
        if target.exists():
            continue
        if lib.espeak_SetVoiceByName(voice.encode()):
            raise RuntimeError(voice)
        blocks.clear()
        raw = phrase.encode()
        if lib.espeak_Synth(raw, len(raw) + 1, 0, 1, 0, 1, None, None) or not blocks:
            raise RuntimeError(phrase)
        enc = lameenc.Encoder()
        enc.set_bit_rate(48)
        enc.set_in_sample_rate(rate)
        enc.set_channels(1)
        enc.set_quality(5)
        tmp = target.with_suffix(".part")
        tmp.write_bytes(enc.encode(b"".join(blocks)) + enc.flush())
        tmp.replace(target)
print("MP3 files", len(list(out.glob("*.mp3"))))
