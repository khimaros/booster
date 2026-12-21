"""static checks for brand-identity icons, palette tokens, adaptive icon XML, and docs/media/hero."""

import pathlib
import shutil
import struct
import subprocess
import unittest
from xml.etree import ElementTree

ROOT = pathlib.Path(__file__).resolve().parents[1]
MEDIA = ROOT / "docs/media"
ICON_COLOR = MEDIA / "icon.svg"
ICON_MONO = MEDIA / "icon-mono.svg"
HERO_PNG = MEDIA / "hero.png"
RES = ROOT / "app/src/main/res"
ADAPTIVE_XML = RES / "mipmap-anydpi-v26/ic_launcher.xml"
BG_XML = RES / "drawable/ic_launcher_background.xml"
FG_XML = RES / "drawable/ic_launcher.xml"
MONO_XML = RES / "drawable/ic_launcher_monochrome.xml"
PALETTE_KT = ROOT / "app/src/main/java/com/khimaros/booster/Palette.kt"
MAKEFILE = ROOT / "Makefile"
SCREENSHOTS_PY = ROOT / "e2e/screenshots.py"

MAX_SVG_BYTES = 10 * 1024
MAX_HERO_BYTES = 500 * 1024
HERO_WIDTH = 1280
HERO_HEIGHT = 800
MAX_TINTED_RATIO = 0.01
CHROMA_THRESHOLD = 20


class BrandAndMediaTest(unittest.TestCase):
    def test_dual_svgs_exist_and_follow_brand_rules(self):
        for path in (ICON_COLOR, ICON_MONO):
            self.assertTrue(path.is_file(), f"missing {path}")
            data = path.read_bytes()
            self.assertLessEqual(len(data), MAX_SVG_BYTES)
            text = data.decode("utf-8")
            self.assertTrue(text.isascii(), f"{path} must be ASCII only")
            self.assertIn('viewBox="0 0 48 48"', text)
            self.assertNotIn("<text", text)
            self.assertNotIn("<filter", text)
            self.assertNotIn("<rect", text)
            ElementTree.fromstring(text)
        mono = ICON_MONO.read_text(encoding="utf-8")
        self.assertIn('fill="none"', mono)
        self.assertIn('stroke="currentColor"', mono)

    def test_android_adaptive_icon_has_oled_bg_phi_scale_and_monochrome(self):
        adaptive = ADAPTIVE_XML.read_text(encoding="utf-8")
        self.assertIn("@drawable/ic_launcher_background", adaptive)
        self.assertIn("@drawable/ic_launcher", adaptive)
        self.assertIn("@drawable/ic_launcher_monochrome", adaptive)
        ElementTree.fromstring(adaptive)

        bg = BG_XML.read_text(encoding="utf-8").lower()
        self.assertIn("#09090b", bg)
        ElementTree.fromstring(bg)

        for path in (FG_XML, MONO_XML):
            self.assertTrue(path.is_file(), f"missing {path}")
            text = path.read_text(encoding="utf-8")
            self.assertIn('android:viewportWidth="108"', text)
            self.assertIn('android:viewportHeight="108"', text)
            self.assertIn('android:scaleX="1.3906"', text)
            self.assertIn('android:translateX="20.626"', text)
            ElementTree.fromstring(text)

    def test_palette_uses_brand_oled_tokens(self):
        text = PALETTE_KT.read_text(encoding="utf-8").lower()
        for hex_token in ("09090b", "121215", "232329", "ececee", "8b8b92", "f87171"):
            self.assertIn(hex_token, text, f"missing brand token #{hex_token}")

    def test_hero_media_and_makefile_target(self):
        makefile = MAKEFILE.read_text(encoding="utf-8")
        self.assertRegex(makefile, r"(?m)^media:")
        self.assertTrue(HERO_PNG.is_file(), "missing docs/media/hero.png")
        raw = HERO_PNG.read_bytes()
        self.assertLessEqual(len(raw), MAX_HERO_BYTES)
        self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"), "hero.png must be PNG")
        width, height = struct.unpack(">II", raw[16:24])
        self.assertEqual((width, height), (HERO_WIDTH, HERO_HEIGHT))

    def test_hero_and_screenshots_use_dark_monochrome_theme(self):
        script = SCREENSHOTS_PY.read_text(encoding="utf-8")
        self.assertIn('"uimode", "night", "yes"', script)
        self.assertIn("MONOCHROMATIC", script)
        self.assertIn("cutout.emulation.hole", script)
        magick = shutil.which("magick") or shutil.which("convert")
        if magick:
            rgb = subprocess.check_output(
                [magick, str(HERO_PNG), "-resize", "320x200!", "-depth", "8", "rgb:-"]
            )
            total = len(rgb) // 3
            tinted = sum(
                1
                for i in range(0, len(rgb), 3)
                if max(rgb[i : i + 3]) - min(rgb[i : i + 3]) > CHROMA_THRESHOLD
            )
            self.assertLess(
                tinted / total,
                MAX_TINTED_RATIO,
                f"hero.png has {tinted}/{total} tinted pixels; expected dark monochrome palette",
            )


if __name__ == "__main__":
    unittest.main()
