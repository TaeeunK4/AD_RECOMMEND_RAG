"""README 그림을 HTML 원본에서 PNG로 다시 만든다.

    python docs/images/src/render.py            # 전부
    python docs/images/src/render.py pipeline   # 하나만

Chrome(또는 Edge) headless로 찍는다. 높이는 <body> 실제 높이에 맞춘다.
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parent
OUT = SRC.parent
PAGES = {"pipeline": 1760, "architecture": 1760}
CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "google-chrome", "chromium", "msedge",
]


def browser() -> str:
    for c in CANDIDATES:
        if Path(c).exists() or shutil.which(c):
            return c
    sys.exit("Chrome 또는 Edge를 찾지 못했습니다")


def run(exe: str, *args: str) -> str:
    with tempfile.TemporaryDirectory() as profile:
        return subprocess.run(
            [exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={profile}",
             "--virtual-time-budget=4000", *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        ).stdout


def height(exe: str, page: Path, width: int) -> int:
    probe = page.with_name(f".probe-{page.name}")
    html = page.read_text(encoding="utf-8").replace(
        "</body>",
        "<script>document.fonts.ready.then(()=>{document.title='H='+document.documentElement.scrollHeight})"
        "</script></body>")
    probe.write_text(html, encoding="utf-8")
    try:
        dom = run(exe, f"--window-size={width},800", "--dump-dom", probe.as_uri())
    finally:
        probe.unlink()
    start = dom.find("<title>H=")
    return int(dom[start + 9: dom.find("</title>", start)]) if start >= 0 else 1000


def render(name: str, width: int) -> None:
    exe = browser()
    page = SRC / f"{name}.html"
    h = height(exe, page, width)
    out = OUT / f"{name}.png"
    run(exe, f"--window-size={width},{h}", "--force-device-scale-factor=2",
        f"--screenshot={out}", page.as_uri())
    print(f"{out.name}: {width}x{h} (x2)")


if __name__ == "__main__":
    names = sys.argv[1:] or list(PAGES)
    for n in names:
        render(n, PAGES[n])
