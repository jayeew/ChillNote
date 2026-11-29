import json
from functools import lru_cache
from hashlib import sha256
from io import BytesIO

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError

from .db import ROOT


@lru_cache(maxsize=8)
def mapping(folder):
    file = ROOT / "data/media" / folder / "index.json"
    return json.loads(file.read_text()) if file.is_file() else {}


def upload_image(raw):
    if len(raw) > 3_000_000:
        raise HTTPException(413, "图片大于 3 MB")
    try:
        with Image.open(BytesIO(raw)) as src:
            if src.width * src.height > 16_000_000:
                raise ValueError
            src.thumbnail((1024, 1024))
            im = src.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(400, "请选择有效的小尺寸图片")
    folder = ROOT / "data/media/uploads"
    folder.mkdir(exist_ok=True)
    key = sha256(raw).hexdigest() + ".jpg"
    from uuid import uuid4

    tmp = folder / (uuid4().hex + ".tmp")
    im.save(tmp, format="JPEG", quality=86)
    tmp.replace(folder / key)
    return "/media/uploads/" + key
