"""Hand fixes for Extract: brush the cut-out back (restore) or away (erase).

Kept beside the cut-outs in a hidden .refine folder, never touching the original photo:
  <stem>.auto.png   the model's own mask (full size), saved the first time you refine
  <stem>.edits.png  your brushing at working size: red = restored, green = erased
The finished <stem>.png is always auto mask + your brushing, so re-running Extract
keeps your fixes (they are put back on the new mask)."""
from __future__ import annotations

import base64, io, json, os, tempfile, time
from pathlib import Path

import numpy as np
from PIL import Image

WORK = 2400   # long side of the working copy the brushes paint on

Image.MAX_IMAGE_PIXELS = None


def _src(path: str) -> str:
    from . import retouch
    return retouch.source_path(path)


def _files(path: str, out_dir: str) -> dict:
    stem = Path(path).stem
    out = Path(out_dir); rd = out / ".refine"
    return {"cut": out / f"{stem}.png", "auto": rd / f"{stem}.auto.png", "edits": rd / f"{stem}.edits.png", "dir": rd}


def _write_png(img: Image.Image, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    img.save(tmp, format="PNG")
    for i in range(6):          # Windows can hold a file briefly (preview, antivirus)
        try:
            os.replace(tmp, dest); return
        except PermissionError:
            time.sleep(.25 * (i + 1))
    os.replace(tmp, dest)


def _work_size(w: int, h: int) -> tuple[int, int]:
    k = min(1.0, WORK / max(w, h))
    return max(1, round(w * k)), max(1, round(h * k))


def _src_image(path: str, size: tuple[int, int]) -> Image.Image:
    """The photo exactly as Extract saw it. rembg turns the photo upright from its
    camera orientation tag, so do the same; fall back to the raw pixels if only those fit."""
    from PIL import ImageOps
    raw = Image.open(_src(path))
    up = ImageOps.exif_transpose(raw).convert("RGB")
    img = up if up.size == size or raw.size != size else raw.convert("RGB")
    return img if img.size == size else img.resize(size, Image.LANCZOS)


def _ensure_auto(f: dict) -> Image.Image:
    """The model's mask; saved from the cut-out the first time."""
    if f["auto"].is_file():
        return Image.open(f["auto"]).convert("L")
    a = Image.open(f["cut"]).getchannel("A")
    _write_png(a, f["auto"])
    return a


def load(path: str, out_dir: str) -> dict:
    """Working-size copies for the brushes: the photo, the model's mask and your edits so far."""
    f = _files(path, out_dir)
    if not f["cut"].is_file():
        raise FileNotFoundError("Extract this photo first.")
    auto = _ensure_auto(f)
    src = _src_image(path, auto.size)
    ww, wh = _work_size(*auto.size)
    tmp = Path(tempfile.gettempdir()) / "KeeperStudio refine"; tmp.mkdir(parents=True, exist_ok=True)
    key = f"{abs(hash((path, out_dir))) % 10**10}"
    sp, ap, ep = tmp / f"{key}.src.jpg", tmp / f"{key}.auto.png", tmp / f"{key}.edits.png"
    src.resize((ww, wh), Image.LANCZOS).save(sp, quality=92)
    auto.resize((ww, wh), Image.LANCZOS).save(ap)
    has_edits = f["edits"].is_file()
    if has_edits:
        e = Image.open(f["edits"]).convert("RGB")
        if e.size != (ww, wh):
            e = e.resize((ww, wh), Image.BILINEAR)
        e.save(ep)
    return {"w": ww, "h": wh, "full": list(auto.size), "src": str(sp), "auto": str(ap),
            "edits": str(ep) if has_edits else None, "stamp": time.time()}


def _decode(data_url: str) -> Image.Image:
    raw = base64.b64decode(data_url.split(",", 1)[1])
    return Image.open(io.BytesIO(raw))


def _compose(path: str, f: dict, auto: Image.Image, edits: Image.Image | None) -> None:
    """Finished cut-out = photo colours + (model mask + restored − erased)."""
    src = _src_image(path, auto.size)
    a = np.asarray(auto, np.int16)
    if edits is not None:
        e = np.asarray(edits.convert("RGB").resize(auto.size, Image.BILINEAR), np.int16)
        a = a + e[..., 0] - e[..., 1]
    alpha = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    out = src.copy(); out.putalpha(alpha)
    _write_png(out, f["cut"])


def save(path: str, out_dir: str, edits_data_url: str) -> dict:
    f = _files(path, out_dir)
    auto = _ensure_auto(f)
    edits = _decode(edits_data_url).convert("RGB")
    _write_png(edits, f["edits"])
    _compose(path, f, auto, edits)
    return {"path": str(f["cut"]), "stamp": time.time()}


def reset(path: str, out_dir: str) -> dict:
    """Start over: drop your brushing and go back to the model's cut-out."""
    f = _files(path, out_dir)
    if f["edits"].is_file():
        f["edits"].unlink()
    if f["auto"].is_file():
        _compose(path, f, Image.open(f["auto"]).convert("L"), None)
    return {"path": str(f["cut"]), "stamp": time.time()}


def after_extract(path: str, out_dir: str) -> None:
    """Called after Extract writes a fresh cut-out: keep its mask as the new model mask
    and put your brushing back on top."""
    f = _files(path, out_dir)
    if not f["edits"].is_file() or not f["cut"].is_file():
        if f["auto"].is_file():      # no hand fixes: an old saved mask would be stale
            f["auto"].unlink()
        return
    auto = Image.open(f["cut"]).getchannel("A")
    _write_png(auto, f["auto"])
    _compose(path, f, auto, Image.open(f["edits"]))


def has_edits(path: str, out_dir: str) -> bool:
    return _files(path, out_dir)["edits"].is_file()
