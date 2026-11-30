"""Meridian's bulk-order kit: keep it current from their website.

Meridian's bulk-order page builds its kit files (product list, team designs,
template, example, AI instructions) in the browser from one data file,
bulk-order-data-vN.json, whose address changes with each update. So the app
reads the page, finds the data file, and builds the same files the page would.

The kit that ships with the app lives beside this file. A newer one fetched
from Meridian is saved in the user's data folder (it survives a new build) and
used whenever its version date is newer than the built-in one.
"""
from __future__ import annotations

import csv
import io
import json
import re
import shutil
import time
import urllib.parse
import urllib.request
from pathlib import Path

from .. import paths

PAGE = "https://www.meridianprofessionalimaging.com/site/bulk-order"
HERE = Path(__file__).resolve().parent
FILES = ("products.csv", "designs.csv", "template.csv", "example.csv", "INSTRUCTIONS.md")
DESIGN_COLS = ["product_code", "design_name", "website_page", "photos", "text_fields"]
CHECK_EVERY = 7 * 24 * 3600  # the automatic check: once a week


def user_dir() -> Path:
    return paths.data_dir() / "meridian-kit"


def _read_json(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def builtin_version() -> str:
    try:
        return (HERE / "KIT_VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def saved_version() -> str:
    d = user_dir()
    return _read_json(d / "kit.json").get("version", "") if (d / "products.csv").is_file() else ""


def active_dir() -> Path:
    """Where the kit in use lives: the saved one when it's newer than the built-in one."""
    return user_dir() if saved_version() > builtin_version() else HERE


def active_version() -> str:
    return max(saved_version(), builtin_version())


# ------------------------------------------------------------- download --
def _get(url: str, timeout: float) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "KeeperStudio (Meridian kit update)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - fixed https site
        return r.read()


def data_url(page_html: str) -> str:
    m = re.search(r"DATA_URL\s*=\s*['\"]([^'\"]+)['\"]", page_html) or \
        re.search(r"['\"]([^'\"\s]*bulk-order-data[^'\"\s]*\.json)['\"]", page_html)
    if not m:
        raise LookupError("Couldn't find Meridian's order kit on their bulk-order page. "
                          "They may have changed the page; the kit in Keeper Studio is still used.")
    return urllib.parse.urljoin(PAGE, m.group(1))


def fetch(timeout: float = 25) -> dict:
    """Meridian's current kit data: {version, products, designs, template, example, claude}."""
    try:
        html = _get(PAGE, timeout).decode("utf-8", "replace")
        d = json.loads(_get(data_url(html), timeout).decode("utf-8"))
    except LookupError:
        raise
    except Exception as e:  # noqa: BLE001 - offline, blocked, a bad answer
        raise ConnectionError(f"Couldn't reach Meridian's website ({e.__class__.__name__}). Check the internet connection and try again.") from None
    if not isinstance(d, dict) or not d.get("products") or not isinstance(d.get("designs"), list):
        raise LookupError("Meridian's order kit didn't look right, so nothing was changed.")
    return d


def _csv(rows: list[dict], cols: list[str]) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def build_files(d: dict) -> dict[str, str]:
    """The kit files, built the way Meridian's page builds its downloads."""
    origin = "https://www.meridianprofessionalimaging.com"
    designs = [{"product_code": x.get("code", ""), "design_name": x.get("name", ""),
                "website_page": origin + (x.get("page") or ""), "photos": x.get("photos", ""),
                "text_fields": x.get("fields", "")} for x in d["designs"]]
    return {
        "products.csv": _csv(d["products"], list(d["products"][0].keys())),
        "designs.csv": _csv(designs, DESIGN_COLS),
        "template.csv": d.get("template") or "",
        "example.csv": d.get("example") or "",
        "INSTRUCTIONS.md": (d.get("claude") or "").replace("# Instructions for Claude:", "# Instructions for AI:"),
    }


# ---------------------------------------------------------------- compare --
def _rows(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text.lstrip("﻿"))))


def _file(name: str) -> str:
    try:
        return (active_dir() / name).read_text(encoding="utf-8-sig")
    except OSError:
        return ""


def diff(files: dict[str, str], used: dict[str, str] | None = None) -> dict:
    """What changed from the kit in use. used: Meridian code -> your item's name."""
    used = used or {}
    old = {r["product_code"].strip(): r for r in _rows(_file("products.csv"))}
    new = {r["product_code"].strip(): r for r in _rows(files["products.csv"])}
    price = lambda r: (r.get("base_price_usd") or "").strip()  # noqa: E731
    changed = [{"code": c, "name": new[c].get("product_name", ""), "was": price(old[c]), "now": price(new[c]), "yours": used.get(c, "")}
               for c in sorted(old.keys() & new.keys()) if price(old[c]) != price(new[c])]
    changed.sort(key=lambda x: (not x["yours"], x["code"]))
    dkey = lambda r: (r.get("product_code", "").strip(), r.get("design_name", "").strip())  # noqa: E731
    od = {dkey(r) for r in _rows(_file("designs.csv"))}
    nd = {dkey(r) for r in _rows(files["designs.csv"])}
    return {
        "added": [{"code": c, "name": new[c].get("product_name", "")} for c in sorted(new.keys() - old.keys())],
        "removed": [{"code": c, "name": old[c].get("product_name", ""), "yours": used.get(c, "")} for c in sorted(old.keys() - new.keys())],
        "price": changed,
        "designs_added": len(nd - od), "designs_removed": len(od - nd),
        # your price list points at a code Meridian no longer lists: that item can't be ordered
        "broken": [{"code": c, "yours": n} for c, n in sorted(used.items()) if c and c not in new],
        "other_files": [n for n in ("template.csv", "INSTRUCTIONS.md") if files[n].strip() != _file(n).strip()],
    }


# ------------------------------------------------------------------ apply --
def apply(d: dict) -> str:
    """Save the kit as the one in use. Returns its version."""
    files = build_files(d)
    dest = user_dir()
    tmp = dest.with_name(dest.name + ".new")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for name, text in files.items():
        (tmp / name).write_text(text, encoding="utf-8", newline="")
    version = str(d.get("version") or time.strftime("%Y-%m-%d"))
    (tmp / "kit.json").write_text(json.dumps({"version": version, "applied": time.time()}), encoding="utf-8")
    old_check = _read_json(dest / "check.json")
    shutil.rmtree(dest, ignore_errors=True)
    tmp.rename(dest)
    _write_check({**old_check, "latest": version})
    return version


# ------------------------------------------------------------ weekly check --
def _write_check(c: dict) -> None:
    try:
        user_dir().mkdir(parents=True, exist_ok=True)
        (user_dir() / "check.json").write_text(json.dumps(c), encoding="utf-8")
    except OSError:
        pass


def last_check() -> dict:
    return _read_json(user_dir() / "check.json")


def check_due() -> bool:
    return time.time() - float(last_check().get("checked") or 0) > CHECK_EVERY


def note_check(version: str) -> None:
    _write_check({"checked": time.time(), "latest": version})


def status() -> dict:
    c = last_check()
    latest = c.get("latest", "")
    return {"version": active_version(), "builtin": builtin_version(), "checked": c.get("checked") or 0,
            "latest": latest, "newer": bool(latest) and latest > active_version()}
