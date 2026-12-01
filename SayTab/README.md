# 🗣️ SayTab

> **Say it, and it happens in a tab.** "Alexa, ask my browser to play Kesariya" — and your PC's Chrome starts playing it.

Voice-control Chrome on your PC through any Echo device. Alexa turns your speech into text,
a tiny server on your PC asks Claude what you meant, then drives a real Chrome window.

```
"Alexa, ask my browser to play Believer on Spotify"
      │
Alexa custom skill ──HTTPS──► Cloudflare tunnel ──► server.py on your PC
                                                      ├─ Claude: sentence → actions
                                                      └─ Playwright → your Chrome window
```

## What you can say

| Say | Does |
|---|---|
| "Alexa, ask my browser to **play** shape of you" | Searches YouTube, plays the top video |
| "…to **play** believer **on Spotify**" / "…on YouTube Music" | Same, on those sites (sign in once) |
| "Alexa, tell my browser to **pause**" / **resume** / **next** / **previous** | Controls whatever is playing |
| "…**volume up**", "…**mute**", "…**full screen**", "…**skip ahead**" | Media controls |
| "…to **open** Gmail" / "…open github dot com" | Switches to the tab if it's open, otherwise opens it |
| "…to **switch to** YouTube" | Brings that tab to the front |
| "…to **close** this tab" / "…close YouTube" | Closes a tab |
| "…to **search for** flights to Goa" | Google search in a new tab |
| "…to **go back**", "…**scroll down**", "…**reload**", "…**new tab**" | Page navigation |
| "…**PC volume up**" / "…**PC volume down**" / "…**set the volume to 30**" / "…**mute the PC**" | PC master volume (say "PC" — plain "volume up" changes the Echo's own volume) |
| "…**next track**", "…**PC play pause**" | Media keys: also control the Spotify app, VLC, etc. |
| "…**which tabs are open**?", "…**close all YouTube tabs**", "…**close the other tabs**" | Tab overview and bulk closing |
| "…**open the Notepad app**", "…open Calculator / Spotify / Settings / Bluetooth" | Opens desktop apps (Start-menu apps and Windows settings) |
| "…**lock the computer**", "…**show the desktop**" | Windows |
| "Alexa, **open my browser**" → then just say commands, one after another | Conversation mode (say "stop" to end) |
| "Alexa, ask my browser **what**/**who**/**why**/**how** …", "…**tell me about** black holes" | Chat: a short spoken answer from the AI, then follow-ups ("and how old is he?") |

With an Anthropic API key (Claude) or a Google AI Studio key (Gemini), the AI understands free-form requests
("put on some lo-fi and close Gmail") and fixes speech-to-text misspellings. Without a key, a rule-based parser
handles the phrases above. If both keys are set, Claude is used.

## Setup (≈15 minutes, Windows)

You need: Python 3, Google Chrome, an Echo on the same Amazon account as your developer account.

### 1. Start the PC side

```powershell
cd TinyTools\SayTab
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

The script:
- creates a Python environment and installs packages,
- asks once for an Anthropic or Gemini API key (detected automatically, saved in `SayTab\.env`, which is git-ignored),
- installs and starts a free **Cloudflare quick tunnel** (no account needed),
- prints your **Alexa endpoint URL** and copies it to the clipboard,
- starts the server, which opens a Chrome window with its own profile.

**Sign in to YouTube / Spotify in that Chrome window once** — it remembers you.
(Chrome only allows remote control on a separate profile, so this window is separate from your normal Chrome.)

### 2. Create the Alexa skill (one time)

1. Go to <https://developer.amazon.com/alexa/console/ask> → **Create Skill**.
2. Name: `My Browser` · Type: **Other → Custom** · Hosting: **Provision your own** · Template: **Start from scratch**.
3. Left menu **Interaction Model → JSON Editor** → paste everything from [`skill/interaction-model.json`](./skill/interaction-model.json) → **Save** → **Build skill**.
4. Left menu **Endpoint** → **HTTPS** → Default Region: paste the URL from step 1 →
   SSL type: **"My development endpoint is a sub-domain of a domain that has a wildcard certificate from a certificate authority"** → **Save**.
5. Copy the **Skill ID** shown on the Endpoint page (`amzn1.ask.skill.…`) into `SayTab\.env` as `ALEXA_SKILL_ID=…`
   and restart `start.ps1`. Then only your skill can send commands.
6. **Test** tab → set "Skill testing is enabled in" to **Development**. Type `ask my browser to play lofi beats` to try it.
   It now also works on every Echo signed in to your account.

### Automatic endpoint (optional, once)

The tunnel address changes on every start. Let `start.ps1` update the skill for you:

1. Open <https://developer.amazon.com/loginwithamazon/console/site/lwa/overview.html> → **Create a New Security Profile**
   (name `SayTab`, any description, privacy URL `https://example.com/privacy`) → **Save**.
2. On that profile: **Web Settings** → **Edit** → **Allowed Return URLs**: `http://127.0.0.1:9090/cb` → **Save**.
3. In PowerShell, in the `SayTab` folder: `.venv\Scripts\python.exe alexa_api.py login`
   and paste the profile's **Client ID** and **Client Secret** when asked. Your browser opens Amazon's consent
   page; click **Allow**. A refresh token is saved in `.env` (git-ignored).

From then on `start.ps1` prints "Alexa endpoint updated automatically." and there is nothing to paste.

### 3. Talk to it

> "Alexa, ask my browser to play Tum Hi Ho"

## Good to know

- **Why not Bluetooth?** Bluetooth only carries sound from the PC *to* the Echo. Voice commands always go through Amazon's cloud, so the skill reaches your PC through the tunnel.
- **"ask my browser to…"**: custom skills need their name in the sentence. "Alexa, play X" alone goes to Amazon Music.
- **The tunnel URL changes each time you run `start.ps1`.** You'll need to paste it into the Endpoint page again. To keep one address, use a free ngrok static domain (`ngrok http --url=<your-domain> 5005`) or a named Cloudflare tunnel on your own domain, and paste that once.
- **Response time:** Alexa waits about 8 seconds. Commands that finish in time are confirmed out loud ("Playing …"). Slower ones get "On it." and keep running.
- **Speed vs. smarts:** set `CLAUDE_MODEL=claude-haiku-5-5` in `.env` for faster, cheaper answers. Simple controls (pause, mute, volume, scroll…) skip Claude completely.
- **Low on space on C:?** Put the downloads elsewhere: in `.env` set `CLOUDFLARED_DIR=D:\projects\SayTab`
  (cloudflared, ~55 MB) and `CHROME_PROFILE_DIR=D:\projects\SayTab\chrome-profile` (the Chrome window's profile).
- **Security:** the endpoint path has a random secret, requests must carry your Skill ID and a fresh timestamp, and the `/command` test endpoint accepts only localhost.

## Test without Alexa

While the server runs:

```powershell
curl.exe -X POST http://127.0.0.1:5005/command -d "play kesariya"
```

## Files

| File | What |
|---|---|
| `server.py` | Flask server: Alexa endpoint, intent → sentence, 8-second deadline handling |
| `brain.py` | Claude or Gemini tool call (sentence + open tabs → actions) and the no-key fallback parser |
| `browser.py` | Chrome control over DevTools (play, media keys, tabs, navigation) |
| `config.py` | `.env` loading/creation |
| `system_control.py` | Windows controls: master volume (pycaw), media keys, apps, lock screen, show desktop |
| `alexa_api.py` | One-time Amazon sign-in and automatic endpoint update (Alexa Skill Management API) |
| `skill/interaction-model.json` | Paste into the Alexa console |
| `start.ps1` | One-command Windows launcher with the tunnel |
