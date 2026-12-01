"""Drives a real Chrome window over the Chrome DevTools Protocol (CDP).

Playwright's sync API is not thread-safe, so every browser action runs on one
dedicated worker thread. Other threads call `BrowserController.run(fn, ...)`,
which queues the call and returns a Future.
"""

from __future__ import annotations

import os
import platform
import queue
import shutil
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import Future
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

CDP_PORT = int(os.environ.get("CDP_PORT", "9222"))
CDP_URL = f"http://127.0.0.1:{CDP_PORT}"
YOUTUBE = "https://www.youtube.com"

# Sites Alexa users name out loud -> URL.
SITE_SHORTCUTS = {
    "youtube": "https://www.youtube.com",
    "youtube music": "https://music.youtube.com",
    "spotify": "https://open.spotify.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "google drive": "https://drive.google.com",
    "drive": "https://drive.google.com",
    "calendar": "https://calendar.google.com",
    "google calendar": "https://calendar.google.com",
    "maps": "https://maps.google.com",
    "google maps": "https://maps.google.com",
    "netflix": "https://www.netflix.com",
    "prime video": "https://www.primevideo.com",
    "amazon": "https://www.amazon.com",
    "github": "https://github.com",
    "linkedin": "https://www.linkedin.com",
    "twitter": "https://x.com",
    "x": "https://x.com",
    "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com",
    "reddit": "https://www.reddit.com",
    "whatsapp": "https://web.whatsapp.com",
    "chatgpt": "https://chatgpt.com",
    "claude": "https://claude.ai",
    "wikipedia": "https://www.wikipedia.org",
}

# JS helpers evaluated inside pages.
JS_HAS_PLAYING = "() => [...document.querySelectorAll('video,audio')].some(m => !m.paused && !m.ended)"
JS_HAS_MEDIA = "() => document.querySelectorAll('video,audio').length > 0"
# First real video on a YouTube results page. Works with both the older
# ytd-video-renderer layout and the newer yt-lockup-view-model one, and skips
# ads, Shorts shelves and hidden templates.
JS_FIRST_YT_VIDEO = """() => {
  const skip = 'ytd-ad-slot-renderer, ytd-in-feed-ad-layout-renderer, ytd-promoted-video-renderer,'
    + ' ytd-promoted-sparkles-web-renderer, ytd-reel-shelf-renderer, ytd-shelf-renderer[is-shorts],'
    + ' ytm-shorts-lockup-view-model, ytm-shorts-lockup-view-model-v2, grid-shelf-view-model';
  const root = document.querySelector('ytd-search') || document;
  for (const a of root.querySelectorAll('a[href*="/watch?v="]')) {
    if (a.closest(skip)) continue;
    const r = a.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    const box = a.closest('ytd-video-renderer, yt-lockup-view-model') || a.parentElement;
    const t = box && box.querySelector('#video-title, a.yt-lockup-metadata-view-model__title, h3 a, h3');
    const title = (a.getAttribute('title') || (t && (t.getAttribute('title') || t.textContent)) || '').trim();
    return {href: a.getAttribute('href'), title};
  }
  return null;
}"""
JS_MEDIA = """(action) => {
  const all = [...document.querySelectorAll('video,audio')];
  if (!all.length) return 'no-media';
  const m = all.find(x => !x.paused) || all.sort((a,b) => (b.duration||0)-(a.duration||0))[0];
  switch (action) {
    case 'pause': m.pause(); break;
    case 'play': m.play(); break;
    case 'mute': m.muted = true; break;
    case 'unmute': m.muted = false; break;
    case 'volume_up': m.muted = false; m.volume = Math.min(1, m.volume + 0.2); break;
    case 'volume_down': m.volume = Math.max(0, m.volume - 0.2); break;
    case 'skip_forward': m.currentTime += 10; break;
    case 'skip_back': m.currentTime = Math.max(0, m.currentTime - 10); break;
    case 'restart': m.currentTime = 0; m.play(); break;
    default: return 'unknown';
  }
  return 'ok';
}"""


