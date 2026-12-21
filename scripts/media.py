"""composes deterministic docs/media/hero.png from fixture screenshots in docs/screenshots."""

import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SHOTS_DIR = ROOT / "docs/screenshots"
HERO_PATH = ROOT / "docs/media/hero.png"
SOURCE_SHOTS = ("1-home.png", "3-drawer.png", "5-picker.png")

CANVAS_W = 1280
CANVAS_H = 800
FRAME_W = 322
FRAME_H = 716
FRAME_Y = 42
FRAME_GAP = 42
FRAME_RADIUS = 14
BG_COLOR = "#09090b"
BORDER_COLOR = "#232329"
MAX_BYTES = 500 * 1024


def find_magick() -> str:
    """returns the ImageMagick binary path or exits with a clear error."""
    for name in ("magick", "convert"):
        found = shutil.which(name)
        if found:
            return found
    sys.exit("error: imagemagick (magick or convert) is required for make media")


def prepare_frame(magick: str, src: pathlib.Path, dst: pathlib.Path) -> None:
    """resizes one phone screenshot, rounds its corners, and draws a hairline border."""
    w_end = FRAME_W - 1
    h_end = FRAME_H - 1
    mask_draw = f"roundrectangle 0,0 {w_end},{h_end} {FRAME_RADIUS},{FRAME_RADIUS}"
    border_draw = f"roundrectangle 0.5,0.5 {w_end - 0.5},{h_end - 0.5} {FRAME_RADIUS},{FRAME_RADIUS}"
    cmd = [
        magick,
        str(src),
        "-filter",
        "Lanczos",
        "-resize",
        f"{FRAME_W}x{FRAME_H}!",
        "-alpha",
        "set",
        "(",
        "-size",
        f"{FRAME_W}x{FRAME_H}",
        "xc:none",
        "-fill",
        "white",
        "-draw",
        mask_draw,
        ")",
        "-compose",
        "DstIn",
        "-composite",
        "-compose",
        "Over",
        "-fill",
        "none",
        "-stroke",
        BORDER_COLOR,
        "-strokewidth",
        "1",
        "-draw",
        border_draw,
        str(dst),
    ]
    subprocess.run(cmd, check=True)


def compose_hero(
    magick: str, frames: list[pathlib.Path], out_path: pathlib.Path
) -> None:
    """places three framed screenshots horizontally centered on the dark OLED canvas."""
    total_w = len(frames) * FRAME_W + (len(frames) - 1) * FRAME_GAP
    start_x = (CANVAS_W - total_w) // 2
    cmd = [magick, "-size", f"{CANVAS_W}x{CANVAS_H}", f"xc:{BG_COLOR}"]
    for i, frame in enumerate(frames):
        x = start_x + i * (FRAME_W + FRAME_GAP)
        cmd.extend([str(frame), "-geometry", f"+{x}+{FRAME_Y}", "-composite"])
    cmd.extend(["-strip", "-define", "png:compression-level=9", str(out_path)])
    subprocess.run(cmd, check=True)


def optimize_png(path: pathlib.Path) -> None:
    """runs optipng when available to shrink output while staying lossless."""
    optipng = shutil.which("optipng")
    if optipng:
        subprocess.run(
            [optipng, "-quiet", "-o2", "-strip", "all", str(path)], check=True
        )


def main() -> int:
    magick = find_magick()
    sources = [SHOTS_DIR / name for name in SOURCE_SHOTS]
    missing = [str(p.relative_to(ROOT)) for p in sources if not p.is_file()]
    if missing:
        sys.exit(
            f"error: missing fixture screenshots: {', '.join(missing)} (run make screenshots)"
        )

    HERO_PATH.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="booster-media-") as tmp:
        tmp_dir = pathlib.Path(tmp)
        frames = []
        for idx, src in enumerate(sources):
            frame = tmp_dir / f"frame-{idx}.png"
            prepare_frame(magick, src, frame)
            frames.append(frame)
        tmp_out = tmp_dir / "hero.png"
        compose_hero(magick, frames, tmp_out)
        optimize_png(tmp_out)
        shutil.copyfile(tmp_out, HERO_PATH)

    size = HERO_PATH.stat().st_size
    if size > MAX_BYTES:
        sys.exit(
            f"error: {HERO_PATH.relative_to(ROOT)} is {size} bytes (limit {MAX_BYTES})"
        )
    print(f"wrote {HERO_PATH.relative_to(ROOT)} ({CANVAS_W}x{CANVAS_H}, {size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
