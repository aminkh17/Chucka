#!/usr/bin/env python3
"""Generate the podcast voice note with local VoiceStudio (OmniVoice engine).

Prefers the VoiceStudio 0.5.8+ CLI (`voicestudio speak`), which starts the app
headlessly in the background when needed (no GUI window, auto-quits after 10 min
idle) and writes lossless WAV for ffmpeg to encode to Ogg/Opus. Falls back to the
HTTP API (http://127.0.0.1:3900/v1/audio/speech) if the CLI is unavailable or
PODCAST_VS_NUM_STEP is explicitly set.

OmniVoice only understands these non-verbal tokens:

  [laughter] [sigh] [confirmation-en] [question-en] [question-ah] [question-oh]
  [question-ei] [question-yi] [surprise-ah] [surprise-oh] [surprise-wa]
  [surprise-yo] [dissatisfaction-hnn]

Emotion labels such as [excited] or [happy] are NOT supported — they would be
spoken aloud. generate_podcast_script.py writes a tagged version of the script
that uses only the supported tokens.

The voice is given by profile name ("Amin1", "Farah", ...) or profile id.
Energy knobs:
  PODCAST_VS_SPEED     speaking rate, default 1.08 — Farah's picked morning pace
  PODCAST_VS_INSTRUCT  voice-design style, e.g. "young adult, high pitch"
                       (only sent when set; combine with a clone at your own ear)
  PODCAST_VS_NUM_STEP  optional sampling steps (forces HTTP API; omit for default
                       best quality or engines like omnivoice-gguf)
"""
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("VOICESTUDIO_URL", "http://127.0.0.1:3900")
VOICE = os.environ.get("PODCAST_VS_VOICE", "Farah")
SPEED = float(os.environ.get("PODCAST_VS_SPEED", "1.08"))
INSTRUCT = os.environ.get("PODCAST_VS_INSTRUCT", "").strip()
ENGINE = os.environ.get("PODCAST_VS_ENGINE", "omnivoice")
NUM_STEP = os.environ.get("PODCAST_VS_NUM_STEP", "").strip()
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"


def find_cli():
    """Locate the VoiceStudio CLI binary (works under launchd's minimal PATH)."""
    for candidate in (
        os.environ.get("VOICESTUDIO_BIN", "").strip(),
        shutil.which("voicestudio") or "",
        os.path.expanduser("~/.local/bin/voicestudio"),
        "/Applications/VoiceStudio.app/Contents/Resources/cli/voicestudio",
    ):
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def resolve_voice(name_or_id):
    """Accept a profile name ("Farah") or a raw id; return the profile id."""
    try:
        with urllib.request.urlopen(BASE + "/v1/audio/voices", timeout=10) as r:
            voices = json.load(r).get("voices", [])
    except Exception:
        return name_or_id  # let the speech endpoint decide (or fail with its own error)
    key = name_or_id.strip().lower()
    for v in voices:
        if key in (str(v.get("voice_id", "")).lower(), str(v.get("name", "")).lower()):
            return v["voice_id"]
    profiles = ", ".join(sorted(v["name"] for v in voices if v.get("type") == "profile"))
    sys.exit(f"no VoiceStudio voice matches {name_or_id!r} — available: {profiles}")


def synthesize_cli(cli, text_file, wav_file):
    cmd = [
        cli, "speak",
        "--text-file", text_file,
        "--voice", VOICE,
        "--engine", ENGINE,
        "--language", "en",
        "--speed", str(SPEED),
        "--output", wav_file,
    ]
    if INSTRUCT:
        cmd.extend(["--instruct", INSTRUCT])
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=420)
    except subprocess.TimeoutExpired:
        sys.exit("VoiceStudio CLI timed out after 420s")
    if res.returncode != 0:
        detail = (res.stderr or res.stdout or "").strip()[:300]
        sys.exit(f"VoiceStudio CLI failed (exit {res.returncode}): {detail}")


def synthesize_http(text, wav_file):
    body = {
        "input": text,
        "voice": resolve_voice(VOICE),
        "model": ENGINE,
        "response_format": "wav",
        "language": "en",
        "denoise": True,
        "speed": SPEED,
    }
    if NUM_STEP:
        body["num_step"] = int(NUM_STEP)
    if INSTRUCT:
        body["instruct"] = INSTRUCT
    req = urllib.request.Request(
        BASE + "/v1/audio/speech",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=420) as r:
            wav = r.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"VoiceStudio HTTP {e.code}: {e.read()[:300]}")
    except Exception as e:
        sys.exit(f"VoiceStudio unreachable: {e}")
    with open(wav_file, "wb") as f:
        f.write(wav)


def main(text_file, out_file):
    with open(text_file, encoding="utf-8") as f:
        text = f.read().strip()
    if not text:
        sys.exit(f"script is empty: {text_file}")

    tmp = out_file + ".wav"
    try:
        cli = None if NUM_STEP else find_cli()
        if cli:
            synthesize_cli(cli, text_file, tmp)
        else:
            synthesize_http(text, tmp)
        # WhatsApp voice notes must be Ogg/Opus, mono; loudness-normalised so playback is even.
        subprocess.run(
            [FFMPEG, "-y", "-loglevel", "error", "-i", tmp, "-ac", "1", "-ar", "48000",
             "-c:a", "libopus", "-b:a", "32k", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", out_file],
            check=True,
        )
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    print(out_file)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