def find_chrome() -> str | None:
    if os.environ.get("CHROME_PATH"):
        return os.environ["CHROME_PATH"]
    system = platform.system()
    candidates: list[str] = []
    if system == "Windows":
        for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
            if base:
                candidates.append(os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"))
        for base in (os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES")):
            if base:
                candidates.append(os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"))
    elif system == "Darwin":
        candidates.append("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
            path = shutil.which(name)
            if path:
                candidates.append(path)
    return next((c for c in candidates if c and os.path.exists(c)), None)


def profile_dir() -> str:
    if os.environ.get("CHROME_PROFILE_DIR"):
        return os.environ["CHROME_PROFILE_DIR"]
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return str(Path(base) / "SayTab" / "chrome-profile")


def cdp_is_up() -> bool:
    try:
        with urllib.request.urlopen(f"{CDP_URL}/json/version", timeout=1) as r:
            return r.status == 200
    except Exception:
        return False


def launch_chrome() -> None:
    """Start Chrome with remote debugging on its own profile.

    Chrome 136+ ignores --remote-debugging-port on the default profile, so this
    uses a dedicated profile folder. Sign in to YouTube/Spotify there once and
    it stays signed in.
    """
    exe = find_chrome()
    if not exe:
        raise RuntimeError("Chrome not found. Install Google Chrome or set CHROME_PATH.")
    args = [
        exe,
        f"--remote-debugging-port={CDP_PORT}",
        f"--user-data-dir={profile_dir()}",
        "--autoplay-policy=no-user-gesture-required",
        "--no-first-run",
        "--no-default-browser-check",
        # Keep the page lifecycle normal when the window is covered or minimized
        # (Windows occlusion detection otherwise marks every tab hidden and
        # throttles playback).
        "--disable-features=CalculateNativeWinOcclusion",
        "--disable-backgrounding-occluded-windows",
        "--disable-renderer-backgrounding",
        "--disable-background-timer-throttling",
    ]
    if os.environ.get("CHROME_HEADLESS") == "1":
        args += ["--headless=new", "--no-sandbox", "--mute-audio"]
    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        if cdp_is_up():
            return
        time.sleep(0.25)
    raise RuntimeError(f"Chrome started but DevTools port {CDP_PORT} never opened.")


class BrowserController:
    def __init__(self) -> None:
        self._jobs: queue.Queue = queue.Queue()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="browser")
        self._thread.start()
        self._pw = None
        self._browser = None
        self.last_media_page: Page | None = None
        self.last_shown: Page | None = None  # tab SayTab last brought to the front

    # ---------- threading plumbing ----------
    def run(self, fn, *args, **kwargs) -> Future:
        fut: Future = Future()
        self._jobs.put((fut, fn, args, kwargs))
        return fut

    def _loop(self) -> None:
        self._pw = sync_playwright().start()
        while True:
            fut, fn, args, kwargs = self._jobs.get()
            if not fut.set_running_or_notify_cancel():
                continue
            try:
                fut.set_result(fn(self, *args, **kwargs))
            except Exception as e:  # report to caller, keep the worker alive
                fut.set_exception(e)

    # ---------- connection ----------
    def _context(self):
        if self._browser is None or not self._browser.is_connected():
            if not cdp_is_up():
                launch_chrome()
            self._browser = self._pw.chromium.connect_over_cdp(CDP_URL)
        ctx = self._browser.contexts[0] if self._browser.contexts else self._browser.new_context()
        return ctx

    def pages(self) -> list[Page]:
        return [p for p in self._context().pages if not p.url.startswith("devtools://")]

    def active_page(self) -> Page:
        """The tab in front. Chrome reports only the selected tab as visible, but a
        covered/minimized window (or headless) makes that ambiguous, so fall back
        to the tab SayTab itself showed last."""
        pages = self.pages()
        if not pages:
            return self._context().new_page()
        visible = []
        for p in pages:
            try:
                if p.evaluate("document.visibilityState") == "visible":
                    visible.append(p)
            except Exception:
                pass
        if len(visible) == 1:
            return visible[0]
        if self.last_shown in (visible or pages):
            return self.last_shown
        return (visible or pages)[-1]

    def tabs(self) -> list[dict]:
        out = []
        active = self.active_page()
        for i, p in enumerate(self.pages()):
            try:
                title = p.title()
            except Exception:
                title = ""
            out.append({"index": i, "title": title[:80], "url": p.url[:120], "active": p == active})
        return out

    def _show(self, page: Page) -> None:
        page.bring_to_front()
        self.last_shown = page

    def _reuse_or_new(self, host_part: str) -> Page:
        for p in self.pages():
            if host_part in p.url:
                return p
        return self._blank_or_new()

    def _blank_or_new(self) -> Page:
        active = self.active_page()
        return active if _is_blank(active.url) else self._context().new_page()

    # ---------- actions ----------
    def open_url(self, url: str, new_tab: bool = True) -> str:
        url = resolve_url(url)
        page = self._blank_or_new() if new_tab else self.active_page()
        page.goto(url, wait_until="domcontentloaded")
        self._show(page)
        return f"Opened {_short_title(page.title()) or 'it'}."

    def web_search(self, query: str) -> str:
        page = self._blank_or_new()
        page.goto("https://www.google.com/search?q=" + urllib.parse.quote_plus(query), wait_until="domcontentloaded")
        self._show(page)
        return f"Searching for {query}."

    def play(self, query: str, site: str = "youtube") -> str:
        if site == "spotify":
            return self._play_spotify(query)
        if site == "youtube_music":
            return self._play_ytmusic(query)
        return self._play_youtube(query)

    def _play_youtube(self, query: str) -> str:
        page = self._reuse_or_new("youtube.com")
        page.goto(YOUTUBE + "/results?search_query=" + urllib.parse.quote_plus(query),
                  wait_until="domcontentloaded")
        self._show(page)
        found = page.wait_for_function(JS_FIRST_YT_VIDEO, timeout=15000).json_value()
        href = found["href"]
        title = _short_title(" ".join((found.get("title") or "").split())) or query
        self._pause_others(except_page=page)
        page.goto(urllib.parse.urljoin(YOUTUBE, href), wait_until="domcontentloaded")
        self._show(page)
        try:  # nudge playback in case autoplay was blocked
            page.wait_for_function(
                "() => { const v = document.querySelector('video.html5-main-video, #movie_player video, video');"
                " if (!v) return false; if (v.paused) v.play().catch(() => {}); return !v.paused; }",
                timeout=8000, polling=500)
        except Exception:
            pass
        self.last_media_page = page
        return f"Playing {title} on YouTube."

    def _play_ytmusic(self, query: str) -> str:
        page = self._reuse_or_new("music.youtube.com")
        page.goto("https://music.youtube.com/search?q=" + urllib.parse.quote_plus(query), wait_until="domcontentloaded")
        self._show(page)
        self._pause_others(except_page=page)
        try:
            shelf = page.locator("ytmusic-card-shelf-renderer, ytmusic-responsive-list-item-renderer").first
            shelf.wait_for(timeout=12000)
            shelf.hover()
            shelf.locator("ytmusic-play-button-renderer").first.click(timeout=5000)
        except Exception:
            return f"I opened YouTube Music results for {query}, but couldn't press play."
        self.last_media_page = page
        return f"Playing {query} on YouTube Music."

    def _play_spotify(self, query: str) -> str:
        page = self._reuse_or_new("open.spotify.com")
        page.goto("https://open.spotify.com/search/" + urllib.parse.quote(query), wait_until="domcontentloaded")
        self._show(page)
        self._pause_others(except_page=page)
        try:
            row = page.locator("[data-testid='tracklist-row']").first
            row.wait_for(timeout=12000)
            row.hover()
            row.locator("button").first.click(timeout=5000)
        except Exception:
            return f"I opened Spotify results for {query}. Make sure you're signed in to Spotify in this browser."
        self.last_media_page = page
        return f"Playing {query} on Spotify."

    def _pause_others(self, except_page: Page) -> None:
        for p in self.pages():
            if p is except_page:
                continue
            try:
                if p.evaluate(JS_HAS_PLAYING):
                    p.evaluate(JS_MEDIA, "pause")
            except Exception:
                pass

    def _media_page(self, prefer_playing: bool) -> Page | None:
        pages = self.pages()
        if prefer_playing:
            for p in pages:
                try:
                    if p.evaluate(JS_HAS_PLAYING):
                        return p
                except Exception:
                    pass
        if self.last_media_page and self.last_media_page in pages:
            return self.last_media_page
        for p in reversed(pages):
            try:
                if "open.spotify.com" in p.url or p.evaluate(JS_HAS_MEDIA):
                    return p
            except Exception:
                pass
        return None

    def media(self, action: str) -> str:
        page = self._media_page(prefer_playing=action not in ("play",))
        if page is None:
            return "Nothing is playing right now."
        self.last_media_page = page
        url = page.url

        if action in ("fullscreen", "exit_fullscreen"):
            self._show(page)
            if "youtube.com" in url:
                is_fs = page.evaluate("() => !!document.fullscreenElement")
                if (action == "fullscreen") != is_fs:
                    page.keyboard.press("f")
            elif action == "exit_fullscreen":
                page.keyboard.press("Escape")
            return "Done."

        if "open.spotify.com" in url:
            spotify_buttons = {
                "pause": "control-button-playpause", "play": "control-button-playpause",
                "next": "control-button-skip-forward", "previous": "control-button-skip-back",
            }
            if action in spotify_buttons:
                page.locator(f"[data-testid='{spotify_buttons[action]}']").click(timeout=5000)
                return {"pause": "Paused.", "play": "Resuming.", "next": "Next track.", "previous": "Previous track."}[action]

        if action == "next":
            if "youtube.com" in url:
                page.keyboard.press("Shift+N")
                return "Next video."
            return "I can only skip tracks on YouTube and Spotify."
        if action == "previous":
            page.go_back(wait_until="domcontentloaded")
            return "Going back to the previous one."

        result = page.evaluate(JS_MEDIA, action)
        if result == "no-media":
            return "I couldn't find anything to control on that tab."
        return {
            "pause": "Paused.", "play": "Resuming.", "mute": "Muted.", "unmute": "Unmuted.",
            "volume_up": "Louder.", "volume_down": "Quieter.", "skip_forward": "Skipped ahead.",
            "skip_back": "Went back ten seconds.", "restart": "Starting over.",
        }.get(action, "Done.")

    def switch_tab(self, index: int) -> str:
        pages = self.pages()
        if not 0 <= index < len(pages):
            return "I couldn't find that tab."
        self._show(pages[index])
        return f"Switched to {_short_title(pages[index].title()) or 'that tab'}."

    def close_tab(self, index: int = -1) -> str:
        pages = self.pages()
        page = self.active_page() if index < 0 or index >= len(pages) else pages[index]
        title = page.title()
        if len(pages) == 1:
            page.goto("about:blank")  # keep Chrome alive
        else:
            page.close()
            self._show(self.active_page())
        return f"Closed {_short_title(title) or 'the tab'}."

    def close_tabs(self, which: str, match: str = "") -> str:
        """which: "matching" (title/URL contains match), "others" (all but the front tab), "all"."""
        pages = self.pages()
        active = self.active_page()
        m = match.lower().strip()
        if which == "others":
            victims = [p for p in pages if p != active]
        elif which == "all":
            victims = list(pages)
        else:
            def hay(p):
                try:
                    return (p.title() + " " + p.url).lower()
                except Exception:
                    return p.url.lower()
            victims = [p for p in pages if m and m in hay(p)]
        if not victims:
            return f"There are no {match} tabs open." if m else "There are no other tabs to close."
        keep_alive = len(victims) == len(pages)
        for p in victims[:-1] if keep_alive else victims:
            p.close()
        if keep_alive:
            victims[-1].goto("about:blank")  # keep Chrome running
        else:
            self._show(self.active_page())
        n = len(victims)
        return f"Closed {n} tab{'s' if n != 1 else ''}."

    def new_tab(self) -> str:
        page = self._context().new_page()
        page.goto("https://www.google.com", wait_until="domcontentloaded")
        self._show(page)
        return "Opened a new tab."

    def navigate(self, action: str) -> str:
        page = self.active_page()
        if action == "back":
            page.go_back(wait_until="domcontentloaded")
        elif action == "forward":
            page.go_forward(wait_until="domcontentloaded")
        elif action == "reload":
            page.reload(wait_until="domcontentloaded")
        elif action == "scroll_down":
            page.mouse.wheel(0, 700)
        elif action == "scroll_up":
            page.mouse.wheel(0, -700)
        elif action == "top":
            page.evaluate("window.scrollTo(0, 0)")
        return "Done."


def _short_title(title: str) -> str:
    """'Kesariya - Brahmastra | Ranbir Kapoor | ... | 4K' -> 'Kesariya - Brahmastra'."""
    title = title.removesuffix(" - YouTube").removesuffix(" - YouTube Music")
    for sep in (" | ", " · ", " (", " [", " ft.", " feat."):
        title = title.split(sep)[0]
    return title.strip(" -|")


def _is_blank(url: str) -> bool:
    return url in ("about:blank", "chrome://newtab/", "chrome://new-tab-page/", "")


def resolve_url(target: str) -> str:
    t = target.strip().lower().rstrip(".")
    if t.startswith(("http://", "https://")):
        return target.strip()
    if t in SITE_SHORTCUTS:
        return SITE_SHORTCUTS[t]
    spoken = t.replace(" dot ", ".").replace(" ", "")
    if "." in spoken:
        return "https://" + spoken
    return "https://www.google.com/search?btnI=1&q=" + urllib.parse.quote_plus(target)
