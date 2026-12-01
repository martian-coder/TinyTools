"""SayTab: say it, and it happens in a tab.

Run:  python server.py
Alexa skill endpoint:  https://<your-tunnel-host>/alexa/<ENDPOINT_SECRET>
Local test:            curl -X POST localhost:5005/command -d "play lofi beats"
"""

from __future__ import annotations

import os
import re
import secrets
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from datetime import datetime, timezone

from config import load_env

load_env()
os.environ.setdefault("FLASK_SKIP_DOTENV", "1")  # we load .env ourselves; silences Flask's python-dotenv tip
for _stream in (sys.stdout, sys.stderr):  # song titles in any script; never crash on a cp1252 console
    try:
        _stream.reconfigure(errors="replace")
    except Exception:
        pass

from flask import Flask, abort, jsonify, request  # noqa: E402

import brain  # noqa: E402
import system_control  # noqa: E402
from browser import BrowserController  # noqa: E402

PORT = int(os.environ.get("PORT", "5005"))
SECRET = os.environ.get("ENDPOINT_SECRET", "")
SKILL_ID = os.environ.get("ALEXA_SKILL_ID", "")
ALEXA_DEADLINE = 6.5  # Alexa gives up after ~8s; answer before that.

app = Flask(__name__)
browser = BrowserController()
_pool = ThreadPoolExecutor(max_workers=4)


# ---------------- core ----------------

# Browser replies that mean "nothing happened" - speak these instead of the AI's upbeat line.
_PROBLEM_MARKERS = ("nothing is playing", "couldn't", "i can only", "sorry", "make sure you're signed in")


def run_actions(actions: list[tuple[str, dict]], chat: bool = False) -> str:
    """Run the actions; the AI's say() line is what Alexa speaks unless something went wrong."""
    replies, spoken, problems = [], [], []
    for name, args in actions:
        if name == "say":
            spoken.append(args.get("text", "").strip())
            continue
        if chat and not (name == "system" and args.get("action") == "get_volume"):
            print(f"[cmd] ignoring {name} {args} in chat mode", file=sys.stderr)
            continue  # questions may read the volume but never change anything
        if name in ("system", "open_app"):  # PC-level actions don't need the browser thread
            try:
                reply = (system_control.system(args.get("action", ""), int(args.get("level", -1)))
                         if name == "system" else system_control.open_app(args.get("name", "")))
            except Exception as e:
                print(f"[cmd] {name} failed: {type(e).__name__}: {e}", file=sys.stderr)
                reply = "Sorry, I couldn't do that on the PC."
            replies.append(reply)
            if any(m in reply.lower() for m in _PROBLEM_MARKERS):
                problems.append(reply)
            continue
        fn = {
            "play": lambda b, a: b.play(a["query"], a.get("site", "youtube")),
            "open_website": lambda b, a: b.open_url(a["target"]),
            "web_search": lambda b, a: b.web_search(a["query"]),
            "switch_tab": lambda b, a: b.switch_tab(int(a["index"])),
            "close_tab": lambda b, a: b.close_tab(int(a.get("index", -1))),
            "new_tab": lambda b, a: b.new_tab(),
            "media": lambda b, a: b.media(a["action"]),
            "close_tabs": lambda b, a: b.close_tabs(a.get("which", "matching"), a.get("match", "")),
            "navigate": lambda b, a: b.navigate(a["action"]),
        }[name]
        try:
            reply = browser.run(fn, args).result(timeout=40)
        except Exception as e:
            print(f"[cmd] {name} failed: {type(e).__name__}: {str(e).splitlines()[0]}", file=sys.stderr)
            reply = "Sorry, the browser couldn't do that. Check that the page loads."
        replies.append(reply)
        if any(m in reply.lower() for m in _PROBLEM_MARKERS):
            problems.append(reply)
    if problems:
        return " ".join(problems)
    if any(spoken):
        return " ".join(t for t in spoken if t)
    return " ".join(r for r in replies if r) or "Done."


