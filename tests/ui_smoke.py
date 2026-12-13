"""Screen smoke test: open every tab and click through Orders in a real browser.

Runs the app's own local server with a throwaway data folder and a few
made-up photos, then drives the page with Playwright (Chromium). Any script
error on the page fails the test, so a change that breaks a screen fails the
build instead of crashing on Jamie's PC.

    pip install playwright && python -m playwright install chromium
    python tests/ui_smoke.py            (KS_CHROME=/path/to/chrome to use another browser)

Not part of `unittest discover` (it needs a browser); the build runs it separately.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="ks-ui-smoke-"))
# Playwright finds its browsers under LOCALAPPDATA, which is about to point at the
# throwaway data folder, so pin it to where `playwright install` put them.
if os.name == "nt" and not os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "ms-playwright")
os.environ["LOCALAPPDATA"] = str(TMP / "data")  # Windows
os.environ["XDG_DATA_HOME"] = str(TMP / "data")  # Linux
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, ImageDraw  # noqa: E402

from keeperstudio import server  # noqa: E402

STEPS: list[str] = []


def photos() -> Path:
    d = TMP / "Shoot"
    d.mkdir(parents=True)
    for i, (w, h) in enumerate([(1200, 1600)] * 5 + [(1600, 1200)]):
        im = Image.new("RGB", (w, h), (40 + i * 20, 50, 70))
        ImageDraw.Draw(im).ellipse([w // 2 - 120, h // 4, w // 2 + 120, h // 4 + 240], fill=(220, 180, 150))
        im.save(d / f"IMG_{5370 + i}.JPG", quality=85)
    return d


def api(port: int, path: str, body: dict) -> dict:
    r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(),
                               headers={"X-KS-Token": server.TOKEN, "Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=30).read())


def seed(port: int) -> None:
    sid = api(port, "/api/orders/shoot/save", {"shoot": {"name": "Smoke Test", "date": "2026-10-04"}})["shoot"]["id"]
    for i, (team, pkg) in enumerate([("Varsity", "pkg-a"), ("Varsity", "pkg-g"), ("JV", "pkg-c"), ("JV", "pkg-g")]):
        api(port, "/api/orders/save", {"shoot_id": sid, "order": {
            "athlete": f"Kid {i + 1}", "team": team, "envelope": str(i + 1), "image": f"IMG_{5370 + i}",
            "lines": [{"product_id": pkg, "qty": 1}, {"product_id": "ac-8x10", "qty": 1}]}})
    api(port, "/api/orders/team-photo", {"shoot_id": sid, "team": "Varsity", "image": "IMG_5375"})
    api(port, "/api/orders/extra/save", {"shoot_id": sid, "order": {"kind": "School", "items": [
        {"src": "teams", "size": "8x10", "product": "Professional Prints", "counts": {"Varsity": 1, "JV": 1}, "price_cents": 0}]}})


def fake_meridian_order() -> Path:
    """A built Meridian order folder: crops in size folders and the CSV, as Build Meridian order makes."""
    from PIL import Image, ImageDraw
    d = Path(tempfile.mkdtemp(prefix="ks-mer-"))
    rows = [("8x10", "R1680A", "05-8thGradeGirlsBasketball_E032_IMG_5370_8x10.jpg", 2, "Envelope 1 · Kid 1", (200, 250)),
            ("8x10", "R1680A", "02-JV_E002_IMG_5371_8x10.jpg", 1, "Envelope 2 · Kid 2", (200, 250)),
            ("8x10", "R1680A", "03-School_IMG_5375_10x8.jpg", 1, "School: Smoke School (Varsity team)", (250, 200)),
            ("5x7", "RA1657", "01-JV_E001_IMG_5370_5x7.jpg", 1, "Envelope 1 · Kid 1", (200, 280)),
            ("5x7", "RA1657", "02-Varsity_E003_IMG_5372_5x7.jpg", 2, "Envelope 3 · Kid 3", (200, 280)),
            ("Wallets", "PKG-8-Wallets", "02-Varsity_E003_IMG_5372_wallet.jpg", 1, "Envelope 3 · Kid 3", (200, 280))]
    lines = ["order_name,account_email,delivery,color_correction,item_id,product_code,quantity,file_name,finish,notes"]
    for i, (g, code, name, q, who, size) in enumerate(rows, 1):
        (d / g).mkdir(exist_ok=True)
        im = Image.new("RGB", size, (40 + 30 * i, 60, 110)); dr = ImageDraw.Draw(im)
        dr.ellipse((size[0] // 2 - 30, size[1] // 3 - 30, size[0] // 2 + 30, size[1] // 3 + 30), fill=(222, 184, 150))
        im.save(d / g / name)
        lines.append(f"Smoke,you@example.com,ship,no,{i},{code},{q},{g}/{name},,For {who}")
    (d / "Smoke-meridian-order.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return d


def run() -> int:
    from playwright.sync_api import sync_playwright

    folder = photos()
    httpd = server.serve(0)
    port = httpd.server_address[1]
    seed(port)
    errors: list[str] = []
    with sync_playwright() as p:
        exe = os.environ.get("KS_CHROME")
        b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()
        pg = b.new_page(viewport={"width": 1600, "height": 1000})
        pg.on("pageerror", lambda e: errors.append(f"{STEPS[-1] if STEPS else 'load'}: {e}"))
        pg.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text
              and errors.append(f"{STEPS[-1] if STEPS else 'load'}: console: {m.text}"))

        def step(name, fn, wait=600):
            STEPS.append(name)
            fn()
            pg.wait_for_timeout(wait)

        step("open the page", lambda: pg.goto(f"http://127.0.0.1:{port}/"), 1500)
        step("open a folder", lambda: pg.evaluate(f"window.KeeperStudio.loadFolder({json.dumps(str(folder))})"), 3000)
        for k in "GECN":
            step(f"Library view {k}", lambda k=k: pg.keyboard.press(k.lower()))
        step("Library grid", lambda: pg.keyboard.press("g"))
        for n, name in [(2, "Retouch"), (3, "Crop"), (5, "Composite"), (6, "Extract"), (1, "Library")]:
            step(f"{name} tab", lambda n=n: pg.keyboard.press(f"Control+{n}"), 1200)
        step("Crop tab again", lambda: pg.keyboard.press("Control+3"), 1200)
        step("Crop: select team photos", lambda: pg.click("[data-crop='pick-teams']"))
        step("Crop: the team photo", lambda: pg.evaluate("() => { const p = S.photos.find(x => x.name === 'IMG_5375.JPG'); selectByClick(p.id, {}, true); }"), 4000)
        STEPS.append("Crop: draw one team size on its own")
        got = pg.evaluate("""async () => {
            const p = Crop.active(); for (let i = 0; i < 40 && !(Crop.plans.get(p.path) || {}).reference; i++) await new Promise(r => setTimeout(r, 250));
            const plan = Crop.plans.get(p.path) || {}; if (!plan.landscape) return 'not a team photo: ' + JSON.stringify(plan).slice(0, 120);
            Crop.startAdjust(); await new Promise(r => setTimeout(r, 300));
            const b = [...document.querySelectorAll('[data-crop="adj-size"]')].find(x => x.dataset.n); if (!b) return 'no size buttons';
            b.click(); await new Promise(r => setTimeout(r, 300));
            return Crop.target === 'gsize' ? 'ok:' + Crop.targetName : 'picker did nothing'; }""")
        if not str(got).startswith("ok:"):
            errors.append(f"Crop team size picker: {got}")
        else:
            if os.environ.get("KS_SHOTS"):
                pg.screenshot(path=os.path.join(os.environ["KS_SHOTS"], "teamsize.png"))
            name = got[3:]
            pg.click("[data-crop='adj-apply']"); pg.wait_for_timeout(1500)
            m = pg.evaluate("() => Crop.manual.get(Crop.active().path)")
            if not (m and m.get("kind") == "group" and name in (m.get("sizes") or {})):
                errors.append(f"Crop team size picker: applying didn't save {name} on its own: {m}")
            pg.evaluate("() => { Crop.resetManual(); }"); pg.wait_for_timeout(600)
        step("Orders tab", lambda: pg.keyboard.press("Control+4"), 1500)
        step("Orders: pick the shoot", lambda: pg.click("[data-oshoot] >> text=Smoke Test"), 1200)
        step("Orders: open an envelope", lambda: pg.click("#modView tr[data-oid]"), 800)
        step("Orders: next envelope", lambda: pg.keyboard.press("ArrowDown"))
        step("Orders: type a short payment", lambda: (pg.click("#ordTotal [data-of=paid]"), pg.keyboard.type("10"), pg.keyboard.press("Tab")), 900)
        step("Orders: payment slips window", lambda: pg.evaluate("() => Ord.paySlips()"), 700)
        step("Orders: make the slips", lambda: pg.click(".modal-card [data-ps-go]"), 2500)
        STEPS.append("Orders: payment slips preview")
        if "Payment slips" not in pg.inner_text(".modal-card"):
            errors.append("Orders: Payment slips didn't open its preview")
        elif os.environ.get("KS_SHOTS"):
            pg.screenshot(path=os.path.join(os.environ["KS_SHOTS"], "payslips.png"))
        step("Orders: close slips", lambda: pg.click(".modal-card [data-close]"), 400)
        STEPS.append("Orders: the short payment shows as due")
        if "due" not in pg.inner_text("#ordTotal .tot-sum"):
            errors.append("Orders: typing a smaller Paid amount didn't show what's still due")
        step("Orders: preview on", lambda: pg.keyboard.press("v"))
        step("Orders: preview off", lambda: pg.keyboard.press("v"))
        step("Orders: close envelope", lambda: pg.keyboard.press("Escape"))
        step("Orders: select several envelopes", lambda: (pg.keyboard.press("Escape"), pg.locator("#modView tr[data-oid]").nth(2).locator("td").first.click(modifiers=["Control"]),
                                                     pg.locator("#modView tr[data-oid]").nth(3).locator(".o-pair").click(modifiers=["Control"])), 800)
        step("Orders: mark them paid by Venmo", lambda: pg.click("[data-bulkpay='venmo']"), 1000)
        step("Orders: pick a team", lambda: pg.click("#left [data-oteam='JV']"))

        def drag_team():
            a = pg.locator("#left [data-tdrag='JV']").bounding_box()
            t = pg.locator("#left [data-tdrag='Varsity']").bounding_box()
            pg.mouse.move(a["x"] + 30, a["y"] + a["height"] / 2)
            pg.mouse.down()
            for i in range(1, 9):
                pg.mouse.move(a["x"] + 30, a["y"] + a["height"] / 2 + (t["y"] + 3 - a["y"] - a["height"] / 2) * i / 8)
            pg.mouse.up()
        step("Orders: drag a team to the top", drag_team, 1000)
        STEPS.append("Orders: the dragged team moved")
        if pg.evaluate("() => document.querySelector('#left [data-tdrag]').dataset.tdrag") != "JV":
            errors.append("Orders: dragging JV above Varsity didn't move it")
        step("Orders: all teams", lambda: pg.click("#left [data-oteam='all']"))
        step("Orders: lab order", lambda: pg.click("[data-seg='ordView'] [data-v='lab']"), 1200)
        STEPS.append("Lab order: Memory Mates to assemble")
        if pg.locator(".lab-sum .mates").count() != 1 or "Memory Mate" not in pg.inner_text(".lab-sum .mates"):
            errors.append("Lab order: the Memory Mates to assemble line is missing")
        if os.environ.get("KS_SHOTS"):
            pg.set_viewport_size({"width": 1806, "height": 940}); pg.wait_for_timeout(400)
            pg.screenshot(path=os.path.join(os.environ["KS_SHOTS"], "lab.png"))
            pg.set_viewport_size({"width": 1600, "height": 1000}); pg.wait_for_timeout(300)
        mo = fake_meridian_order()
        step("Lab order: CSV order view", lambda: (pg.evaluate(f"() => {{ Ord.mer = {{ csv: {json.dumps(str(mo / 'Smoke-meridian-order.csv'))}, out_dir: {json.dumps(str(mo))}, ok: true, errors: [], warnings: [], items: 6, files: 6, left_out: [], estimate: 30.71 }}; renderView(); }}"),
                                                   pg.click("#modView [data-ord='csv-on']")), 1200)
        step("CSV order: tick two", lambda: (pg.locator("#modView [data-csvck]").nth(0).click(), pg.locator("#modView [data-csvck]").nth(1).click()), 300)
        step("CSV order: preview a row", lambda: pg.locator("#modView .lab-it.csv[data-labpv]").nth(2).click(), 600)
        STEPS.append("CSV order: rows and ticks")
        if pg.locator("#modView .lab-it.csv").count() != 6 or "2 of 6 checked" not in pg.inner_text("#modView .csv-n"):
            errors.append("CSV order: expected 6 rows with 2 ticked")
        if os.environ.get("KS_SHOTS"):
            pg.set_viewport_size({"width": 1806, "height": 940}); pg.wait_for_timeout(500)
            pg.evaluate("() => { document.querySelector('#modView .csv-top').scrollIntoView({block:'start'}); const p = prefs.ordPv; if (p) { p.x = 1180; p.y = 330; p.w = 300; p.h = 380; Ord.pvPaint(); } }")
            pg.wait_for_timeout(500)
            pg.screenshot(path=os.path.join(os.environ["KS_SHOTS"], "csv.png"))
            pg.evaluate("() => { prefs.ordPv.open = false; Ord.modbar(); Ord.pvPaint(); document.querySelector('#modView .ord-scroll').scrollTop = 0; }"); pg.wait_for_timeout(400)
            pg.screenshot(path=os.path.join(os.environ["KS_SHOTS"], "top.png"))
            pg.click("#modView [data-ord='mer-fold'].mer-fold"); pg.wait_for_timeout(500)
            pg.screenshot(path=os.path.join(os.environ["KS_SHOTS"], "fold.png"))
            pg.click("#modView [data-ord='mer-fold'].mer-fold"); pg.wait_for_timeout(400)
            pg.set_viewport_size({"width": 1600, "height": 1000}); pg.wait_for_timeout(300)
        STEPS.append("Meridian folder window: one folder browser per click")
        n = pg.evaluate("""async () => {
            const real = window.pickPath; let count = 0; window.pickPath = async () => { count++; return null; };
            const s = Ord.shoot();
            for (let i = 0; i < 3; i++) { const p = Ord.merWhere(s); await new Promise(r => setTimeout(r, 50)); document.querySelector('.modal-card [data-close]').click(); await p; }
            const p = Ord.merWhere(s); await new Promise(r => setTimeout(r, 50)); document.querySelector('.modal-card [data-mw="pick"]').click(); await p;
            await new Promise(r => setTimeout(r, 50)); window.pickPath = real; return count; }""")
        if n != 1:
            errors.append(f"Meridian folder window: Choose another place opened the folder browser {n} times")
        step("Price corrections window", lambda: pg.click("#modView .kit-line [data-ord='fixes']"), 900)
        if os.environ.get("KS_SHOTS"):
            pg.screenshot(path=os.path.join(os.environ["KS_SHOTS"], "fixes.png"))
        step("Price corrections: cancel", lambda: pg.click(".modal-card [data-close]"), 400)
        step("CSV order: back to by size", lambda: pg.click("#modView [data-ord='csv-off']"), 600)
        step("Check order", lambda: pg.evaluate("() => Ord.openCheck()"), 900)
        step("Check order: Done", lambda: pg.click(".ck-card [data-close]"), 500)
        STEPS.append("Check order: Done closes it")
        if not pg.evaluate("() => document.querySelector('#modal').classList.contains('hidden')"):
            errors.append("Check order: Done didn't close the window")
        step("Orders: analysis", lambda: pg.click("[data-seg='ordView'] [data-v='an']"), 1200)
        step("Analysis: next team", lambda: pg.keyboard.press("ArrowDown"), 900)
        step("Analysis: all shoots", lambda: pg.click("[data-seg='anScope'] [data-v='all']"), 900)
        step("Analysis: What if, try a price", lambda: (pg.fill("#right [data-wi]", "45.00"), pg.keyboard.press("Tab")), 600)
        step("Analysis: What if, reset", lambda: pg.click("#right [data-ord='wi-reset']"))
        step("Orders: envelopes", lambda: pg.click("[data-seg='ordView'] [data-v='orders']"), 900)
        step("Orders: Shoot menu", lambda: pg.click("text=Shoot ▾"))
        step("Orders: School & other orders", lambda: pg.click(".dd-menu >> text=School & other orders…"), 1200)
        if os.environ.get("KS_SHOTS"):
            pg.set_viewport_size({"width": 1806, "height": 940})
            pg.evaluate("""async () => { const cur = Ord.ex.extras.find(e => e.kind === 'School'); if (!cur) return;
                const counts = { Varsity: 1, JV: 1, '7th Grade Boys Basketball': 1, '7th Grade Girls Basketball': 1, '8th Grade Boys Basketball': 1, '8th Grade Girls Basketball': 1, 'HS Boys Wrestling': 1, 'HS Girls Wrestling': 1, 'HS Varsity Cheerleading': 2, 'PreSchool': 0 };
                Ord.exSel = cur.id; await api('/api/orders/extra/save', { shoot_id: Ord.sid, order: { id: cur.id, customer: 'Smoke Schools', items: [{ ...cur.items[0], counts }, { src: 'photo', image: 'IMG_5371', size: '8x10', product: 'Professional Prints', qty: 1, price_cents: 0, landscape: true }] } });
                await Ord.loadExtras(); Ord.exPaint(); }""")
            pg.wait_for_timeout(900)
            pg.screenshot(path=os.path.join(os.environ["KS_SHOTS"], "school.png"))
            pg.click("#exWin .ex-tt"); pg.wait_for_timeout(400)
            pg.screenshot(path=os.path.join(os.environ["KS_SHOTS"], "school_fold.png"))
            pg.click("#exWin .ex-tt"); pg.wait_for_timeout(300)
            pg.set_viewport_size({"width": 1600, "height": 1000}); pg.wait_for_timeout(300)
        step("School & other orders: add one", lambda: pg.click("#exWin [data-x='new'][data-k='Park']"), 900)
        step("School & other: photos from the filmstrip", lambda: pg.click("#exWin [data-x='pk-open']"), 600)
        step("School & other: choose two photos", lambda: (pg.locator("#exWin .xpk-ph").nth(4).click(), pg.locator("#exWin .xpk-ph").nth(5).click()), 400)
        if os.environ.get("KS_SHOTS"):
            pg.screenshot(path=os.path.join(os.environ["KS_SHOTS"], "pick.png"))
        step("School & other: add them", lambda: pg.click("#exWin [data-x='pk-add']"), 900)
        STEPS.append("School & other: the chosen photos were added")
        if pg.locator("#exWin [data-xf='image']").count() < 2:
            errors.append("School & other: adding photos from the filmstrip didn't add them")
        if os.environ.get("KS_SHOTS"):
            pg.screenshot(path=os.path.join(os.environ["KS_SHOTS"], "added.png"))
        step("School & other orders: done", lambda: pg.click("#exWin [data-x='done']"), 900)
        step("Orders: Export menu", lambda: pg.click("text=Export ▾"))
        step("Orders: shoot summary", lambda: pg.click(".dd-menu >> text=Shoot summary"), 1500)
        step("close the summary", lambda: pg.keyboard.press("Escape"))
        step("save folder work (Ctrl+S)", lambda: pg.keyboard.press("Control+s"), 900)
        step("help sheet", lambda: pg.keyboard.press("?"))
        step("close help", lambda: pg.keyboard.press("?"))
        b.close()
    httpd.shutdown()
    print("\n".join(f"  ok  {s}" for s in STEPS))
    if errors:
        print("\nScreen errors:\n" + "\n".join("  " + e for e in errors))
        return 1
    print(f"\nAll {len(STEPS)} screen steps ran without a script error.")
    return 0


if __name__ == "__main__":
    t = time.time()
    code = run()
    print(f"({time.time() - t:.0f}s)")
    sys.exit(code)
