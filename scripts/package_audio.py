"""Create resumable WeChat pronunciation packs from the generated MP3 files."""

from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
import json

root = Path(__file__).resolve().parents[1] / "data/media"
out = root / "offline"
out.mkdir(exist_ok=True)
groups = {}
for audio in sorted((root / "audio").glob("*.mp3")):
    prefix, number, kind, digest = audio.stem.split("-")
    groups.setdefault((int(number) - 1) // 50, []).append(
        (audio, f"{prefix}-{number}-{kind}.mp3")
    )
packs = []
for index, files in sorted(groups.items()):
    digest = sha256()
    tmp = out / f"{index}.tmp"
    with ZipFile(tmp, "w") as pack:
        for path, name in files:
            data = path.read_bytes()
            pack.writestr(name, data)
            digest.update(name.encode())
            digest.update(data)
    name = f"{index}-{digest.hexdigest()[:16]}"
    tmp.replace(out / (name + ".zip"))
    packs.append(name)
(out / "manifest.tmp").write_text(json.dumps(packs))
(out / "manifest.tmp").replace(out / "manifest.json")
