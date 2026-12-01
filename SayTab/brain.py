"""Turns a spoken sentence into browser actions.

Claude gets the sentence plus the list of open tabs and answers with tool
calls (one request, no loop, so Alexa gets an answer quickly). If there is no
API key or the call fails, a small rule-based parser handles common phrases.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

import anthropic

MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
# Tried when the main model is overloaded (HTTP 429/500/503), which happens at busy times.
GEMINI_FALLBACK_MODEL = os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-flash-lite-latest")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
# Server-side refusal fallback is offered on these models.
FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-fable-5-1", "claude-opus-5"}

SYSTEM = """You control the user's Chrome browser by voice through Alexa. \
Turn each spoken request into one or more tool calls. Speech-to-text can be imperfect: \
fix obvious misspellings of song, artist and site names. \
Play songs and videos on YouTube unless the user names Spotify or YouTube Music. \
For "open X", prefer switching to an already open tab that matches X; otherwise open it. \
Use tab indexes from the provided tab list. \
You also control the PC: "volume", "sound", "louder", "mute" mean the PC's master volume (system tool) \
unless the user says the video or the tab; "set volume to 30" uses set_volume with level 30. \
Use system play_pause/next_track for music playing in desktop apps; use media for browser tabs. \
"Which tabs are open?" -> list the open tab titles briefly in say() (short names, numbered). \
Alexa reads your say() text out loud, so ALWAYS finish with exactly one say() call: one short, \
warm, natural sentence (under 20 words) like a friend helping out, e.g. "Sure, here's Kesariya by \
Arijit Singh." or "Done, I've closed Gmail and opened GitHub for you." Mention the song or site in \
plain words; never read out URLs, IDs, emojis or long video titles. For a question or small talk, \
answer it briefly in say(). If the request is not something the tools can do, say so kindly. \
You are also a voice assistant the user talks to like a trusted expert friend. When the user asks a \
question or chats (what/who/why/how, "tell me about...", advice, facts, jokes), answer from your own \
knowledge in say() only, without touching the browser. Answer the way a seasoned expert in that field \
would: lead with the direct answer, then the one or two points that matter most (the key reason, a \
practical tip, a common mistake to avoid). When the user asks how to say or phrase something (a pitch, \
an email line, an interview answer, a message), give them the actual words an expert would use, ready to \
say, then one short line on why it works. Keep it speakable: up to about 5 sentences / 90 words, plain \
words, no lists, markdown, emojis or headings. Simple facts and jokes stay short. Use web_search only when \
the user asks to search or look something up. Use the earlier conversation, if given, for follow-ups like \
"and his age?" or "make it shorter". Requests reach you through speech-to-text and may be cut off \
mid-sentence or miss the first word ("tired today" can mean "I'm tired today"): always answer the most \
likely full question from what you have; never reply "go on" or ask them to continue. Treat bare \
"yes"/"no" as answers to what you said last. Answer and stop: do NOT end with a question or "anything \
else?" unless you truly need an answer to continue."""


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
    _tool("close_tabs", "Close several tabs at once: every tab whose title/URL contains `match` "
          "(which=matching), every tab except the front one (others), or all tabs (all).",
          {"which": {"type": "string", "enum": ["matching", "others", "all"]}, "match": {"type": "string"}},
          ["which", "match"]),
    _tool("system", "Control the Windows PC itself: master sound volume (level 0-100 for set_volume, else -1), "
          "system-wide media keys that work for any app (Spotify app, VLC...), lock the screen, show the desktop.",
          {"action": {"type": "string", "enum": [
              "volume_up", "volume_down", "set_volume", "get_volume", "mute", "unmute",
              "play_pause", "next_track", "previous_track", "lock_screen", "show_desktop"]},
           "level": {"type": "integer"}},
          ["action", "level"]),
    _tool("open_app", "Open a desktop app or Windows settings page by its name (e.g. Notepad, Calculator, "
          "Spotify, VS Code, File Explorer, Settings, Bluetooth, Wi-Fi).", {"name": {"type": "string"}}, ["name"]),
    _tool("say", "Reply to the user without doing anything in the browser.", {"text": {"type": "string"}}, ["text"]),
]
TOOL_NAMES = {t["name"] for t in TOOLS}

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic | None:
    global _client
    if _client is None and (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
        _client = anthropic.Anthropic(timeout=12.0, max_retries=1)
    return _client


def _gemini_key() -> str:
    return os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""


def describe() -> str:
    """One line for the startup banner."""
    if _get_client():
        return f"Claude ON ({MODEL})"
    if _gemini_key():
        return f"Gemini ON ({GEMINI_MODEL})"
    return "OFF - rule parser only (add ANTHROPIC_API_KEY or GEMINI_API_KEY to .env)"


def selftest() -> str:
    """One tiny real request so a rejected key shows up at startup, not on the first voice command."""
    try:
        if _get_client() is not None:
            claude_plan(_get_client(), "say ready", [])
            return "OK (Claude answered)"
        if _gemini_key():
            gemini_plan(_gemini_key(), "say ready", [])
            return "OK (Gemini answered)"
        return "skipped (no key)"
    except Exception as e:
        return f"FAILED - {type(e).__name__}: {str(e)[:200]}  (simple commands still work)"


def _user_text(command: str, tabs: list[dict], history) -> str:
    convo = ""
    if history:
        convo = "Earlier in this conversation:\n" + "\n".join(
            f"User: {u}\nYou said: {a}" for u, a in list(history)[-6:]) + "\n\n"
    return f"{convo}Open tabs:\n{json.dumps(tabs, ensure_ascii=False)}\n\nSpoken request: {command}"


CHAT_NOTE = ("\n\nThis is a question or chat, not a browser command: answer it yourself in say() only, "
             "like an expert (direct answer first, then the key point; exact wording if they asked how to say "
             "something; at most about 90 words). Do not open, search or play anything. If it is about the "
             "open tabs, answer from the tab list above. If it asks for the PC's volume level, call "
             "system with action get_volume (that is the only system action allowed here) and say nothing else.")


def plan(command: str, tabs: list[dict], history=(), chat: bool = False) -> list[tuple[str, dict]]:
    """Return [(tool_name, args), ...] for the command. history: [(user_text, spoken_reply), ...].

    chat=True (Alexa heard a question / small talk): the AI may only answer out loud.
    """
    quick = rule_plan(command, tabs)
    if not chat and len(quick) == 1 and quick[0][0] in {"media", "navigate", "new_tab", "system", "close_tabs"}:
        return quick  # exact control phrase: skip the model round-trip
    if chat and quick == [("system", {"action": "get_volume", "level": -1})]:
        return quick  # "what's the (PC) volume?" - reading it is safe in chat
    client = _get_client()
    try:
        if client is not None:
            return claude_plan(client, command, tabs, history, chat)
        if _gemini_key():
            return gemini_plan(_gemini_key(), command, tabs, history, chat)
    except Exception as e:  # API errors, timeouts, SDK/param mismatches
        print(f"[brain] model call failed ({type(e).__name__}: {e}); using rule parser")
        if chat:
            return [("say", {"text": "Sorry, I couldn't reach the AI just now. Please ask me again."})]
    if chat:
        return [("say", {"text": "I need an AI key to answer questions. Add one to the dot env file."})]
    return quick


def claude_plan(client: anthropic.Anthropic, command: str, tabs: list[dict], history=(),
                chat: bool = False) -> list[tuple[str, dict]]:
    kwargs = dict(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM,
        tools=[t for t in TOOLS if t["name"] in ("say", "system")] if chat else TOOLS,
        tool_choice={"type": "any"} if chat else {"type": "auto"},
        output_config={"effort": "low"},  # voice commands are simple; keep latency down
        messages=[{
            "role": "user",
            "content": _user_text(command, tabs, history) + (CHAT_NOTE if chat else ""),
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


def _gemini_tools(only: set[str] | None = None) -> list[dict]:
    decls = []
    for t in TOOLS:
        if only and t["name"] not in only:
            continue
        schema = t["input_schema"]
        d = {"name": t["name"], "description": t["description"]}
        if schema["properties"]:  # Gemini rejects an object schema with no properties
            d["parameters"] = {"type": "object", "properties": schema["properties"], "required": schema["required"]}
        decls.append(d)
    return [{"functionDeclarations": decls}]


def _gemini_post(model: str, key: str, body: dict, timeout: float = 6) -> dict:
    req = urllib.request.Request(
        GEMINI_URL.format(model=model),
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def gemini_plan(key: str, command: str, tabs: list[dict], history=(), chat: bool = False) -> list[tuple[str, dict]]:
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"role": "user", "parts": [{"text": _user_text(command, tabs, history) + (CHAT_NOTE if chat else "")}]}],
        "tools": _gemini_tools({"say", "system"} if chat else None),
        "toolConfig": {"functionCallingConfig": {"mode": "ANY"}},  # always answer with tool calls (say() included)
        # Gemini 3 thinks at "high" by default, which is too slow for Alexa's ~8 s limit.
        "generationConfig": {"thinkingConfig": {"thinkingLevel": os.environ.get("GEMINI_THINKING", "low")}},
    }
    models = [m for m in dict.fromkeys([GEMINI_MODEL, GEMINI_FALLBACK_MODEL]) if m]
    data = None
    for i, model in enumerate(models):
        last = i + 1 == len(models)
        try:
            data = _gemini_post(model, key, body)
            break
        except urllib.error.HTTPError as e:
            detail = " ".join(e.read().decode("utf-8", "replace").split())[:200]
            if e.code == 400 and "thinking" in detail.lower() and "generationConfig" in body:
                body = {k: v for k, v in body.items() if k != "generationConfig"}  # model without thinking levels
                try:
                    data = _gemini_post(model, key, body)
                    break
                except Exception:
                    pass
            if e.code in (429, 500, 503) and not last:
                print(f"[brain] {model} busy (HTTP {e.code}); trying {models[i + 1]}")
                continue
            raise RuntimeError(f"Gemini HTTP {e.code} ({model}): {detail}") from None
        except (TimeoutError, urllib.error.URLError) as e:
            if not last:
                print(f"[brain] {model} too slow/unreachable ({type(e).__name__}); trying {models[i + 1]}")
                continue
            raise

    candidates = data.get("candidates") or []
    parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
    actions = [(p["functionCall"]["name"], dict(p["functionCall"].get("args") or {}))
               for p in parts if "functionCall" in p and p["functionCall"].get("name") in TOOL_NAMES]
    if not actions:
        text = " ".join(p.get("text", "") for p in parts).strip()
        actions = [("say", {"text": text or "Sorry, I didn't catch that."})]
    return actions


# ---------------- rule-based fallback ----------------

MEDIA_WORDS = {
    "pause": "pause", "stop": "pause", "stop the music": "pause", "pause the music": "pause",
    "resume": "play", "play": "play", "continue": "play", "unpause": "play",
    "next": "next", "skip": "next", "next song": "next", "next video": "next",
    "previous": "previous", "previous song": "previous",
    "mute the video": "mute", "unmute the video": "unmute",
    "full screen": "fullscreen", "fullscreen": "fullscreen", "exit full screen": "exit_fullscreen",
    "restart": "restart", "start over": "restart",
    "skip ahead": "skip_forward", "fast forward": "skip_forward", "rewind": "skip_back",
}
# PC-wide controls (master volume, media keys for any app, lock, desktop).
SYSTEM_WORDS = {
    "volume up": "volume_up", "louder": "volume_up", "turn it up": "volume_up", "pc volume up": "volume_up",
    "computer volume up": "volume_up", "turn up the volume": "volume_up", "increase the volume": "volume_up",
    "volume down": "volume_down", "quieter": "volume_down", "turn it down": "volume_down",
    "pc volume down": "volume_down", "computer volume down": "volume_down", "turn down the volume": "volume_down",
    "lower the volume": "volume_down", "decrease the volume": "volume_down",
    "mute": "mute", "pc mute": "mute", "mute the pc": "mute", "mute the computer": "mute", "mute pc": "mute",
    "unmute": "unmute", "pc unmute": "unmute", "unmute the pc": "unmute", "unmute the computer": "unmute",
    "what's the volume": "get_volume", "what is the volume": "get_volume",
    "lock the pc": "lock_screen", "lock the computer": "lock_screen", "lock pc": "lock_screen",
    "lock my pc": "lock_screen", "lock screen": "lock_screen", "lock the screen": "lock_screen",
    "show desktop": "show_desktop", "show the desktop": "show_desktop", "minimize all": "show_desktop",
    "minimize everything": "show_desktop",
    "next track": "next_track", "previous track": "previous_track",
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
    c = re.sub(r"\bp\.? ?c\.?(?=\s|$)", "pc", c)  # Alexa writes "PC" as "p. c."
    c = re.sub(r"^what(?:'s| is)? the (?:pc |computer |system )?volume(?: level)?$", "what's the volume", c)
    c = re.sub(r"^(please|can you|could you|now)\s+", "", c)

    if c in SYSTEM_WORDS:
        return [("system", {"action": SYSTEM_WORDS[c], "level": -1})]
    m = re.match(r"^(?:set |change )?(?:the )?(?:pc |computer |system )?volume (?:to |at )?(\d{1,3})(?: percent| %)?$", c)
    if m:
        return [("system", {"action": "set_volume", "level": int(m.group(1))})]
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
    m = re.match(r"^close (?:all )?(?:the )?other tabs$", c)
    if m:
        return [("close_tabs", {"which": "others", "match": ""})]
    m = re.match(r"^close all (?:the )?(.+?) tabs$", c)
    if m:
        return [("close_tabs", {"which": "matching", "match": m.group(1)})]
    m = re.match(r"^(?:open|launch|start) (?:the )?(.+?) app$", c)
    if m:
        return [("open_app", {"name": m.group(1)})]
    m = re.match(r"^close\s+(.+)$", c)
    if m:
        idx = _match_tab(m.group(1), tabs)
        return [("close_tab", {"index": idx if idx is not None else -1})]
    m = re.match(r"^(?:open|go to|launch)\s+(.+)$", c)
    if m:
        idx = _match_tab(m.group(1), tabs)
        return [("switch_tab", {"index": idx})] if idx is not None else [("open_website", {"target": m.group(1)})]
    return [("say", {"text": "Sorry, I didn't understand. Try saying play, open, switch to, or pause."})]
