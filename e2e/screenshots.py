"""captures the screenshots in docs/screenshots from the real launcher: python3 -m e2e.screenshots [OUTDIR]"""

import json
import os
import shlex
import subprocess
import sys
import time

from e2e import device as d

APK = "app/build/outputs/apk/debug/app-debug.apk"
DEFAULTS = "app/src/main/assets/defaults.json"
OUTDIR = "docs/screenshots"
ICON_SETTLE_S = 2.0
GESTURAL_NAV = "com.android.internal.systemui.navbar.gestural"
THREE_BUTTON_NAV = "com.android.internal.systemui.navbar.threebutton"
CUTOUT_OVERLAY = "com.android.internal.display.cutout.emulation.hole"
MONET_OVERLAYS = (
    "com.android.systemui:neutral",
    "com.android.systemui:accent",
    "com.android.systemui:dynamic",
)


def monochrome_theme_json():
    """builds a fresh MONOCHROMATIC Material You overlay payload so SystemUI fabricates neutral overlays."""
    return json.dumps(
        {
            "_applied_timestamp": str(int(time.time() * 1000)),
            "android.theme.customization.color_index": "0",
            "android.theme.customization.system_palette": "000000",
            "android.theme.customization.accent_color": "000000",
            "android.theme.customization.color_both": "1",
            "android.theme.customization.color_source": "preset",
            "android.theme.customization.theme_style": "MONOCHROMATIC",
        },
        separators=(",", ":"),
    )


def shot(outdir, name):
    path = os.path.join(outdir, f"{name}.png")
    with open(path, "wb") as fh:
        fh.write(
            subprocess.run(
                [
                    d.ADB,
                    "-P",
                    d.ADB_PORT,
                    "-s",
                    d.SERIAL,
                    "exec-out",
                    "screencap",
                    "-p",
                ],
                capture_output=True,
                check=True,
            ).stdout
        )
    return path


def default_config():
    with open(DEFAULTS) as fh:
        return json.load(fh)


def apply_monochrome_overlays():
    """applies MONOCHROMATIC Material You overlays and verifies system_accent1_200 is neutral grey."""
    d.shell(
        "settings",
        "put",
        "secure",
        "theme_customization_overlay_packages",
        shlex.quote(monochrome_theme_json()),
    )
    for _ in range(10):
        time.sleep(1.0)
        for overlay in MONET_OVERLAYS:
            d.shell("cmd", "overlay", "enable", overlay, check=False)
        color = d.shell(
            "cmd",
            "overlay",
            "lookup",
            "android",
            "android:color/system_accent1_200",
            check=False,
        ).strip()
        if len(color) == 9 and color.startswith("#"):
            r, g, b = int(color[3:5], 16), int(color[5:7], 16), int(color[7:9], 16)
            if max(r, g, b) - min(r, g, b) <= 8:
                return color
    raise RuntimeError("monochrome Material You overlay never became active")


def find_app_key(installed, token):
    """matches an installed package/activity key by case-insensitive substring."""
    for key in installed:
        if token in key.lower():
            return key
    return None


def seed_home_items(layout, installed):
    """populates page 0 with three apps and a two-app folder matching the real launcher layout."""
    cal = find_app_key(installed, "calendar")
    gal = find_app_key(installed, "gallery")
    files = find_app_key(installed, "documentsui") or find_app_key(installed, "files")
    clock = find_app_key(installed, "deskclock")
    contacts = find_app_key(installed, "contacts")
    if not all((cal, gal, files, clock, contacts)):
        return False
    page = list(layout["pages"][0]) if layout.get("pages") else [None] * 24
    page[0] = {"app": cal}
    page[1] = {"app": gal}
    page[2] = {"app": files}
    page[3] = {
        "folder": "f1",
        "name": "folder",
        "icon": None,
        "apps": [clock, contacts],
    }
    layout["pages"] = [page]
    layout["next_id"] = max(layout.get("next_id", 1), 2)
    return True


