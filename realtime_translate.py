"""Record from a microphone or loopback input, then process the recording."""

import argparse
import logging
import tempfile
import threading
from pathlib import Path

from trans.config import Config
from trans.pipeline import process
from trans.recording import input_devices, list_devices, record, recording_path


def show_devices():
    devices = list_devices()
    for title, field in (("输入", "max_input_channels"), ("输出", "max_output_channels")):
        print(f"{title}设备")
        for index, item in devices.items():
            if item[field]:
                print(f"  {index:>3}  {item['name']}")


def choose_input() -> int:
    devices = input_devices()
    if not devices:
        raise RuntimeError("未找到可用的音频输入设备。")
    for index, name in devices.items():
        print(f"  {index:>3}  {name}")
    selected = input("选择输入设备编号：").strip()
    if not selected.isdigit() or int(selected) not in devices:
        raise ValueError("请输入列表中的设备编号。")
    return int(selected)


def wait_for_stop(stop):
    try:
        input("录制中，按回车停止。\n")
    except EOFError:
        pass
    finally:
        stop.set()


def main():
    parser = argparse.ArgumentParser(description="从指定设备录音，停止后转录和翻译")
    parser.add_argument("--list-devices", action="store_true", help="列出输入和输出设备")
    parser.add_argument("--device", type=int, help="输入设备编号，默认交互选择")
    parser.add_argument("-d", "--duration", type=float, help="录制秒数，省略时按回车结束")
    parser.add_argument("-o", "--output", type=Path, default=Path.cwd(), help="输出目录")
    parser.add_argument("--config", type=Path, help="指定 .env 配置文件")
    parser.add_argument("--transcribe-only", action="store_true", help="仅在本机转录英文")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        if args.list_devices:
            show_devices()
            return
        config = Config.load(args.config)
        config.validate(args.transcribe_only)
        device = args.device if args.device is not None else choose_input()
        with tempfile.TemporaryDirectory() as tmp:
            stop = threading.Event()
            source = recording_path(Path(tmp))
            if args.duration is None:
                input("按回车开始录音。")
                threading.Thread(target=wait_for_stop, args=(stop,), daemon=True).start()
            else:
                print(f"将从设备 {device} 录制 {args.duration:g} 秒。")
            record(source, device, stop, args.duration)
            result = process(source, args.output, config, args.transcribe_only)
    except (KeyboardInterrupt, EOFError):
        parser.exit(130, "已取消。\n")
    except Exception as exc:
        parser.exit(1, f"处理失败：{exc}\n")
    for path in (result.english, result.chinese):
        if path:
            print(f"\n{path}\n{path.read_text(encoding='utf-8').strip()}")


if __name__ == "__main__":
    main()
