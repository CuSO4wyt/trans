"""Shared processing for media files and temporary recordings."""

import logging
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from .config import Config

log = logging.getLogger(__name__)
EDIT = "给英文转录稿补充标点并修正明显语法错误。保留原意、数字和专有名词，只返回英文正文。"
TRANSLATE = "将英文转录稿译成自然流畅的简体中文。保留原意、数字和专有名词，只返回译文。"


@dataclass
class Result:
    transcript: str
    english: Path
    chinese: Path | None = None


def chunks(text: str, limit: int = 4000):
    """Prefer sentence boundaries, then whitespace, for long transcripts."""
    text = text.strip()
    while len(text) > limit:
        window = text[:limit]
        breaks = [m.end() for m in re.finditer(r"[.!?]\s+|\n+", window)]
        cut = breaks[-1] if breaks else window.rfind(" ")
        if cut <= 0:
            cut = limit
        yield text[:cut].strip()
        text = text[cut:].lstrip()
    if text:
        yield text


def transcribe(source: Path, model_name: str) -> str:
    if not source.is_file():
        raise FileNotFoundError(f"找不到媒体文件 {source}")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("未找到 ffmpeg，请安装后重试。")
    import whisper

    log.info("正在本机转录英文（Whisper %s）", model_name)
    model = whisper.load_model(model_name)
    # Whisper uses FFmpeg to decode the audio track directly, including video inputs.
    result = model.transcribe(str(source), language="en", fp16=False, verbose=None)
    text = result["text"].strip()
    if not text:
        raise ValueError("未检测到英文语音，请检查音轨或输入设备。")
    return text


def transform(client, model: str, instruction: str, text: str) -> str:
    parts = []
    for part in chunks(text):
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": instruction},
                {"role": "user", "content": part},
            ],
        )
        choice = response.choices[0]
        content = (choice.message.content or "").strip()
        if choice.finish_reason != "stop" or not content:
            raise ValueError("服务未返回完整文本")
        parts.append(content)
    return "\n\n".join(parts)


def process(source: Path, output: Path, config: Config, local_only: bool = False) -> Result:
    config.validate(local_only)
    output.mkdir(parents=True, exist_ok=True)
    raw = transcribe(source, config.whisper_model)
    stem = source.stem
    index = 1
    while any((output / f"{stem}_{lang}.txt").exists() for lang in ("english", "chinese")):
        index += 1
        stem = f"{source.stem}_{index}"

    result = Result(raw, output / f"{stem}_english.txt")
    result.english.write_text(raw + "\n", encoding="utf-8")
    if local_only:
        return result

    from openai import OpenAI

    log.info("已保存英文转录稿 %s", result.english)
    english = raw
    try:
        with OpenAI(api_key=config.api_key, base_url=config.base_url) as client:
            try:
                english = transform(client, config.model, EDIT, raw)
            except Exception as exc:
                log.warning("英文校对失败（%s），将直接翻译原转录稿。", type(exc).__name__)
            if english != raw:
                result.english.write_text(english + "\n", encoding="utf-8")
            log.info("正在翻译为中文")
            chinese = transform(client, config.model, TRANSLATE, english)
    except OSError:
        raise
    except Exception as exc:
        # Provider messages can include credentials or request data.
        status = getattr(exc, "status_code", None)
        reason = f"HTTP {status}" if status else type(exc).__name__
        raise RuntimeError(f"翻译失败（{reason}），英文稿已保存在 {result.english}") from None

    result.chinese = output / f"{stem}_chinese.txt"
    result.chinese.write_text(chinese + "\n", encoding="utf-8")
    return result
