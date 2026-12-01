"""Point the Alexa skill at the current tunnel URL automatically (no copy-paste).

Uses the Alexa Skill Management API (SMAPI) with a Login with Amazon (LWA) token.

One-time setup:
    python alexa_api.py login
        -> asks for the Security Profile's Client ID / Client Secret (see README),
           opens Amazon's consent page in your browser, saves a refresh token in .env.

Then start.ps1 runs this on every start:
    python alexa_api.py update-endpoint https://<tunnel>/alexa/<secret>

Standard library only.
"""

from __future__ import annotations

import getpass
import http.server
import json
import os
import secrets
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

from config import load_env, set_value

AUTH_URL = "https://www.amazon.com/ap/oa"
TOKEN_URL = "https://api.amazon.com/auth/o2/token"
SMAPI = "https://api.amazonalexa.com"
SCOPE = "alexa::ask:skills:readwrite"
REDIRECT_HOST, REDIRECT_PORT = "127.0.0.1", 9090
REDIRECT_URI = f"http://{REDIRECT_HOST}:{REDIRECT_PORT}/cb"


class SmapiError(RuntimeError):
    pass


def _post_form(url: str, fields: dict) -> dict:
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SmapiError(f"token request failed: HTTP {e.code} {e.read().decode('utf-8', 'replace')[:300]}") from None