def handle_command(command: str, history=(), chat: bool = False) -> str:
    t0 = time.time()
    tabs = browser.run(lambda b: b.tabs()).result(timeout=20)  # chat can answer "which tabs are open?"
    actions = brain.plan(command, tabs, history, chat=chat)
    print(f"[cmd] {command!r} -> {actions}  ({time.time() - t0:.1f}s to plan)")
    reply = run_actions(actions, chat)
    print(f"[cmd] done in {time.time() - t0:.1f}s: {reply}")
    return reply


# Per-Alexa-session memory so follow-up questions work ("and how old is he?").
_sessions: dict[str, dict] = {}
_sessions_lock = threading.Lock()
SESSION_TTL = 30 * 60  # keep the conversation for 30 min, so "Alexa, open SayTab" picks it up again


def get_session(session_id: str | None) -> dict | None:
    if not session_id:
        return None
    now = time.time()
    with _sessions_lock:
        for sid in [k for k, v in _sessions.items() if now - v["seen"] > SESSION_TTL]:
            del _sessions[sid]
        sess = _sessions.setdefault(session_id, {"history": deque(maxlen=10), "pending": None})
        sess["seen"] = now
        return sess


def take_late_answer(sess: dict | None) -> str:
    """An answer that missed Alexa's deadline last turn, if it is ready now."""
    if not sess or not sess.get("pending"):
        return ""
    command, fut = sess["pending"]
    if not fut.done():
        return ""
    sess["pending"] = None
    try:
        reply = fut.result()
    except Exception:
        return ""
    sess["history"].append((command, reply))
    return reply


def handle_with_deadline(command: str, deadline: float, sess: dict | None = None, chat: bool = False) -> str:
    """Run the command in the background; answer Alexa in time either way."""
    fut = _pool.submit(handle_command, command, list(sess["history"]) if sess else (), chat)
    try:
        reply = fut.result(timeout=deadline)
    except FutureTimeout:
        if sess is not None:
            sess["pending"] = (command, fut)  # spoken at the start of the next turn
        return "On it, give me a second."
    except Exception as e:
        print(f"[cmd] error: {type(e).__name__}: {e}", file=sys.stderr)
        return "Sorry, something went wrong with the browser."
    if sess is not None:
        sess["history"].append((command, reply))
    return reply


# ---------------- Alexa ----------------

# Question/chat intents -> the word Alexa's slot drops ("what", "who", ...); Gemini answers these.
CHAT_INTENTS = {
    "AskWhatIntent": "what", "AskWhoIntent": "who", "AskWhyIntent": "why", "AskHowIntent": "how",
    "AskWhenIntent": "when", "AskWhereIntent": "where", "AskWhichIntent": "which", "ChatIntent": "tell me",
}


# Conversation starters ("I'm tired...", "yes, play it", "thanks!") each have their own intent
# because Alexa's free-text slot drops the opening words; the intent name gives them back.
TALK_STARTERS = ["i", "i'm", "i am", "i feel", "i think", "i was", "i have", "my", "it's", "it is", "that's", "that is", "this is", "you", "you're", "are you", "do you", "did you", "will you", "the", "a", "an", "and", "but", "so", "well", "okay", "ok", "yes", "yeah", "no", "nope", "hey", "hi", "hello", "thanks", "thank you", "good", "great", "nice", "cool", "wow", "maybe", "sure", "actually", "really", "oh", "hmm", "is", "are", "can i", "should i", "could i", "there's", "there is", "we", "let's talk", "remind me", "suggest", "recommend", "any", "more", "again", "another"]


def _talk_intent_name(prefix: str) -> str:
    return "Talk" + "".join(w.capitalize() for w in re.findall(r"[a-z]+", prefix)) + "Intent"


TALK_INTENTS = {_talk_intent_name(w): w for w in TALK_STARTERS}

