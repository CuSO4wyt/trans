#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v ffmpeg >/dev/null; then
    echo "请先安装 FFmpeg，详见 README.md。" >&2
    exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
    python_bin="${PYTHON:-python3}"
    "$python_bin" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else "请指定 Python 3.10 或以上版本。")'
    "$python_bin" -m venv .venv
fi
.venv/bin/python -m pip install -r requirements.txt
if [[ ! -f .env ]]; then
    cp .env.example .env
    chmod 600 .env
fi
echo "依赖已安装。运行 ./start.sh 或在 .env 中配置翻译服务。"