def _smapi(method: str, path: str, token: str, body: dict | None = None, headers: dict | None = None):
    req = urllib.request.Request(
        SMAPI + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "Accept": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
            return r.status, dict(r.headers), (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        err = SmapiError(f"{method} {path}: HTTP {e.code} {e.read().decode('utf-8', 'replace')[:400]}")
        err.code = e.code
        raise err from None


def _creds() -> tuple[str, str]:
    load_env()
    cid, csec = os.environ.get("LWA_CLIENT_ID", ""), os.environ.get("LWA_CLIENT_SECRET", "")
    if not cid or not csec:
        raise SmapiError("LWA_CLIENT_ID / LWA_CLIENT_SECRET are not set. Run: python alexa_api.py login")
    return cid, csec


def access_token() -> str:
    cid, csec = _creds()
    refresh = os.environ.get("LWA_REFRESH_TOKEN", "")
    if not refresh:
        raise SmapiError("Not signed in yet. Run: python alexa_api.py login")
    tok = _post_form(TOKEN_URL, {"grant_type": "refresh_token", "refresh_token": refresh,
                                 "client_id": cid, "client_secret": csec})
    return tok["access_token"]


# ---------------- one-time login ----------------

def login() -> None:
    load_env()
    cid = os.environ.get("LWA_CLIENT_ID") or input("Security Profile Client ID: ").strip()
    csec = os.environ.get("LWA_CLIENT_SECRET") or getpass.getpass("Security Profile Client Secret (hidden): ").strip()
    set_value("LWA_CLIENT_ID", cid)
    set_value("LWA_CLIENT_SECRET", csec)

    state = secrets.token_urlsafe(16)
    result: dict = {}
    done = threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if urllib.parse.urlparse(self.path).path != "/cb":
                self.send_response(404); self.end_headers(); return
            if q.get("state", [""])[0] != state:
                result["error"] = "state mismatch"
            elif "code" in q:
                result["code"] = q["code"][0]
            else:
                result["error"] = q.get("error_description", q.get("error", ["no code"]))[0]
            ok = "code" in result
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            msg = "SayTab is connected to your Alexa skill. You can close this tab." if ok else \
                f"Sign-in failed: {result.get('error')}"
            self.wfile.write(f"<html><body style='font-family:sans-serif'><h2>{msg}</h2></body></html>".encode())
            done.set()

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer((REDIRECT_HOST, REDIRECT_PORT), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": cid, "scope": SCOPE, "response_type": "code",
        "redirect_uri": REDIRECT_URI, "state": state,
    })
    print("Opening Amazon's sign-in/consent page in your browser...")
    print(f"If it doesn't open, paste this into a browser:\n  {url}")
    webbrowser.open(url)
    if not done.wait(300):
        srv.shutdown()
        raise SmapiError("Timed out waiting for the browser sign-in (5 minutes).")
    srv.shutdown()
    if "code" not in result:
        raise SmapiError(f"Sign-in failed: {result.get('error')}")
    tok = _post_form(TOKEN_URL, {"grant_type": "authorization_code", "code": result["code"],
                                 "client_id": cid, "client_secret": csec, "redirect_uri": REDIRECT_URI})
    set_value("LWA_REFRESH_TOKEN", tok["refresh_token"])
    print("Saved. start.ps1 will now update the Alexa endpoint by itself.")


# ---------------- endpoint update ----------------

def update_endpoint(uri: str) -> None:
    load_env()
    skill = os.environ.get("ALEXA_SKILL_ID", "")
    if not skill:
        raise SmapiError("ALEXA_SKILL_ID is not set in .env")
    token = access_token()
    path = f"/v1/skills/{skill}/stages/development/manifest"
    for attempt in range(2):
        _, headers, body = _smapi("GET", path, token)
        etag = headers.get("ETag") or headers.get("Etag")
        custom = body.setdefault("manifest", {}).setdefault("apis", {}).setdefault("custom", {})
        # Keep the certificate type chosen in the console ("wildcard certificate" option).
        targets = [custom.setdefault("endpoint", {})] + [
            r.setdefault("endpoint", {}) for r in (custom.get("regions") or {}).values()]
        if all(t.get("uri") == uri for t in targets):
            print("Alexa endpoint already up to date.")
            return
        for t in targets:
            t["uri"] = uri
            t.setdefault("sslCertificateType", "Wildcard")
        try:
            _smapi("PUT", path, token, body, {"If-Match": etag} if etag else None)
            break
        except SmapiError as e:
            # 409/412: someone edited the skill meanwhile (stale ETag); 429/5xx: busy. Retry once.
            if attempt == 0 and getattr(e, "code", 0) in (409, 412, 429, 500, 503):
                time.sleep(2)
                continue
            raise
    # The update is asynchronous; wait briefly for it to finish.
    for _ in range(20):
        time.sleep(1.5)
        _, _, status = _smapi("GET", f"/v1/skills/{skill}/status?resource=manifest", token)
        state = (status.get("manifest", {}).get("lastUpdateRequest", {}) or {}).get("status")
        if state == "SUCCEEDED":
            print("Alexa endpoint updated automatically.")
            return
        if state == "FAILED":
            errs = status["manifest"]["lastUpdateRequest"].get("errors")
            raise SmapiError(f"Amazon rejected the endpoint update: {errs}")
    print("Alexa endpoint update sent (still processing on Amazon's side).")


def show() -> None:
    """Print the skill's endpoint settings exactly as Amazon stores them (for troubleshooting)."""
    load_env()
    skill = os.environ.get("ALEXA_SKILL_ID", "")
    token = access_token()
    _, headers, body = _smapi("GET", f"/v1/skills/{skill}/stages/development/manifest", token)
    custom = body.get("manifest", {}).get("apis", {}).get("custom", {})
    print(json.dumps({"apis.custom": custom, "manifestVersion": body.get("manifest", {}).get("manifestVersion"),
                      "etag": headers.get("ETag")}, indent=2))
    try:
        _, _, status = _smapi("GET", f"/v1/skills/{skill}/status?resource=manifest", token)
        print(json.dumps(status, indent=2)[:1500])
    except SmapiError as e:
        print(f"(status unavailable: {e})")


def main(argv: list[str]) -> int:
    try:
        if argv[:1] == ["show"]:
            show()
        elif argv[:1] == ["login"]:
            login()
        elif argv[:1] == ["update-endpoint"] and len(argv) == 2:
            update_endpoint(argv[1])
        else:
            print(__doc__)
            return 2
        return 0
    except SmapiError as e:
        print(f"[alexa] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
