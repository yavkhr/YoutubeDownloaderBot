import asyncio
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from telegram.error import InvalidToken, TelegramError
from telegram.ext import Application, CommandHandler, MessageHandler, filters

max_audio_bytes = 50_000_000
logger = logging.getLogger(__name__)


class DownloadError(Exception):
    pass


class AudioDownloader:
    def video_url(self, text: str) -> str | None:
        try:
            link = urlsplit(text.strip())
        except ValueError:
            return None
        if link.scheme not in {"https", "http"}:
            return None

        host = link.netloc.lower()
        path = link.path.rstrip("/")
        if host == "youtu.be":
            ids = [path.removeprefix("/")]
        elif host in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
            if path == "/watch":
                ids = parse_qs(link.query, keep_blank_values=True).get("v", [])
            elif path.startswith("/shorts/"):
                ids = [path.removeprefix("/shorts/")]
            else:
                return None
        else:
            return None

        if len(ids) == 1 and re.fullmatch(r"[A-Za-z0-9_-]{11}", ids[0]):
            return f"https://www.youtube.com/watch?v={ids[0]}"
        return None


    def download_audio(self, url: str, folder: Path) -> tuple[Path, str]:
        command = [
            sys.executable, "-m", "yt_dlp",
            "--ignore-config", "--no-playlist", "--no-cache-dir",
            "--js-runtimes", "node", "--socket-timeout", "20",
            "-f", "bestaudio/best",
            "--extract-audio", "--audio-format", "mp3", "--audio-quality", "48K",
            "--print-to-file", "after_move:%(title)j", str(folder / "title.json"),
            "--output", str(folder / "audio.%(ext)s"),
            "--", url,
        ]
        env = os.environ.copy()
        env.pop("tgb", None)
        try:
            subprocess.run(
                command, env=env, check=True, timeout=600,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            )
            audio = folder / "audio.mp3"
            if audio.stat().st_size == 0:
                raise DownloadError
            title = json.loads((folder / "title.json").read_text(encoding="utf-8"))
            if not isinstance(title, str) or not title.strip():
                title = "YouTube audio"
        except subprocess.CalledProcessError as error:
            details = (error.stderr or b'').decode('utf-8', errors='replace')
            details = re.sub(r'https?://\S+', '[link]', details)
            logger.warning("Audio conversion failed: %s", details[-1500:].strip())
            raise DownloadError from error
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            logger.warning("Audio conversion failed (%s).", type(error).__name__)
            raise DownloadError from error
        return audio, title


class TelegramAudioBot:
    def __init__(self):
        self.downloader = AudioDownloader()

    async def start(self, update, context):
        await update.message.reply_text("Send me the link of Youtube video and i will send the audio!\n\nMade by @odept_tg")


    async def reply_with_audio(self, update, context):
        message = update.message
        url = self.downloader.video_url(message.text)
        if url is None:
            await message.reply_text("Please send me a YouTube video link")
            return

        await message.reply_text("Downloading...")
        with tempfile.TemporaryDirectory(prefix="youtube-audio-") as folder:
            try:
                audio, title = await asyncio.to_thread(self.downloader.download_audio, url, Path(folder))
            except DownloadError:
                await message.reply_text("I couldn't get audio from that video, please try another public video")
                return

            if audio.stat().st_size > max_audio_bytes:
                await message.reply_text("This MP3 is too large for Telegram, please try a shorter video")
                return

            try:
                filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', title).strip(' .')[:180] or 'YouTube audio'
                await message.reply_audio(audio, filename=f"{filename}.mp3", title=title, write_timeout=300)
            except TelegramError:
                await message.reply_text("I couldn't send the MP3, please try again")


    async def report_error(self, update, context):
        logger.warning("Telegram request failed (%s).", type(context.error).__name__)


    def build_app(self, token: str) -> Application:
        private_chat = filters.ChatType.PRIVATE
        application = Application.builder().token(token).build()
        application.add_handler(CommandHandler("start", self.start, filters=private_chat))
        application.add_handler(
            MessageHandler(private_chat & filters.TEXT & ~filters.COMMAND, self.reply_with_audio)
        )
        application.add_error_handler(self.report_error)
        return application


def load_settings(path: Path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name, separator, value = line.partition("=")
        name = name.strip()
        if separator and name == "tgb":
            os.environ.setdefault(name, value.strip())


def main():
    load_settings(Path(__file__).resolve().parent / ".env")
    token = os.environ.get("tgb", "").strip()


    missing = [name for name in ("ffmpeg", "ffprobe", "node") if not shutil.which(name)]
    if missing:
        raise SystemExit(f"Add these commands to PATH: {', '.join(missing)}.")

    try:
        TelegramAudioBot().build_app(token).run_polling(allowed_updates=["message"])
    except InvalidToken:
        raise SystemExit("Telegram rejected the bot token. Check tgb.") from None
    except TelegramError as error:
        raise SystemExit(f"Could not start the bot ({type(error).__name__}).") from None


if __name__ == "__main__":
    main()
