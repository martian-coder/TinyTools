# TinyTools: notes for Claude

## Video upload checklist (BYTEFLARE channel)

Run this check on every video before it's handed over for upload, and list the result for each item in the final message.

Most videos are generated from the owner's own AI accounts (Gemini/Veo and similar). The owner holds the footage, so it is fine to remove the generator's visible watermark and rebrand it with BYTEFLARE.

1. **AI disclosure.** If any footage is AI-generated, remind the owner to turn on YouTube's "altered or synthetic content" setting when uploading. Generators embed an invisible marker (for example Google's SynthID) that survives removing the visible watermark and re-encoding. An animated or explainer video gets only a small label and loses no reach. Skip this item only for videos made entirely in our own code (three.js renders, numpy-synthesised sound).
2. **Generator watermark.** The visible generator mark (for example the Gemini sparkle in the bottom-right corner) is fully removed, with no smudge where it was. See `teardown-gemini-rebrand/rebrand.py`.
3. **BYTEFLARE branding.** Follow `teardown-gemini-rebrand/BRAND.md` (names, colours, type, car livery, card layout). The red BYTEFLARE watermark sits top right (Inter ExtraBold, RGB 227,23,44, about 88% opacity). On vertical Shorts it stays clear of the Shorts UI. Any car or product gets our own BYTEFLARE livery. AI pseudo-logos are painted out, and real team, sponsor or brand logos are never used. Thumbnails get the same generator-mark removal (`unspark_still.py`).
4. **Music and voices.** Every sound is ours or the owner's: code-synthesised, generated on the owner's account, or the owner's uploads. Never use real commentator voices, broadcast audio or copyrighted tracks. If a track's origin is unknown, ask before using it.
5. **Sound level.** Not harsh on the ears: about −14 to −16 LUFS, true peak −1 dBTP or lower.
6. **Verify and deliver.** Run a verify sub-agent on the finished file, commit and push it (GitHub's limit is 100 MB per file), send it with SendUserFile, and give the GitHub raw link for phone viewing. When the owner's PC (DESKTOP-SLP6CK8) is attached, also save a copy into `D:\claude - assests\Videos` in the project's subfolder (e.g. `Byteflare V12\byteflare full video`), by having the PC download it from GitHub with `curl.exe -L`. Full-quality files over 100 MB go up as a GitHub release asset and are downloaded the same way.

## PC permissions (desktop-slp6ck8)
The owner keeps an allow-list in `D:\claude - assests\Videos\.claude\settings.local.json` so routine commands run without prompts:
- **Allowed:** colab, ffmpeg/ffprobe, tar, curl.exe, git pull/status/log/add/commit, push to the working branch, Get-ChildItem, Start-Sleep, and Read/Write/Edit.
- **Still ask:** Remove-Item, rm, force-push and git reset.
- **Command style:** write PC commands to match: start each one with the allowed program (plain `colab ...`, since PYTHONIOENCODING and PATH are set as user environment variables), one simple step per command.
- **New projects:** propose the commands the project will repeat up front so the owner can add them once. Anything new or risky still needs the owner's approval.
