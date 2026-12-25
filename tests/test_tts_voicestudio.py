import io
import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import tts_voicestudio as vs


class FakeResponse:
    def __init__(self, payload: bytes):
        self._payload = payload

    def read(self):
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TtsVoiceStudioTests(unittest.TestCase):
    def test_uses_cli_by_default_and_encodes_wav_to_opus(self):
        with tempfile.TemporaryDirectory() as td:
            script = os.path.join(td, "script.txt")
            out = os.path.join(td, "voice.ogg")
            with open(script, "w", encoding="utf-8") as f:
                f.write("Good morning, Amin!")

            calls = []

            def fake_run(cmd, **kwargs):
                calls.append(cmd)
                if cmd[0] == "/fake/voicestudio":
                    wav_path = cmd[cmd.index("--output") + 1]
                    with open(wav_path, "wb") as f:
                        f.write(b"RIFFfakewav")
                    return SimpleNamespace(returncode=0, stdout="", stderr="")
                return SimpleNamespace(returncode=0)

            with patch.object(vs, "find_cli", return_value="/fake/voicestudio"), \
                 patch.object(vs, "NUM_STEP", ""), \
                 patch.object(vs, "VOICE", "Farah"), \
                 patch.object(vs, "ENGINE", "omnivoice"), \
                 patch.object(vs, "SPEED", 1.08), \
                 patch.object(vs, "INSTRUCT", ""), \
                 patch.object(vs.subprocess, "run", side_effect=fake_run):
                vs.main(script, out)

            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[0], [
                "/fake/voicestudio", "speak",
                "--text-file", script,
                "--voice", "Farah",
                "--engine", "omnivoice",
                "--language", "en",
                "--speed", "1.08",
                "--output", out + ".wav",
            ])
            self.assertEqual(calls[1][0], vs.FFMPEG)
            self.assertIn(out + ".wav", calls[1])
            self.assertFalse(os.path.exists(out + ".wav"))

    def test_http_fallback_uses_wav_and_omits_num_step_unless_set(self):
        with tempfile.TemporaryDirectory() as td:
            script = os.path.join(td, "script.txt")
            out = os.path.join(td, "voice.ogg")
            with open(script, "w", encoding="utf-8") as f:
                f.write("Hello world.")

            captured = {}

            def fake_urlopen(req, timeout=None):
                captured["body"] = json.loads(req.data.decode("utf-8"))
                return FakeResponse(b"RIFFfakewav")

            with patch.object(vs, "find_cli", return_value=None), \
                 patch.object(vs, "resolve_voice", return_value="3c0804c7"), \
                 patch.object(vs, "NUM_STEP", ""), \
                 patch.object(vs.urllib.request, "urlopen", side_effect=fake_urlopen), \
                 patch.object(vs.subprocess, "run", return_value=SimpleNamespace(returncode=0)):
                vs.main(script, out)

            self.assertEqual(captured["body"]["response_format"], "wav")
            self.assertNotIn("num_step", captured["body"])

    def test_explicit_num_step_uses_http_and_forwards_int(self):
        with tempfile.TemporaryDirectory() as td:
            script = os.path.join(td, "script.txt")
            out = os.path.join(td, "voice.ogg")
            with open(script, "w", encoding="utf-8") as f:
                f.write("Hello world.")

            captured = {}

            def fake_urlopen(req, timeout=None):
                captured["body"] = json.loads(req.data.decode("utf-8"))
                return FakeResponse(b"RIFFfakewav")

            with patch.object(vs, "find_cli", return_value="/fake/voicestudio"), \
                 patch.object(vs, "resolve_voice", return_value="3c0804c7"), \
                 patch.object(vs, "NUM_STEP", "32"), \
                 patch.object(vs.urllib.request, "urlopen", side_effect=fake_urlopen), \
                 patch.object(vs.subprocess, "run", return_value=SimpleNamespace(returncode=0)):
                vs.main(script, out)

            self.assertEqual(captured["body"]["num_step"], 32)
            self.assertEqual(captured["body"]["response_format"], "wav")


if __name__ == "__main__":
    unittest.main()