def add_to_home(label):
    d.swipe_up()
    if not d.find_all(rid="drawer_grid"):
        time.sleep(0.5)
        d.swipe_up()
    d.long_press(d.find(desc=label, within="drawer_grid"))
    d.choose("add to home")
    d.back()
    return d.find(desc=label, within="pager")


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    emulator = d.Emulator()
    emulator.start()
    defaults = default_config()
    settings = defaults["settings"]
    icon_pack = settings.get("icon_pack")
    icon_pack_apk = os.environ.get("BOOSTER_ICON_PACK_APK")
    prev_theme = None
    prev_night = None
    try:
        d.shell("wm", "size", "reset")
        night_out = d.shell("cmd", "uimode", "night", check=False).strip().lower()
        prev_night = "yes" if "yes" in night_out else "no"
        d.shell("cmd", "uimode", "night", "yes")
        prev_theme = d.shell(
            "settings", "get", "secure", "theme_customization_overlay_packages"
        ).strip()
        d.shell("cmd", "overlay", "enable-exclusive", GESTURAL_NAV, check=False)
        d.shell("cmd", "overlay", "enable", CUTOUT_OVERLAY, check=False)
        d.install(os.environ.get("BOOSTER_APK", APK))
        d.uninstall(d.TESTPACK)
        if icon_pack_apk:
            d.install(icon_pack_apk)
        d.reset_launcher()
        d.find(desc="Phone", within="dock")
        layout = d.wait_layout(lambda l: any(l["dock"]))
        layout["settings"]["icon_pack"] = icon_pack
        layout["settings"]["show_labels"] = settings.get("show_labels", True)
        layout["settings"]["wallpaper"] = settings.get("wallpaper", False)
        layout["settings"]["rows_auto"] = settings.get("rows_auto", True)
        layout["settings"]["dock_slots"] = settings.get("dock_slots", 5)
        layout["overrides"] = defaults.get("overrides", {})
        seeded = seed_home_items(layout, d.launcher_apps())
        apply_monochrome_overlays()
        d.seed_layout(layout)
        d.find(desc="Phone", within="dock")
        if not seeded:
            for label in ("Calendar", "Gallery", "Files", "Clock", "Contacts"):
                add_to_home(label)
            d.long_press(d.find(desc="Clock", within="pager"))
            d.choose("add to folder")
            d.choose("new folder")
            d.find(rid="sheet_name")
            d.choose("done")
            d.long_press(d.find(desc="Contacts", within="pager"))
            d.choose("add to folder")
            d.choose("folder")
        d.find(desc="folder", within="pager")
        time.sleep(ICON_SETTLE_S)
        shot(outdir, "1-home")
        d.tap(d.find(desc="folder", within="pager"))
        d.find(rid="folder_card")
        time.sleep(ICON_SETTLE_S)
        shot(outdir, "2-folder")
        d.back()
        d.swipe_up()
        d.find(rid="search")
        time.sleep(ICON_SETTLE_S)
        shot(outdir, "3-drawer")
        d.back()
        d.long_press(d.find(desc="Settings", within="dock"))
        d.choose("edit icon & name")
        d.find(rid="sheet")
        time.sleep(ICON_SETTLE_S)
        shot(outdir, "4-edit")
        d.tap(d.find(rid="sheet_icon"))
        d.find(desc="match", within="picker_grid", timeout=20)
        if "mInputShown=true" in d.shell("dumpsys", "input_method", check=False):
            d.back()
            time.sleep(0.5)
        d.find(desc="match", within="picker_grid", timeout=10)
        time.sleep(ICON_SETTLE_S)
        shot(outdir, "5-picker")
        # the keyboard, the picker and the edit sheet each take one back
        while d.find_all(rid="sheet"):
            d.back()
        pager = d.find(rid="pager")
        left, _top, right, bottom = pager.bounds
        d.long_press(d.Node("", "", "", (left, bottom - 200, right, bottom - 100)))
        d.choose("launcher settings")
        d.tap(d.find(text="home grid"))
        d.find(rid="menu")
        shot(outdir, "6-settings")
    finally:
        for overlay in MONET_OVERLAYS:
            d.shell("cmd", "overlay", "disable", overlay, check=False)
        d.shell("cmd", "overlay", "disable", CUTOUT_OVERLAY, check=False)
        if prev_night is not None:
            d.shell("cmd", "uimode", "night", prev_night, check=False)
        if prev_theme is not None:
            if prev_theme == "null":
                d.shell(
                    "settings",
                    "delete",
                    "secure",
                    "theme_customization_overlay_packages",
                    check=False,
                )
            else:
                d.shell(
                    "settings",
                    "put",
                    "secure",
                    "theme_customization_overlay_packages",
                    shlex.quote(prev_theme),
                    check=False,
                )
        d.shell("cmd", "overlay", "enable-exclusive", THREE_BUTTON_NAV, check=False)
        if icon_pack_apk and icon_pack:
            d.uninstall(icon_pack)
        emulator.stop()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else OUTDIR)
