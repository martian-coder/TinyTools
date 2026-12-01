"""Control the Windows PC itself: sound, media keys, apps, lock screen, desktop.

Uses pycaw (Windows Core Audio) for exact volume when it's installed and falls back
to the keyboard's volume keys otherwise. On non-Windows systems every action just
reports that it needs Windows, so the rest of SayTab keeps working.
"""

from __future__ import annotations

import difflib
import glob
import os
import sys
import time

IS_WINDOWS = sys.platform == "win32"

# Virtual-key codes (https://learn.microsoft.com/windows/win32/inputdev/virtual-key-codes)
VK_VOLUME_MUTE, VK_VOLUME_DOWN, VK_VOLUME_UP = 0xAD, 0xAE, 0xAF
VK_MEDIA_NEXT, VK_MEDIA_PREV, VK_MEDIA_PLAY_PAUSE = 0xB0, 0xB1, 0xB3
VK_LWIN, VK_D = 0x5B, 0x44
KEYEVENTF_KEYUP = 0x0002
STEP = 10  # percent per "louder"/"quieter"

# Spoken app names -> what Windows can start directly (built-ins without Start-menu shortcuts).
APP_ALIASES = {
    "calculator": "calc.exe", "calc": "calc.exe", "notepad": "notepad.exe", "paint": "mspaint.exe",
    "file explorer": "explorer.exe", "explorer": "explorer.exe", "files": "explorer.exe",
    "my computer": "explorer.exe", "this pc": "explorer.exe",
    "task manager": "taskmgr.exe", "settings": "ms-settings:", "windows settings": "ms-settings:",
    "sound settings": "ms-settings:sound", "bluetooth": "ms-settings:bluetooth",
    "wifi": "ms-settings:network-wifi", "wi-fi": "ms-settings:network-wifi",
    "display settings": "ms-settings:display", "command prompt": "cmd.exe", "terminal": "wt.exe",
    "powershell": "powershell.exe", "snipping tool": "ms-screenclip:", "camera": "microsoft.windows.camera:",
}


def _key(vk: int, times: int = 1) -> None:
    import ctypes
    user32 = ctypes.windll.user32
    for _ in range(times):
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.01)


def _endpoint():
    """pycaw volume interface, or None when pycaw isn't available."""
    try:
        import comtypes
        from pycaw.pycaw import AudioUtilities
        comtypes.CoInitialize()  # needed on Flask's worker threads; harmless if already done
        speakers = AudioUtilities.GetSpeakers()
        if hasattr(speakers, "EndpointVolume"):  # pycaw >= 2024
            return speakers.EndpointVolume
        from ctypes import POINTER, cast
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import IAudioEndpointVolume
        iface = speakers.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        return cast(iface, POINTER(IAudioEndpointVolume))
    except Exception:
        return None


def system(action: str, level: int = -1) -> str:
    if not IS_WINDOWS:
        return "PC controls only work when SayTab runs on Windows."
    ep = _endpoint()

    def current() -> int | None:
        return round(ep.GetMasterVolumeLevelScalar() * 100) if ep else None

    def set_level(pct: int) -> None:
        pct = max(0, min(100, pct))
        if ep:
            ep.SetMute(0, None)
            ep.SetMasterVolumeLevelScalar(pct / 100, None)
        else:  # each volume key press is 2%: go to zero, then up
            _key(VK_VOLUME_DOWN, 50)
            _key(VK_VOLUME_UP, pct // 2)

    if action == "volume_up":
        if ep:
            set_level((current() or 0) + STEP)
            return f"PC volume {current()} percent."
        _key(VK_VOLUME_UP, STEP // 2)
        return "Turned the PC up."
    if action == "volume_down":
        if ep:
            set_level((current() or 0) - STEP)
            return f"PC volume {current()} percent."
        _key(VK_VOLUME_DOWN, STEP // 2)
        return "Turned the PC down."
    if action == "set_volume":
        if level < 0:
            return "What volume level? Say a number from zero to a hundred."
        set_level(level)
        return f"PC volume set to {max(0, min(100, level))} percent."
    if action == "get_volume":
        if ep:
            muted = ep.GetMute()
            return f"PC volume is {current()} percent{', and muted' if muted else ''}."
        return "I can't read the volume on this PC, but I can change it."
    if action in ("mute", "unmute"):
        if ep:
            ep.SetMute(1 if action == "mute" else 0, None)
        else:
            _key(VK_VOLUME_MUTE)  # toggles
        return "PC muted." if action == "mute" else "PC sound back on."
    if action == "play_pause":
        _key(VK_MEDIA_PLAY_PAUSE)
        return "Done."
    if action == "next_track":
        _key(VK_MEDIA_NEXT)
        return "Next track."
    if action == "previous_track":
        _key(VK_MEDIA_PREV)
        return "Previous track."
    if action == "lock_screen":
        import ctypes
        ctypes.windll.user32.LockWorkStation()
        return "Locked the PC."
    if action == "show_desktop":
        import ctypes
        user32 = ctypes.windll.user32
        user32.keybd_event(VK_LWIN, 0, 0, 0)
        user32.keybd_event(VK_D, 0, 0, 0)
        user32.keybd_event(VK_D, 0, KEYEVENTF_KEYUP, 0)
        user32.keybd_event(VK_LWIN, 0, KEYEVENTF_KEYUP, 0)
        return "Here's the desktop."
    return "I can't do that on the PC yet."


def _start_menu_shortcuts() -> dict[str, str]:
    roots = [os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), r"Microsoft\Windows\Start Menu\Programs"),
             os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs")]
    found: dict[str, str] = {}
    for root in roots:
        for path in glob.glob(os.path.join(root, "**", "*.lnk"), recursive=True):
            name = os.path.splitext(os.path.basename(path))[0].lower()
            if "uninstall" not in name:
                found.setdefault(name, path)
    return found


def open_app(name: str) -> str:
    if not IS_WINDOWS:
        return "Opening apps only works when SayTab runs on Windows."
    spoken = " ".join(name.lower().replace("the ", " ").split()).removesuffix(" app")
    target = APP_ALIASES.get(spoken)
    label = spoken
    if not target:
        shortcuts = _start_menu_shortcuts()
        exact = [n for n in shortcuts if n == spoken] or [n for n in shortcuts if n.startswith(spoken)] \
            or [n for n in shortcuts if spoken in n]
        best = exact[:1] or difflib.get_close_matches(spoken, list(shortcuts), n=1, cutoff=0.6)
        if not best:
            return f"I couldn't find an app called {name} on this PC."
        label, target = best[0], shortcuts[best[0]]
    os.startfile(target)  # only Start-menu shortcuts and the built-in list above, never arbitrary text
    return f"Opening {label.title()}."
