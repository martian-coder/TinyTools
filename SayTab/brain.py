"""Turns a spoken sentence into browser actions.

Claude gets the sentence plus the list of open tabs and answers with tool
calls (one request, no loop, so Alexa gets an answer quickly). If there is no
API key or the call fails, a small rule-based parser handles common phrases.
"""

from __future__ import annotations

import json
import os
import re

import anthropic

MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")
# Server-side refusal fallback is offered on these models.
FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-fable-5-1", "claude-opus-5"}

SYSTEM = """You control the user's Chrome browser by voice through Alexa. \
Turn each spoken request into one or more tool calls. Speech-to-text can be imperfect: \
fix obvious misspellings of song, artist and site names. \
Play songs and videos on YouTube unless the user names Spotify or YouTube Music. \
For "open X", prefer switching to an already open tab that matches X; otherwise open it. \
Use tab indexes from the provided tab list. \
If the request is not something the tools can do, call say() with a one-sentence reply."""


def _tool(name, description, props, required):
    return {
        "name": name,
        "description": description,
        "strict": True,
        "input_schema": {"type": "object", "properties": props, "required": required, "additionalProperties": False},
    }


TOOLS = [
    _tool("play", "Search for a song/video/artist/playlist and start playing the top result.",
          {"query": {"type": "string"},
           "site": {"type": "string", "enum": ["youtube", "youtube_music", "spotify"]}},
          ["query", "site"]),
    _tool("open_website", "Open a website in a new tab. Accepts a URL, a domain, or a well-known site name.",
          {"target": {"type": "string"}}, ["target"]),
    _tool("web_search", "Google search in a new tab.", {"query": {"type": "string"}}, ["query"]),
    _tool("switch_tab", "Bring an already open tab to the front.", {"index": {"type": "integer"}}, ["index"]),
    _tool("close_tab", "Close a tab. index -1 means the current tab.", {"index": {"type": "integer"}}, ["index"]),
    _tool("new_tab", "Open a blank new tab.", {}, []),
    _tool("media", "Control whatever is playing (or was last playing).",
          {"action": {"type": "string", "enum": [
              "pause", "play", "next", "previous", "mute", "unmute", "volume_up", "volume_down",
              "skip_forward", "skip_back", "restart", "fullscreen", "exit_fullscreen"]}},
          ["action"]),
    _tool("navigate", "Navigate or scroll the current tab.",
          {"action": {"type": "string", "enum": ["back", "forward", "reload", "scroll_down", "scroll_up", "top"]}},
          ["action"]),
    _tool("say", "Reply to the user without doing anything in the browser.", {"text": {"type": "string"}}, ["text"]),
]
TOOL_NAMES = {t["name"] for t in TOOLS}

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic | None:
    global _client
    if _client is None and (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
        _client = anthropic.Anthropic(timeout=12.0, max_retries=1)
    return _client


def plan(command: str, tabs: list[dict]) -> list[tuple[str, dict]]:
    """Return [(tool_name, args), ...] for the command."""
    quick = rule_plan(command, tabs)
    if len(quick) == 1 and quick[0][0] in {"media", "navigate", "new_tab"}:
        return quick  # exact control phrase: skip the model round-trip
    client = _get_client()
    if client is None:
        return rule_plan(command, tabs)
    try:
        return claude_plan(client, command, tabs)
    except Exception as e:  # API errors, timeouts, SDK/param mismatches
        print(f"[brain] Claude call failed ({type(e).__name__}: {e}); using rule parser")
        return rule_plan(command, tabs)


def claude_plan(client: anthropic.Anthropic, command: str, tabs: list[dict]) -> list[tuple[str, dict]]:
    kwargs = dict(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM,
        tools=TOOLS,
        tool_choice={"type": "auto"},
        output_config={"effort": "low"},  # voice commands are simple; keep latency down
        messages=[{
            "role": "user",
            "content": f"Open tabs:\n{json.dumps(tabs, ensure_ascii=False)}\n\nSpoken request: {command}",
        }],
    )
    if MODEL in FALLBACK_MODELS:
        kwargs["betas"] = ["server-side-fallback-2026-07-01"]
        kwargs["fallbacks"] = "default"
    response = client.beta.messages.create(**kwargs)

    if response.stop_reason == "refusal":
        return [("say", {"text": "Sorry, I can't help with that one."})]

    actions = [(b.name, dict(b.input)) for b in response.content if b.type == "tool_use" and b.name in TOOL_NAMES]
    if not actions:
        text = " ".join(b.text for b in response.content if b.type == "text").strip()
        actions = [("say", {"text": text or "Sorry, I didn't catch that."})]
    return actions


# ---------------- rule-based fallback ----------------

MEDIA_WORDS = {
    "pause": "pause", "stop": "pause", "stop the music": "pause", "pause the music": "pause",
    "resume": "play", "play": "play", "continue": "play", "unpause": "play",
    "next": "next", "skip": "next", "next song": "next", "next video": "next",
    "previous": "previous", "previous song": "previous",
    "mute": "mute", "unmute": "unmute",
    "volume up": "volume_up", "louder": "volume_up", "turn it up": "volume_up",
    "volume down": "volume_down", "quieter": "volume_down", "turn it down": "volume_down",
    "full screen": "fullscreen", "fullscreen": "fullscreen", "exit full screen": "exit_fullscreen",
    "restart": "restart", "start over": "restart",
    "skip ahead": "skip_forward", "fast forward": "skip_forward", "rewind": "skip_back",
}
NAV_WORDS = {"go back": "back", "back": "back", "go forward": "forward", "forward": "forward",
             "reload": "reload", "refresh": "reload", "scroll down": "scroll_down", "scroll up": "scroll_up",
             "go to top": "top", "scroll to top": "top"}


def _match_tab(target: str, tabs: list[dict]) -> int | None:
    stop = {"the", "tab", "my", "page", "com", "www", "http", "https", "org", "net", "dot", "co", "in"}
    words = [w for w in re.findall(r"[a-z0-9]+", target.lower()) if w not in stop]
    if not words:
        return None
    best, best_score = None, 0
    for t in tabs:
        hay = (t["title"] + " " + t["url"]).lower()
        score = sum(w in hay for w in words)
        if score > best_score:
            best, best_score = t["index"], score
    needed = len(words) if len(words) <= 2 else (len(words) + 1) // 2
    return best if best_score >= needed else None


def rule_plan(command: str, tabs: list[dict]) -> list[tuple[str, dict]]:
    c = re.sub(r"[^\w\s.'-]", "", command.lower()).strip()
    c = re.sub(r"^(please|can you|could you|now)\s+", "", c)

    if c in MEDIA_WORDS:
        return [("media", {"action": MEDIA_WORDS[c]})]
    if c in NAV_WORDS:
        return [("navigate", {"action": NAV_WORDS[c]})]
    if c in ("new tab", "open a new tab", "open new tab"):
        return [("new_tab", {})]
    if c in ("close tab", "close this tab", "close the tab", "close it"):
        return [("close_tab", {"index": -1})]

    m = re.match(r"^play\s+(.+?)(?:\s+on\s+(youtube music|youtube|spotify))?$", c)
    if m:
        site = {"spotify": "spotify", "youtube music": "youtube_music"}.get(m.group(2) or "", "youtube")
        return [("play", {"query": m.group(1), "site": site})]
    m = re.match(r"^(?:search(?: for)?|google|look up)\s+(.+)$", c)
    if m:
        return [("web_search", {"query": m.group(1)})]
    m = re.match(r"^(?:switch to|go to tab|show)\s+(.+)$", c)
    if m:
        idx = _match_tab(m.group(1), tabs)
        return [("switch_tab", {"index": idx})] if idx is not None else [("open_website", {"target": m.group(1)})]
    m = re.match(r"^close\s+(.+)$", c)
    if m:
        idx = _match_tab(m.group(1), tabs)
        return [("close_tab", {"index": idx if idx is not None else -1})]
    m = re.match(r"^(?:open|go to|launch)\s+(.+)$", c)
    if m:
        idx = _match_tab(m.group(1), tabs)
        return [("switch_tab", {"index": idx})] if idx is not None else [("open_website", {"target": m.group(1)})]
    return [("say", {"text": "Sorry, I didn't understand. Try saying play, open, switch to, or pause."})]
