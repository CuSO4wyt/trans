"""Transcribe an English audio or video file and optionally translate it."""

import argparse
import logging
from pathlib import Path

from trans.config import Config
from trans.pipeline import process


def main():
    parser = argparse.ArgumentParser(description="转录英文音视频并翻译成中文")
    parser.add_argument("media", type=Path, help="音频或视频文件")
    parser.add_argument("-o", "--output", type=Path, help="输出目录，默认与输入文件相同")
    parser.add_argument("--config", type=Path, help="指定 .env 配置文件")
    parser.add_argument("--transcribe-only", action="store_true", help="仅在本机转录英文")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        result = process(
            args.media,
            args.output or args.media.parent,
            Config.load(args.config),
            args.transcribe_only,
        )
    except KeyboardInterrupt:
        parser.exit(130, "已取消。\n")
    except Exception as exc:
        parser.exit(1, f"处理失败：{exc}\n")
    print(f"英文稿  {result.english}")
    if result.chinese:
        print(f"中文稿  {result.chinese}")


if __name__ == "__main__":
    main()
