#!/usr/bin/env python3
"""Render-path check: every way the picture can reach the window, on a real GPU and on SwiftShader.

Usage:
  python3 tests/render_tiers.py --three /path/to/three.min.js [--out DIR] [--backend gpu|sw|both]

Needs Playwright (Chromium), Pillow and numpy. three.min.js is the copy Game Vibes keeps beside its games;
it is copied into a scratch folder next to a link to this repo, never into the repo.

For each backend it opens the game (#seed=1&diag=1), starts a round and prints the diagnostics line, then checks:
  auto        lands on a tier with the lens (not 'none'), lens linked, fb complete, no console errors,
              picture not flat, and clearly different from the no-lens picture (mean |diff| >= 8);
              on SwiftShader it must be 'half' or better
  auto-again  same browser storage, reloaded: no context loss this time (restores 0), same checks as auto
  half+msaa / half / byte / none   each forced: something is drawn (not flat), no page errors
  lose-restore  auto, then the context is lost and restored mid-round: the lens comes back, the round
              still plays (the player moves on W), picture not flat
  negative control  the auto page with the canvas hidden must be judged flat (else the flatness test is blind)
The last line is 'RESULT: PASS' or 'RESULT: FAIL'; the exit code is 0 or 1.
"""
import argparse, asyncio, os, shutil, sys
import numpy as np
from PIL import Image
from playwright.async_api import async_playwright

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKENDS = {
    "gpu": ["--use-gl=angle", "--use-angle=gl-egl", "--ignore-gpu-blocklist", "--enable-gpu"],
    "sw": ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
}
FORCED = [("half+msaa", "rt=half"), ("half", "msaa=0"), ("byte", "rt=byte"), ("none", "rt=none")]
DIFF_MIN = 8.0


def flatness(path):
    """Centre half of the screenshot, grey: (stddev, share of the most common value). Flat = sd < 5 or mode >= 0.9."""
    a = np.asarray(Image.open(path).convert("L"), dtype=np.float64)
    h, w = a.shape
    c = a[h // 4: 3 * h // 4, w // 4: 3 * w // 4]
    counts = np.bincount(c.astype(np.int64).ravel(), minlength=256)
    return float(c.std()), float(counts.max() / c.size)


def not_flat(path):
    sd, mode = flatness(path)
    return sd >= 5 and mode < 0.9, f"sd {sd:.1f} mode {mode:.2f}"


def mean_diff(a, b):
    x = np.asarray(Image.open(a).convert("RGB"), dtype=np.float64)
    y = np.asarray(Image.open(b).convert("RGB"), dtype=np.float64)
    return float(np.abs(x - y).mean())


async def open_game(ctx, url, errs):
    pg = await ctx.new_page()
    pg.on("console", lambda m: errs.append(m.text.splitlines()[0][:160]) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)[:160]))
    await pg.goto(url)
    await pg.wait_for_timeout(4000)
    await pg.keyboard.press("Space")
    await pg.wait_for_timeout(6000)
    return pg


async def state(pg):
    return await pg.evaluate("""() => ({ diag: document.getElementById('diag')?.textContent || '',
        tier: window.__bodycam?.tier, quality: window.__bodycam?.quality, g: window.__bodycam?.G.state,
        z: window.__bodycam?.P.z, restores: window.__bodycam?.DIAG.restores, lost: window.__bodycam?.DIAG.lost })""")