# PC/browser command starters ("PC volume up", "close all YouTube tabs", "lock the computer"):
# like the talk starters, the intent name gives back the words the slot drops, but these are
# commands, so the AI may act (they are not chat).
CMD_STARTERS = ["pc", "computer", "system", "laptop", "desktop", "windows", "turn up", "turn down", "volume", "sound", "mute", "unmute", "lock", "minimize", "close all", "close the other", "close other", "open the app", "start the app", "launch the app", "next track", "previous track", "my pc", "the pc", "the computer", "list"]
CMD_INTENTS = {"Cmd" + _talk_intent_name(w)[4:]: w for w in CMD_STARTERS}
CHAT_INTENTS.update(TALK_INTENTS)


def intent_to_command(intent: dict) -> str | None:
    name = intent.get("name", "")
    slots = {k: (v.get("value") or "") for k, v in (intent.get("slots") or {}).items()}

    def slot_id(key: str) -> str:
        try:
            res = intent["slots"][key]["resolutions"]["resolutionsPerAuthority"][0]
            if res["status"]["code"] == "ER_SUCCESS_MATCH":
                return res["values"][0]["value"]["name"]
        except (KeyError, IndexError, TypeError):
            pass
        return slots.get(key, "")

    if name == "PlayIntent":
        return f"play {slots.get('query', '')}"  # "on spotify" stays inside the query text
    if name == "OpenIntent":
        return f"open {slots.get('target', '')}"
    if name == "SwitchIntent":
        return f"switch to {slots.get('target', '')}"
    if name == "CloseIntent":
        return f"close {slots.get('target') or 'this tab'}"
    if name == "SearchIntent":
        return f"search for {slots.get('query', '')}"
    if name == "ControlIntent":
        return slot_id("action")
    if name == "CommandIntent":
        return slots.get("command", "")
    if name in CHAT_INTENTS:
        return f"{CHAT_INTENTS[name]} {slots.get('question') or slots.get('text') or ''}".strip()
    if name in CMD_INTENTS:
        return f"{CMD_INTENTS[name]} {slots.get('text', '')}".strip()
    if name in ("AMAZON.YesIntent", "AMAZON.NoIntent"):
        return "yes" if name == "AMAZON.YesIntent" else "no"
    return {
        "AMAZON.PauseIntent": "pause",
        "AMAZON.ResumeIntent": "resume",
        "AMAZON.NextIntent": "next",
        "AMAZON.PreviousIntent": "previous",
        "AMAZON.StartOverIntent": "restart",
    }.get(name)


# A barely-there reprompt: after ~8 s of silence Alexa says a soft "Hmm?" and listens ~8 s more,
# instead of "Anything else?". (Alexa rejects a reprompt that is only a pause, so it can't be silent.)
# Set QUIET_REPROMPT=0 in .env for the spoken one, or REPROMPT_TEXT to change the word.
QUIET_REPROMPT = os.environ.get("QUIET_REPROMPT", "1") != "0"
REPROMPT_TEXT = os.environ.get("REPROMPT_TEXT", "Hmm?")
SILENT = object()


def alexa_response(text: str, end_session: bool = True, reprompt=None) -> dict:
    resp: dict = {
        "outputSpeech": {"type": "PlainText", "text": text},
        "shouldEndSession": end_session,
    }
    if reprompt and not end_session:
        if reprompt is SILENT or QUIET_REPROMPT:
            speech = {"type": "PlainText", "text": REPROMPT_TEXT}
        else:
            speech = {"type": "PlainText", "text": reprompt}
        resp["reprompt"] = {"outputSpeech": speech}
    return {"version": "1.0", "response": resp}


def verify_alexa(body: dict) -> None:
    """Reject requests that aren't for our skill or are stale.

    The endpoint URL also carries a random secret, so random scanners can't hit it.
    """
    app_id = (
        body.get("context", {}).get("System", {}).get("application", {}).get("applicationId")
        or body.get("session", {}).get("application", {}).get("applicationId")
    )
    if SKILL_ID and app_id != SKILL_ID:
        abort(403)
    ts = body.get("request", {}).get("timestamp")
    if ts:
        sent = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if abs((datetime.now(timezone.utc) - sent).total_seconds()) > 150:
            abort(400)


