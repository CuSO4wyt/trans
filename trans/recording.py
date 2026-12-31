"""Capture a selected PortAudio input as a temporary PCM WAV file."""

import math
import threading
import wave
from datetime import datetime
from pathlib import Path


def list_devices() -> dict[int, dict]:
    import sounddevice as sd

    return dict(enumerate(sd.query_devices()))


def input_devices() -> dict[int, str]:
    return {i: d["name"] for i, d in list_devices().items() if d["max_input_channels"]}


def recording_path(directory: Path) -> Path:
    return directory / datetime.now().strftime("recording_%Y%m%d_%H%M%S.wav")


def record(path: Path, device: int, stop: threading.Event, duration: float | None = None):
    """Read in short blocks so long recordings do not accumulate in RAM."""
    import sounddevice as sd

    if duration is not None and (not math.isfinite(duration) or duration <= 0):
        raise ValueError("录制时长必须大于 0 秒。")
    info = list_devices().get(device)
    if not info or not info["max_input_channels"]:
        raise ValueError(f"没有编号为 {device} 的输入设备，请先查看 --list-devices。")

    channels = min(2, info["max_input_channels"])
    rate = round(info["default_samplerate"])
    frames = max(1, round(duration * rate)) if duration is not None else None
    block = rate // 10
    with wave.open(str(path), "wb") as audio:
        audio.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        with sd.RawInputStream(
            device=device, samplerate=rate, channels=channels, dtype="int16"
        ) as stream:
            while not stop.is_set() and frames != 0:
                count = min(block, frames) if frames is not None else block
                data, overflow = stream.read(count)
                if overflow:
                    raise RuntimeError("录音出现丢帧，请关闭占用资源的程序后重试。")
                audio.writeframesraw(bytes(data))
                if frames is not None:
                    frames -= count
        if not audio.getnframes():
            raise ValueError("没有录到音频。")