async def run_backend(pw, name, base, out, fails):
    def check(cond, what):
        print(f"  [{'ok' if cond else 'FAIL'}] {what}")
        if not cond: fails.append(f"{name}: {what}")

    b = await pw.chromium.launch(args=BACKENDS[name])
    url = lambda extra: f"file://{base}/bodycam/index.html#seed=1&diag=1" + (f"&{extra}" if extra else "")
    try:
        print(f"== backend {name}")
        shots = {}
        # forced tiers first, each in a fresh browser context (fresh storage)
        for tag, extra in FORCED:
            ctx = await b.new_context(viewport={"width": 960, "height": 600}); errs = []
            pg = await open_game(ctx, url(extra), errs)
            s = await state(pg); shots[tag] = f"{out}/{name}_{tag}.png"; await pg.screenshot(path=shots[tag], timeout=150000)
            nf, txt = not_flat(shots[tag])
            print(f"{name} {tag:10s} | {s['diag']} | quality {s['quality']} | errors {errs[:2]}")
            check(nf, f"forced {tag}: picture not flat ({txt})")
            check(not any(e.startswith("PAGEERROR") for e in errs), f"forced {tag}: no page errors")
            check(s["tier"] is not None and not s["lost"], f"forced {tag}: context alive, tier {s['tier']}")
            await ctx.close()

        # auto, then auto again with the same storage
        ctx = await b.new_context(viewport={"width": 960, "height": 600})
        for tag in ["auto", "auto-again"]:
            errs = []
            pg = await open_game(ctx, url(""), errs)
            s = await state(pg); shots[tag] = f"{out}/{name}_{tag}.png"; await pg.screenshot(path=shots[tag], timeout=150000)
            nf, txt = not_flat(shots[tag]); d = mean_diff(shots[tag], shots["none"])
            print(f"{name} {tag:10s} | {s['diag']} | quality {s['quality']} | errors {errs[:2]}")
            check(s["tier"] not in (None, "none"), f"{tag}: lens tier ({s['tier']})")
            if name == "sw": check(s["tier"] in ("half+msaa", "half"), f"{tag}: SwiftShader stays half or better ({s['tier']})")
            check("lens linked" in s["diag"] and "fb complete" in s["diag"], f"{tag}: lens linked, fb complete")
            check(not errs, f"{tag}: no console errors ({len(errs)})")
            check(nf, f"{tag}: picture not flat ({txt})")
            check(d >= DIFF_MIN, f"{tag}: differs from no-lens picture, mean |diff| {d:.1f} >= {DIFF_MIN}")
            q = s["quality"] or [0, 0, 0]
            check(q[1] > 64 and q[2] > 64, f"{tag}: lens target at window size, not the 64x64 probe ({q[1]}x{q[2]})")
            if tag == "auto-again": check(s["restores"] == 0, f"auto-again: no context loss on the second launch (restores {s['restores']})")
            if tag == "auto":
                # negative control: hide the canvas; the flatness test must now say flat
                await pg.evaluate("document.querySelector('canvas').style.visibility='hidden'")
                await pg.wait_for_timeout(300); neg = f"{out}/{name}_negative.png"; await pg.screenshot(path=neg, timeout=150000)
                nfn, txtn = not_flat(neg)
                check(not nfn, f"negative control: hidden canvas judged flat ({txtn})")
            await pg.close()
        await ctx.close()

        # lose and restore the context mid-round
        ctx = await b.new_context(viewport={"width": 960, "height": 600}); errs = []
        pg = await open_game(ctx, url(""), errs)
        r0 = (await state(pg))["restores"]
        await pg.evaluate("""() => { const c = document.querySelector('canvas'); const gl = c.getContext('webgl2');
            window.__lc = gl.getExtension('WEBGL_lose_context'); window.__lc.loseContext(); }""")
        await pg.wait_for_timeout(1000)
        mid = await state(pg)
        await pg.evaluate("window.__lc.restoreContext()")
        await pg.wait_for_timeout(3000)
        z0 = (await state(pg))["z"]
        await pg.keyboard.down("KeyW"); await pg.wait_for_timeout(1200); await pg.keyboard.up("KeyW")
        await pg.wait_for_timeout(1500)
        s = await state(pg); shot = f"{out}/{name}_lose-restore.png"; await pg.screenshot(path=shot, timeout=150000)
        nf, txt = not_flat(shot)
        print(f"{name} lose-rest. | {s['diag']} | quality {s['quality']} | errors {errs[:2]}")
        check(mid["lost"] is True, "lose-restore: the context really was lost")
        check(s["restores"] == r0 + 1 and not s["lost"], f"lose-restore: restored (restores {r0}->{s['restores']})")
        check(s["tier"] not in (None, "none") and "lens linked" in s["diag"], f"lose-restore: lens back ({s['tier']})")
        check(s["g"] == "play" and z0 is not None and s["z"] is not None and abs(s["z"] - z0) > 0.3, f"lose-restore: still playing, player moved on W ({z0} -> {s['z']})")
        check(nf, f"lose-restore: picture not flat ({txt})")
        check(not any(e.startswith("PAGEERROR") for e in errs), "lose-restore: no page errors")
        await ctx.close()
    finally:
        await b.close()


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--three", required=True)
    ap.add_argument("--out", default=os.path.expanduser("~/.cache/bodycam-render-tiers"))
    ap.add_argument("--backend", default="both", choices=["gpu", "sw", "both"])
    a = ap.parse_args()
    base = os.path.join(a.out, "base"); os.makedirs(base, exist_ok=True)
    shutil.copyfile(a.three, os.path.join(base, "three.min.js"))
    link = os.path.join(base, "bodycam")
    if os.path.islink(link): os.unlink(link)
    os.symlink(REPO, link)
    fails = []
    async with async_playwright() as pw:
        for name in (["gpu", "sw"] if a.backend == "both" else [a.backend]):
            await run_backend(pw, name, base, a.out, fails)
    for f in fails: print("FAILED:", f)
    print(f"screenshots in {a.out}")
    print("RESULT: " + ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
