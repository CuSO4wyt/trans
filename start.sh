#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python=.venv/bin/python
if [[ ! -x "$python" ]]; then
    echo "请先运行 ./setup.sh。" >&2
    exit 1
fi
echo "a) 手动录音   b) 定时录音   c) 列出设备   d) 图形界面   e) 仅本地转录录音"
read -r -p "请选择 [a-e] " choice
case "$choice" in
    a|A) exec "$python" realtime_translate.py -o output ;;
    b|B) read -r -p "录音时长（秒） " seconds
         exec "$python" realtime_translate.py -d "$seconds" -o output ;;
    c|C) exec "$python" realtime_translate.py --list-devices ;;
    d|D) exec "$python" gui.py ;;
    e|E) exec "$python" realtime_translate.py --transcribe-only -o output ;;
    *) echo "请输入 a、b、c、d 或 e。" >&2; exit 1 ;;
esac
