"""Offline checks. No recording device, model download or API account required."""

import os
import tempfile
import unittest
import wave
from pathlib import Path
from threading import Event
from unittest.mock import MagicMock, patch

from trans.config import Config
from trans.pipeline import chunks, process, transform
from trans.recording import record


def completion(text, reason="stop"):
    response = MagicMock()
    response.choices[0].message.content = text
    response.choices[0].finish_reason = reason
    return response


class ProcessingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "clip.mp4"
        self.out = self.root / "out"

    def test_config_prefers_environment(self):
        path = self.root / "config.env"
        path.write_text("OPENAI_MODEL=file\nWHISPER_MODEL=small\n", encoding="utf-8")
        with patch.dict(os.environ, {"OPENAI_MODEL": "shell"}, clear=True):
            config = Config.load(path)
        self.assertEqual(config.model, "shell")
        self.assertEqual(config.whisper_model, "small")
        with self.assertRaises(ValueError):
            config.validate(local_only=False)

    def test_chunk_boundaries(self):
        self.assertEqual(list(chunks("One. Two three four.", 10)), ["One.", "Two three", "four."])
        self.assertEqual(list(chunks("123456789", 4)), ["1234", "5678", "9"])

    @patch("openai.OpenAI")
    @patch("trans.pipeline.transcribe", return_value="good morning")
    def test_offline_without_key(self, transcribe, client):
        result = process(self.source, self.out, Config(), local_only=True)
        self.assertEqual(result.english.read_text().strip(), "good morning")
        self.assertIsNone(result.chinese)
        client.assert_not_called()

    @patch("openai.OpenAI")
    @patch("trans.pipeline.transcribe", return_value="good morning")
    def test_translation_and_repeat(self, transcribe, client):
        service = client.return_value.__enter__.return_value
        call = service.chat.completions.create
        call.side_effect = [completion("Good morning."), completion("早上好。")]
        config = Config(api_key="dummy")
        result = process(self.source, self.out, config)
        self.assertEqual(call.call_args.kwargs["messages"][1]["content"], "Good morning.")
        self.assertEqual(result.english.read_text().strip(), "Good morning.")
        self.assertEqual(result.chinese.read_text().strip(), "早上好。")
        repeat = process(self.source, self.out, config, local_only=True)
        self.assertEqual(repeat.english.name, "clip_2_english.txt")
        self.assertEqual(result.english.read_text().strip(), "Good morning.")

    @patch("openai.OpenAI")
    @patch("trans.pipeline.transcribe", return_value="good morning")
    def test_translation_failure_leaves_only_english(self, transcribe, client):
        service = client.return_value.__enter__.return_value
        service.chat.completions.create.side_effect = [
            completion("Good morning."),
            RuntimeError("private details"),
        ]
        with self.assertRaisesRegex(RuntimeError, "翻译失败") as error:
            process(self.source, self.out, Config(api_key="dummy"))
        self.assertNotIn("private details", str(error.exception))
        self.assertEqual((self.out / "clip_english.txt").read_text().strip(), "Good morning.")
        self.assertFalse((self.out / "clip_chinese.txt").exists())

    def test_truncated_response_is_not_saved(self):
        client = MagicMock()
        client.chat.completions.create.return_value = completion("Partial", "length")
        with self.assertRaises(ValueError):
            transform(client, "example", "Translate", "Hello")

    @patch("sounddevice.RawInputStream")
    @patch("trans.recording.list_devices")
    def test_recording_uses_selected_device_and_exact_duration(self, devices, stream):
        devices.return_value = {4: {"max_input_channels": 1, "default_samplerate": 16000}}
        reader = stream.return_value.__enter__.return_value
        reader.read.side_effect = lambda frames: (bytes(frames * 2), False)
        target = self.root / "audio.wav"
        record(target, 4, Event(), duration=0.25)
        self.assertEqual(stream.call_args.kwargs["device"], 4)
        with wave.open(str(target), "rb") as wav:
            self.assertEqual(
                (wav.getnframes(), wav.getframerate(), wav.getnchannels()), (4000, 16000, 1)
            )

    @patch("sounddevice.RawInputStream")
    @patch("trans.recording.list_devices")
    def test_manual_stop_closes_device(self, devices, stream):
        devices.return_value = {5: {"max_input_channels": 2, "default_samplerate": 44100}}
        stop = Event()

        def read(frames):
            stop.set()
            return bytes(frames * 4), False

        stream.return_value.__enter__.return_value.read.side_effect = read
        record(self.root / "audio.wav", 5, stop)
        stream.return_value.__exit__.assert_called_once()


if __name__ == "__main__":
    unittest.main()
