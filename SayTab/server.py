"""SayTab: say it, and it happens in a tab.

Run:  python server.py
Alexa skill endpoint:  https://<your-tunnel-host>/alexa/<ENDPOINT_SECRET>
Local test:            curl -X POST localhost:5005/command -d "play lofi beats"
"""

from __future__ import annotations

import os
import secrets
import sys
import time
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


def run_actions(actions: list[tuple[str, dict]]) -> str:
    """Run the actions; the AI's say() line is what Alexa speaks unless something went wrong."""
    replies, spoken, problems = [], [], []
    for name, args in actions:
        if name == "say":
            spoken.append(args.get("text", "").strip())
            continue
        fn = {
            "play": lambda b, a: b.play(a["query"], a.get("site", "youtube")),
            "open_website": lambda b, a: b.open_url(a["target"]),
            "web_search": lambda b, a: b.web_search(a["query"]),
            "switch_tab": lambda b, a: b.switch_tab(int(a["index"])),
            "close_tab": lambda b, a: b.close_tab(int(a.get("index", -1))),
            "new_tab": lambda b, a: b.new_tab(),
            "media": lambda b, a: b.media(a["action"]),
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


def handle_command(command: str) -> str:
    t0 = time.time()
    tabs = browser.run(lambda b: b.tabs()).result(timeout=20)
    actions = brain.plan(command, tabs)
    print(f"[cmd] {command!r} -> {actions}  ({time.time() - t0:.1f}s to plan)")
    reply = run_actions(actions)
    print(f"[cmd] done in {time.time() - t0:.1f}s: {reply}")
    return reply


def handle_with_deadline(command: str, deadline: float) -> str:
    """Run the command in the background; answer Alexa in time either way."""
    fut = _pool.submit(handle_command, command)
    try:
        return fut.result(timeout=deadline)
    except FutureTimeout:
        return "On it, give me a second."
    except Exception as e:
        print(f"[cmd] error: {type(e).__name__}: {e}", file=sys.stderr)
        return "Sorry, something went wrong with the browser."


# ---------------- Alexa ----------------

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
    return {
        "AMAZON.PauseIntent": "pause",
        "AMAZON.ResumeIntent": "resume",
        "AMAZON.NextIntent": "next",
        "AMAZON.PreviousIntent": "previous",
        "AMAZON.StartOverIntent": "restart",
    }.get(name)


def alexa_response(text: str, end_session: bool = True, reprompt: str | None = None) -> dict:
    resp: dict = {
        "outputSpeech": {"type": "PlainText", "text": text},
        "shouldEndSession": end_session,
    }
    if reprompt and not end_session:
        resp["reprompt"] = {"outputSpeech": {"type": "PlainText", "text": reprompt}}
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
        return jsonify(alexa_response("Browser ready. What should I do? Say stop when you're done.", end_session=False,
                                      reprompt="Say something like, play lo-fi beats, or open Gmail."))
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
        return jsonify(alexa_response("Sorry, I didn't get that. Try, play, open, or switch to.", end_session=False,
                                      reprompt="What should I do?"))

    command = (intent_to_command(intent) or "").strip()
    if not command:
        return jsonify(alexa_response("Sorry, I didn't catch that.", end_session=False, reprompt="What should I do?"))
    reply = handle_with_deadline(command, ALEXA_DEADLINE)
    # Conversation mode: after "Alexa, open my browser" the session is no longer new, so keep
    # listening for the next command (no need to say "ask my browser" again). One-shot
    # requests ("Alexa, ask my browser to ...") end right away.
    if not body.get("session", {}).get("new", True):
        return jsonify(alexa_response(reply, end_session=False, reprompt="Anything else?"))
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
