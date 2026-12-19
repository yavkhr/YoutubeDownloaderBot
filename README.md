# YouTube audio bot

Telegram bot that converts YouTube video links to 48 kbps MP3 files named after the video. Works in private chats for any user and supports watch, Shorts and `youtu.be` links

## Run

Requires Python 3.13, Node.js, FFmpeg and FFprobe on PATH

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .envexample .env
```

Set `tgb` in `.env`, then run `start.bat`. Send `/start` and a YouTube link to the bot. MP3 files over 50 MB are rejected

## Implementation

- `TelegramAudioBot` handles private messages and sends audio using long polling
- `AudioDownloader` validates links and calls yt-dlp to download and convert audio with FFmpeg
- Temporary files are removed after each request
- Python dependencies are `python-telegram-bot` and `yt-dlp`, listed in `requirements.txt`

Run tests with `& .\.venv\Scripts\python.exe -B -m unittest -v`

