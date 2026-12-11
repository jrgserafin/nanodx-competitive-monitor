"""R10: visual regression. Every tab at 1440x900 and 390x844 is compared with a baseline screenshot, so accidental breakage shows up.

* Inputs are fixed: a frozen clock (2026-12-08 10:00 New York), a fixed time zone and locale, reduced motion, and a saved
  copy of the data in tests/fixtures/visual/data (served in place of data/), so a new collect run cannot change a baseline.
* A pixel counts as different when any colour channel moves by more than 12 of 255; the test fails when more than 0.5 percent
  of the pixels differ (TOLERANCE). Anti-aliasing noise passes, a moved panel or a changed colour does not.
* Baselines are per platform (fonts differ): tests/visual/baseline/<sys.platform>/<tab>-<size>.png. With none for this platform
  the test skips. Make or refresh them after an intended design change with:  UPDATE_VISUAL=1 python -m pytest tests/test_visual.py
  On a failure the new image and a diff image are written to tests/screenshots/ (gitignored); every run also keeps its screenshots
  in tests/screenshots/visual-actual/<platform>/. In CI (REQUIRE_VISUAL=1) a platform without baselines fails instead of skipping;
  the Linux ones were taken from the visual-actual artifact of a CI run, because the runner's fonts are the reference.
Needs playwright and Pillow; run `python monitor.py build-site` first."""
import io
import json
import mimetypes
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("playwright")
Image = pytest.importorskip("PIL.Image")
ImageChops = pytest.importorskip("PIL.ImageChops")
import ui_audit as ua  # noqa: E402

pytestmark = pytest.mark.skipif(not (ua.SITE / "index.html").exists(), reason="run python monitor.py build-site first")

FIX = Path(__file__).parent / "fixtures" / "visual" / "data"
BASE = Path(__file__).parent / "visual" / "baseline" / sys.platform
CHANNEL_STEP, TOLERANCE = 12, 0.005
FROZEN = "2026-12-08T10:00:00-05:00"
UPDATE = bool(os.environ.get("UPDATE_VISUAL"))
REQUIRE = bool(os.environ.get("REQUIRE_VISUAL"))   # set by CI: missing baselines fail the run instead of skipping it


ROOT_BASE = Path(__file__).parent / "visual" / "baseline"


def skip_reason(platform, root=ROOT_BASE):
    """None when this platform has a full set of baselines; otherwise the one-line reason the visual check does not run here (S3)."""
    have = sorted(d.name for d in root.iterdir() if d.is_dir() and any(d.glob("*.png"))) if root.exists() else []
    if (root / platform).is_dir() and any((root / platform).glob("*.png")):
        return None
    return (f"visual regression skipped: no baselines for platform '{platform}' (baselines exist for: {', '.join(have) or 'none'}). "
            f"Create them with UPDATE_VISUAL=1 python -m pytest tests/test_visual.py")


def diff_ratio(a_bytes, b_bytes):
    """Share of pixels whose colour differs by more than CHANNEL_STEP in any channel (images of different size: 1.0)."""
    a, b = Image.open(io.BytesIO(a_bytes)).convert("RGB"), Image.open(io.BytesIO(b_bytes)).convert("RGB")
    if a.size != b.size:
        return 1.0, None
    d = ImageChops.difference(a, b)
    r, g, bl = d.split()
    big = ImageChops.lighter(ImageChops.lighter(r, g), bl).point(lambda v: 255 if v > CHANNEL_STEP else 0)
    n = big.histogram()[255]
    return n / (a.size[0] * a.size[1]), big


def serve_data(route):
    path = route.request.url.split("/data/", 1)[1].split("?")[0]
    f = FIX / path
    if f.is_file():
        route.fulfill(status=200, content_type=mimetypes.guess_type(f.name)[0] or "application/json", body=f.read_bytes())
    else:
        route.fulfill(status=404, body="")


def shoot(pw, url, vp_name, tabs):
    b = pw.chromium.launch()
    ctx = b.new_context(viewport=ua.VIEWPORTS[vp_name], reduced_motion="reduce", timezone_id="America/New_York", locale="en-US", device_scale_factor=1)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.clock.set_fixed_time(FROZEN)
    pg.route("**/data/**", serve_data)
    pg.goto(url)
    pg.locator("#loader").wait_for(state="hidden", timeout=30000)
    pg.wait_for_timeout(1500)
    out = {}
    for tab in tabs:
        pg.locator(f'[data-tab="{tab}"]').first.click()
        pg.wait_for_timeout(1500)
        pg.evaluate("window.scrollTo(0, 0)")
        out[tab] = pg.screenshot(animations="disabled", caret="hide")
    b.close()
    return out, errs


