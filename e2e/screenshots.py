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
MONOCHROME_THEME = json.dumps(
    {
        "android.theme.customization.color_index": "1",
        "android.theme.customization.system_palette": "333333",
        "android.theme.customization.accent_color": "333333",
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


def add_to_home(label):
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
    try:
        d.shell("wm", "size", "reset")
        prev_theme = d.shell(
            "settings", "get", "secure", "theme_customization_overlay_packages"
        ).strip()
        d.shell(
            "settings",
            "put",
            "secure",
            "theme_customization_overlay_packages",
            shlex.quote(MONOCHROME_THEME),
        )
        d.shell("cmd", "overlay", "enable-exclusive", GESTURAL_NAV, check=False)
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
        d.seed_layout(layout)
        d.find(desc="Phone", within="dock")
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
