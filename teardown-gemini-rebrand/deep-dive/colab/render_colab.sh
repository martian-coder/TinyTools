#!/usr/bin/env bash
# Render the full BYTEFLARE V12 deep-dive (teaser + film) on a Colab machine.
# Run from the deep-dive folder of a checkout:  bash colab/render_colab.sh [OUTDIR]
# Needs src1080/ (GPU-upscaled garage clips), src720/, assets/ from this branch.
# The film is split at item boundaries into parallel parts; each part re-renders the crossfade tail of the item
# before it, so the parts join with a plain concat.
set -euo pipefail
DD="$(cd "$(dirname "$0")/.." && pwd)"; cd "$DD"
OUT="${1:-/content/out}"; mkdir -p "$OUT"
CUTS=(${CUTS:-9 15 23 29 35 42 50})          # item indices where parts begin (60 items in all)
O="$OUT/deep-v4c.mp4"; T="$OUT/teaser.mp4"

# assets laid out the way build_v4.py expects (BF_ASSETS/clean, /hd, /wm-1080.png)
A="$OUT/assets"; mkdir -p "$A"
ln -sfn "$DD/src720" "$A/clean"; ln -sfn "$DD/assets/hd" "$A/hd"; cp -f "$DD/assets/wm-1080.png" "$A/"
export BF_ASSETS="$A" BF_FD="$DD/assets/fonts/inter/" BF_MONO="$DD/assets/fonts/jbm/JetBrainsMono-"
export BF_SRC1080="$DD/src1080" PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2
for f in N03_s N09 N11 N16_s N18; do test -s "$BF_SRC1080/$f.mp4" || { echo "missing src1080/$f.mp4"; exit 1; }; done

pip -q install opencv-python-headless pillow numpy soundfile >/dev/null 2>&1 || true
command -v ffmpeg >/dev/null || { apt-get -qq update && apt-get -qq install -y ffmpeg >/dev/null; }

t0=$(date +%s); pids=()
B=(); prev=0
for c in "${CUTS[@]}"; do B+=("$prev:$c"); prev=$c; done; B+=("$prev:")
for r in "${B[@]}"; do
  a=${r%%:*}; b=${r#*:}; args=()
  if [ "$a" != 0 ]; then args+=(--resume "$a"); fi      # --resume N writes .video.fromN.mp4
  if [ -n "$b" ]; then args+=(--stop "$b"); fi          # the first part (--stop only) writes .video.from0.mp4
  python3 build_v4.py "$O" "${args[@]}" > "$OUT/part_$a.log" 2>&1 & pids+=($!)
done
python3 build_v4.py "$O" --audio-only > "$OUT/audio.log" 2>&1 & pids+=($!)
python3 build_teaser.py "$T" > "$OUT/teaser.log" 2>&1 & pids+=($!)
fail=0; for p in "${pids[@]}"; do wait "$p" || fail=1; done
echo "render wall time $(( $(date +%s) - t0 )) s"; [ $fail = 0 ] || { echo "A PART FAILED"; tail -5 "$OUT"/*.log; exit 1; }

# film video: parts in order, sound: the film mix
L="$OUT/parts.txt"; : > "$L"
for r in "${B[@]}"; do echo "file '$O.video.from${r%%:*}.mp4'" >> "$L"; done
ffmpeg -v error -y -f concat -safe 0 -i "$L" -i "$O.mix.wav" -map 0:v -map 1:a -c:v copy -c:a pcm_s16le "$OUT/film.mkv"
echo film frames $(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 "$OUT/film.mkv")

# master: teaser then film (straight cut: the teaser ends on black, the film opens from black)
M="$OUT/byteflare-v12-deep-dive-v4c.mp4"
ffmpeg -v error -y -i "$T" -i "$OUT/film.mkv" -filter_complex \
  "[0:v]fps=24,format=yuv420p,setsar=1[v0];[1:v]fps=24,format=yuv420p,setsar=1[v1];[0:a]aresample=48000,aformat=channel_layouts=stereo[a0];[1:a]aresample=48000,aformat=channel_layouts=stereo[a1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]" \
  -map "[v]" -map "[a]" -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -c:a aac -b:a 256k -movflags +faststart "$M"
echo MASTER; ffmpeg -nostats -i "$M" -af ebur128=peak=true -f null - 2>&1 | grep -A20 Summary | grep -E "I:|Peak:"

# phone: 720p two-pass sized under 100 MB
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$M")
VB=$(python3 -c "print(int((95e6*8/$D - 165e3)/1000))")   # kbps that lands about 95 MB
P="$OUT/byteflare-v12-deep-dive-v4c-phone.mp4"
ffmpeg -v error -y -i "$M" -vf scale=1280:720:flags=lanczos -c:v libx264 -preset slow -b:v ${VB}k -pass 1 -passlogfile "$OUT/ph" -an -f null /dev/null
ffmpeg -v error -y -i "$M" -vf scale=1280:720:flags=lanczos -c:v libx264 -preset slow -b:v ${VB}k -pass 2 -passlogfile "$OUT/ph" \
  -af volume=-0.7dB -c:a aac -b:a 160k -movflags +faststart "$P"
ls -la "$M" "$P"
echo PHONE; ffmpeg -nostats -i "$P" -af ebur128=peak=true -f null - 2>&1 | grep -A20 Summary | grep -E "I:|Peak:"
echo "total wall time $(( $(date +%s) - t0 )) s"; echo ALLDONE