@pytest.fixture(scope="module")
def site():
    srv, url = ua.serve()
    yield url
    srv.shutdown()


@pytest.mark.parametrize("vp_name", ["desktop", "phone"])
def test_every_tab_matches_its_baseline(site, vp_name):
    from playwright.sync_api import sync_playwright
    why = skip_reason(sys.platform)
    if why and not UPDATE:
        if REQUIRE:
            pytest.fail(why.replace("skipped", "failed in CI") + "; take them from the visual-actual artifact of a CI run")
        pytest.skip(why)                                            # S3: no browser is started on a platform without baselines
    with sync_playwright() as pw:
        shots, errs = shoot(pw, site, vp_name, ua.TABS)
    assert errs == [], errs
    actual = ua.SHOTS / "visual-actual" / sys.platform            # every run keeps what it saw (CI uploads it as an artifact)
    actual.mkdir(parents=True, exist_ok=True)
    for tab, png in shots.items():
        (actual / f"{tab}-{vp_name}.png").write_bytes(png)
    if UPDATE:
        BASE.mkdir(parents=True, exist_ok=True)
        for tab, png in shots.items():
            (BASE / f"{tab}-{vp_name}.png").write_bytes(png)
        pytest.skip("baselines updated")
    failures = []
    for tab, png in shots.items():
        base = BASE / f"{tab}-{vp_name}.png"
        assert base.exists(), f"missing baseline {base.name}"
        ratio, big = diff_ratio(base.read_bytes(), png)
        if ratio > TOLERANCE:
            ua.SHOTS.mkdir(parents=True, exist_ok=True)
            (ua.SHOTS / f"R10-{tab}-{vp_name}-new.png").write_bytes(png)
            if big is not None:
                big.save(ua.SHOTS / f"R10-{tab}-{vp_name}-diff.png")
            failures.append(f"{tab}-{vp_name}: {ratio:.2%} of pixels differ (limit {TOLERANCE:.1%})")
    assert not failures, failures


# ---- the comparison itself: it must pass noise and catch a real change
def solid(color, size=(300, 200)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


def test_comparison_passes_noise_and_fails_a_deliberate_change():
    base = Image.new("RGB", (400, 300), (10, 20, 30))
    noisy = base.copy()
    for x in range(0, 400, 3):
        noisy.putpixel((x, 5), (15, 25, 35))                      # a step of 5, under the channel step
    shifted = base.copy()
    for x in range(100, 200):
        for y in range(100, 160):
            shifted.putpixel((x, y), (200, 20, 30))               # a moved or recoloured panel: 6000 of 120000 pixels = 5 percent
    enc = lambda im: (lambda buf: (im.save(buf, "PNG"), buf.getvalue())[1])(io.BytesIO())
    assert diff_ratio(enc(base), enc(noisy))[0] == 0
    assert diff_ratio(enc(base), enc(shifted))[0] == pytest.approx(0.05) and diff_ratio(enc(base), enc(shifted))[0] > TOLERANCE
    assert diff_ratio(solid((0, 0, 0), (10, 10)), solid((0, 0, 0), (10, 11)))[0] == 1.0     # a different size always fails


def test_a_platform_without_baselines_gets_a_clear_skip_message(tmp_path):
    (tmp_path / "linux").mkdir()
    (tmp_path / "linux" / "today-desktop.png").write_bytes(b"x")
    (tmp_path / "empty").mkdir()
    assert skip_reason("linux", tmp_path) is None
    msg = skip_reason("darwin", tmp_path)
    assert "'darwin'" in msg and "baselines exist for: linux" in msg and "UPDATE_VISUAL=1" in msg
    assert "none" in skip_reason("win32", tmp_path / "missing")
    assert "empty" not in skip_reason("empty", tmp_path).split("exist for:")[1]          # a folder with no images is not a baseline set
    assert skip_reason(sys.platform) is None or "no baselines for platform" in skip_reason(sys.platform)