@app.post("/alexa/<secret>")
def alexa(secret: str):
    if not SECRET or not secrets.compare_digest(secret, SECRET):
        abort(404)
    body = request.get_json(force=True, silent=True) or {}
    verify_alexa(body)
    req = body.get("request", {})
    rtype = req.get("type")

    if rtype == "LaunchRequest":
        uid = body.get("context", {}).get("System", {}).get("user", {}).get("userId")
        with _sessions_lock:
            recent = uid in _sessions and _sessions[uid]["history"] and time.time() - _sessions[uid]["seen"] < SESSION_TTL
        greeting = "I'm back. What's on your mind?" if recent else "Hi! What's on your mind?"
        return jsonify(alexa_response(greeting, end_session=False, reprompt="I'm listening."))
    if rtype == "SessionEndedRequest":
        return jsonify({"version": "1.0", "response": {}})
    if rtype != "IntentRequest":
        return jsonify(alexa_response("Okay."))

    intent = req.get("intent", {})
    name = intent.get("name", "")
    if name == "AMAZON.HelpIntent":
        return jsonify(alexa_response(
            "You can say: play a song, pause, next, open YouTube, switch to Gmail, close this tab, or search for something.",
            end_session=False, reprompt="What should I do?"))
    if name in ("AMAZON.CancelIntent", "AMAZON.NavigateHomeIntent"):
        return jsonify(alexa_response("Okay."))
    if name == "AMAZON.StopIntent":
        handle_with_deadline("pause", 3)
        return jsonify(alexa_response("Stopped."))
    if name == "AMAZON.FallbackIntent":
        return jsonify(alexa_response("Sorry, say that again?", end_session=False, reprompt="I'm listening."))

    command = (intent_to_command(intent) or "").strip()
    if not command:
        return jsonify(alexa_response("Sorry, I didn't catch that.", end_session=False, reprompt="What should I do?"))
    session = body.get("session", {})
    user_id = (body.get("context", {}).get("System", {}).get("user", {}).get("userId")
               or session.get("user", {}).get("userId") or session.get("sessionId"))
    sess = get_session(user_id)
    late = take_late_answer(sess)
    chat = name in CHAT_INTENTS or name in ("AMAZON.YesIntent", "AMAZON.NoIntent")
    print(f"[alexa] {name}: {command!r}{'  (chat - AI answers, no browser)' if chat else ''}")
    reply = handle_with_deadline(command, ALEXA_DEADLINE, sess, chat)
    if late:
        reply = f"About your last question: {late} {reply}"
    # Keep listening (chatbot style) after questions, and in conversation mode ("Alexa, open
    # SayTab" makes later requests non-new). One-shot browser commands end right away.
    if (name in CHAT_INTENTS or name in ("AMAZON.YesIntent", "AMAZON.NoIntent")
            or not session.get("new", True) or (sess and sess.get("pending"))):
        return jsonify(alexa_response(reply, end_session=False, reprompt="I'm still here. Anything else?"))
    return jsonify(alexa_response(reply))


# ---------------- local testing ----------------

@app.post("/command")
def command():
    if request.remote_addr not in ("127.0.0.1", "::1"):
        abort(403)
    text = request.get_data(as_text=True).strip() or (request.get_json(silent=True) or {}).get("command", "")
    return jsonify({"reply": handle_command(text)})


@app.get("/health")
def health():
    return jsonify({"ok": True})


if __name__ == "__main__":
    print("=" * 64)
    print(" SayTab is running")
    print(f"   Local test:      curl -X POST http://127.0.0.1:{PORT}/command -d \"play lofi beats\"")
    print(f"   Alexa endpoint:  https://<your-tunnel-host>/alexa/{SECRET}")
    print(f"   AI:              {brain.describe()}")
    print(f"   AI key check:    {brain.selftest()}")
    print(f"   Skill ID check:  {'ON' if SKILL_ID else 'OFF - set ALEXA_SKILL_ID in .env'}")
    print("=" * 64)
    # Warm up Chrome so the first command is fast.
    browser.run(lambda b: b.tabs())
    app.run(host="127.0.0.1", port=PORT, threaded=True)
