# Trans

把英文音视频转成英文稿和简体中文译文。可以处理已有文件，也可以从麦克风或系统音频设备录音，停止录音后再转写。

- **只要英文稿**，用本机的 [Whisper](https://github.com/openai/whisper) 转录，无需 API 密钥。首次使用会下载所选模型。
- **需要中英双语稿**，先在本机转录，再把英文文本分段发给配置的服务进行校对和翻译。音视频文件留在本机，接口调用可能产生费用。

## 快速开始

需要 Python 3.10 或更高版本和 FFmpeg。以下命令适用于 macOS 或 Linux。

```bash
# macOS
brew install ffmpeg

# Ubuntu / Debian
sudo apt install ffmpeg libportaudio2 python3-venv python3-tk
```

```bash
git clone https://github.com/CuSO4wyt/trans.git
cd trans
./setup.sh
./start.sh
```

安装脚本在项目目录建立 `.venv`，首次安装时从 `.env.example` 生成 `.env`。如果系统默认的 Python 版本较低，首次安装时可指定 `PYTHON=python3.13 ./setup.sh`。

启动菜单中，选 `d` 打开图形界面，或选 `e` 直接录音并在本机转录。图形界面需要带 Tk 的 Python，输入设备和输出目录都可以在窗口中选择。

## 转录音频或视频

在项目目录激活虚拟环境，再将示例文件名换成你的文件路径。

```bash
source .venv/bin/activate
python main.py interview.mp4 --transcribe-only -o output
```

英文稿保存在 `output/interview_english.txt`。省略 `-o` 时，结果保存在输入文件旁边。FFmpeg 会直接读取音轨，也可以传入 MP3、WAV 或 M4A 文件。

## 启用校对和翻译

编辑项目根目录下的 `.env`，在 `OPENAI_API_KEY` 等号后填入密钥。

```dotenv
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
WHISPER_MODEL=base
```

若使用兼容 OpenAI Chat Completions 的服务，在同一文件中设置 `OPENAI_BASE_URL` 和相应的模型名。命令行支持用 `--config` 指定另一份配置文件，同名环境变量优先。图形界面中输入的密钥仅在本次运行生效。

```bash
python main.py interview.mp4 -o output
```

程序先保存英文稿，校对成功后将其更新为校对版，再生成 `interview_chinese.txt`。翻译失败时仍保留英文稿。若同名文件已存在，新文件会加上 `_2`、`_3` 等编号。

## 录音

```bash
python realtime_translate.py --list-devices
python realtime_translate.py --transcribe-only -o output
```

按提示选择输入设备，按回车开始，再按一次停止。定时录音会直接开始，例如下面的命令从设备 `2` 录制 30 秒并生成双语稿。请先换成本机的输入设备编号。

```bash
python realtime_translate.py --device 2 -d 30 -o output
```

录音结果以 `recording_日期_时间` 命名。录音音频只用于本次处理，任务结束后自动清理。如果需要保留原始录音，请先单独录制并用 `main.py` 处理文件。

### 在 macOS 上录制系统声音

若要一边听一边录制，可以使用 [BlackHole 2ch](https://github.com/ExistentialAudio/BlackHole)。

1. 在「音频 MIDI 设置」中创建多输出设备，勾选扬声器或耳机和 BlackHole 2ch。
2. 将系统声音输出切换到这个多输出设备。
3. 在 Trans 中选择 BlackHole 2ch 作为录音输入。若系统提示权限，请为运行程序的终端或应用允许麦克风访问。
4. 录制结束后，将系统声音输出切回原来的设备。

## 开发与测试

`trans/pipeline.py` 负责文件转录、校对、翻译和保存。`trans/recording.py` 负责设备选择与录音。文件、命令行录音和图形界面共用同一套处理流程。

```bash
python -m unittest discover -s tests -v
```

测试使用模拟音频输入和模拟接口响应，不会打开麦克风或调用付费服务。`.env`、`output/`、常见媒体文件和生成的文本默认由 Git 忽略。请将私人素材放在仓库之外。

本项目仅供学习和研究使用。
