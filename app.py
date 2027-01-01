
import asyncio
import logging
import os
import sqlite3
import uuid
import subprocess
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from fastapi import FastAPI
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN", "")
BOT_USERNAME = os.getenv("BOT_USERNAME", "PictorysBot").lstrip("@")
MINIAPP_URL = os.getenv("MINIAPP_URL", "")
DB_PATH = os.getenv("DATABASE_PATH", "pictory.db")
DOWNLOAD_DIR = Path(os.getenv("DOWNLOAD_DIR", "downloads"))
DOWNLOAD_DIR.mkdir(exist_ok=True)

MAX_MB = int(os.getenv("MAX_DOWNLOAD_MB", "45"))
PORT = int(os.getenv("PORT", "8000"))

ADMIN_IDS = {
    int(x)
    for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().isdigit()
}

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("pictory")

api = FastAPI(title="Pictory API")


def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS songs(
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                artist TEXT DEFAULT '',
                file_id TEXT,
                file_path TEXT,
                source TEXT DEFAULT '',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)


def lang(context):
    return context.user_data.get("lang", "fa")


def tr(context, fa, en):
    return fa if lang(context) == "fa" else en


def main_keyboard(context):
    rows = [
        [
            InlineKeyboardButton(
                tr(context, "🎬 دانلود ویدئو", "🎬 Video downloader"),
                callback_data="video"
            )
        ],
        [
            InlineKeyboardButton(
                tr(context, "🎵 پیدا کردن آهنگ", "🎵 Find a song"),
                callback_data="music"
            ),
            InlineKeyboardButton(
                tr(context, "📚 آرشیو آهنگ", "📚 Music archive"),
                callback_data="archive"
            )
        ],
    ]

    if MINIAPP_URL.startswith("https://"):
        rows.append([
            InlineKeyboardButton(
                "🌐 Mini App",
                web_app=WebAppInfo(url=MINIAPP_URL)
            )
        ])
    else:
        rows.append([
            InlineKeyboardButton(
                "🌐 Mini App (setup required)",
                callback_data="miniapp"
            )
        ])

    rows.append([
        InlineKeyboardButton("فارسی 🇮🇷", callback_data="lang_fa"),
        InlineKeyboardButton("English 🇬🇧", callback_data="lang_en")
    ])

    return InlineKeyboardMarkup(rows)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    payload = context.args[0] if context.args else ""

    if payload.startswith("song_"):
        sid = payload[5:]

        with db() as con:
            song = con.execute(
                "SELECT * FROM songs WHERE id=?",
                (sid,)
            ).fetchone()

        if not song:
            await update.message.reply_text(
                "این آهنگ در آرشیو پیدا نشد. / Song not found."
            )

        elif song["file_id"]:
            await update.message.reply_audio(
                song["file_id"],
                caption=f'{song["title"]} — {song["artist"]}'
            )

        elif song["file_path"] and Path(song["file_path"]).exists():
            await update.message.reply_audio(
                song["file_path"],
                caption=f'{song["title"]} — {song["artist"]}'
            )

        else:
            await update.message.reply_text(
                "فایل این آهنگ فعلاً در دسترس نیست."
            )

        return

    await update.message.reply_text(
        "سلام! به Pictory خوش اومدی 🎧\n"
        "لینک ویدئو بفرست یا از منو استفاده کن.\n\n"
        "Welcome to Pictory! Send a video link or choose an option.",
        reply_markup=main_keyboard(context)
    )


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    if q.data.startswith("lang_"):
        context.user_data["lang"] = q.data[-2:]
        await q.edit_message_reply_markup(
            reply_markup=main_keyboard(context)
        )

    elif q.data == "video":
        context.user_data["awaiting"] = "video"
        await q.message.reply_text(
            tr(
                context,
                "لینک ویدئو رو بفرست. کیفیت پیش‌فرض 720p است.",
                "Send a video URL. Default quality is 720p."
            )
        )

    elif q.data == "music":
        context.user_data["awaiting"] = "music"
        await q.message.reply_text(
            tr(
                context,
                "ویدئو یا فایل صوتی رو بفرست. "
                "برای تشخیص خودکار باید API سرویس موسیقی تنظیم بشه.",
                "Send a video or audio file. "
                "Automatic recognition requires a music-recognition API key."
            )
        )

    elif q.data == "archive":
        with db() as con:
            songs = con.execute(
                "SELECT id,title,artist FROM songs "
                "ORDER BY created_at DESC LIMIT 10"
            ).fetchall()

        if not songs:
            await q.message.reply_text(
                "آرشیو هنوز خالیه. یک فایل صوتی برای ربات بفرست."
            )
        else:
            lines = ["📚 آخرین آهنگ‌ها / Latest songs"]

            for s in songs:
                lines.append(
                    f'{s["title"]} — {s["artist"]}\n'
                    f'https://t.me/{BOT_USERNAME}?start=song_{s["id"]}'
                )

            await q.message.reply_text("\n".join(lines))

    elif q.data == "miniapp":
        await q.message.reply_text(
            "برای فعال‌سازی Mini App، مقدار MINIAPP_URL "
            "را روی آدرس HTTPS قرار بده."
        )


async def save_audio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    media = msg.audio or msg.document

    if not media:
        return

    if msg.document and not (
        msg.document.mime_type or ""
    ).startswith("audio/"):
        await msg.reply_text(
            "لطفاً یک فایل صوتی معتبر ارسال کن."
        )
        return

    title = (
        getattr(media, "title", None)
        or msg.caption
        or "Untitled track"
    )

    artist = getattr(media, "performer", None) or ""
    sid = uuid.uuid4().hex[:10]

    with db() as con:
        con.execute(
            "INSERT INTO songs(id,title,artist,file_id,source) "
            "VALUES(?,?,?,?,?)",
            (sid, title, artist, media.file_id, "telegram_upload")
        )

    link = f"https://t.me/{BOT_USERNAME}?start=song_{sid}"

    await msg.reply_text(
        f"✅ در آرشیو ذخیره شد!\n"
        f"{title} — {artist}\n\n"
        f"لینک اختصاصی:\n{link}"
    )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()

    if (
        context.user_data.get("awaiting") == "video"
        or text.startswith(("http://", "https://"))
    ):
        context.user_data["awaiting"] = None

        parsed = urlparse(text)

        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            await update.message.reply_text("لینک معتبر بفرست.")
            return

        context.user_data["video_url"] = text

        kb = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("360p", callback_data="dl_360"),
                InlineKeyboardButton("480p", callback_data="dl_480")
            ],
            [
                InlineKeyboardButton(
                    "720p (Default)",
                    callback_data="dl_720"
                ),
                InlineKeyboardButton("1080p", callback_data="dl_1080")
            ],
            [
                InlineKeyboardButton(
                    "🎵 Find music in this video",
                    callback_data="recognize_last"
                )
            ]
        ])

        await update.message.reply_text(
            "کیفیت دانلود رو انتخاب کن؛ پیش‌فرض 720p است.",
            reply_markup=kb
        )

    elif context.user_data.get("awaiting") == "music":
        context.user_data["awaiting"] = None
        await update.message.reply_text(
            "برای جست‌وجوی متنی، نام آهنگ یا خواننده رو بفرست. "
            "اتصال نتایج زنده سرویس‌های موسیقی در مرحله بعد اضافه می‌شه."
        )

    else:
        await update.message.reply_text(
            "لینک ویدئو یا فایل آهنگ رو بفرست، "
            "یا از منوی /start استفاده کن."
        )


async def download_video(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    q = update.callback_query
    await q.answer()

    if q.data == "recognize_last":
        await q.message.reply_text(
            "برای تشخیص آهنگ، ویدئو را به‌صورت فایل برای ربات ارسال کن. "
            "اتصال سرویس تشخیص موسیقی نیازمند کلید API است."
        )
        return

    quality = q.data.split("_")[1]
    url = context.user_data.get("video_url")

    if not url:
        await q.message.reply_text("اول لینک ویدئو رو بفرست.")
        return

    status = await q.message.reply_text("در حال بررسی و دانلود…")

    out = str(
        DOWNLOAD_DIR / "%(id)s_%(title).50s.%(ext)s"
    )

    if quality == "360":
        fmt = "best[height<=360]"
    else:
        fmt = (
            f"bestvideo[height<={quality}]+bestaudio/"
            f"best[height<={quality}]"
        )

    cmd = [
        "yt-dlp",
        "--no-playlist",
        "--max-filesize",
        f"{MAX_MB}M",
        "-f",
        fmt,
        "--merge-output-format",
        "mp4",
        "-o",
        out,
        url
    ]

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        _, err = await asyncio.wait_for(
            proc.communicate(),
            timeout=240
        )

        if proc.returncode != 0:
            raise RuntimeError(
                err.decode(errors="ignore")[-700:]
            )

        candidates = sorted(
            DOWNLOAD_DIR.glob("*"),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )

        if not candidates:
            raise RuntimeError("No output file")

        path = candidates[0]

        if path.stat().st_size > MAX_MB * 1024 * 1024:
            path.unlink(missing_ok=True)
            raise RuntimeError("File exceeds configured limit")

        with path.open("rb") as video_file:
            await q.message.reply_video(
                video=video_file,
                caption=f"Pictory · {quality}p"
            )

        await status.edit_text(
            "دانلود انجام شد. برای تشخیص آهنگ، "
            "فایل ویدئو را برای ربات بفرست."
        )

        path.unlink(missing_ok=True)

    except Exception as e:
        log.warning("download failed: %s", str(e)[:500])

        await status.edit_text(
            "دانلود انجام نشد؛ ممکنه سایت پشتیبانی نشه، "
            "لینک محدود باشه یا فایل از سقف حجم بیشتر باشه."
        )


@api.get("/api/songs")
def list_songs(q: str = ""):
    with db() as con:
        rows = con.execute(
            """
            SELECT id,title,artist,created_at
            FROM songs
            WHERE title LIKE ? OR artist LIKE ?
            ORDER BY created_at DESC
            LIMIT 100
            """,
            (f"%{q}%", f"%{q}%")
        ).fetchall()

    return [dict(r) for r in rows]


@api.get("/health")
def health():
    return {"ok": True, "service": "Pictory"}


async def run_bot():
    if not TOKEN or TOKEN.startswith("PASTE_"):
        raise RuntimeError(
            "Set BOT_TOKEN in environment variables."
        )

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))

    app.add_handler(
        CallbackQueryHandler(
            download_video,
            pattern=r"^(dl_|recognize_last)"
        )
    )

    app.add_handler(CallbackQueryHandler(menu))

    app.add_handler(
        MessageHandler(
            filters.AUDIO | filters.Document.AUDIO,
            save_audio
        )
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_text
        )
    )

    await app.initialize()
    await app.start()
    await app.updater.start_polling()

    log.info("Pictory bot started as @%s", BOT_USERNAME)

    await asyncio.Event().wait()


async def main():
    init_db()

    server = asyncio.create_task(
        __import__("uvicorn").Server(
            __import__("uvicorn").Config(
                api,
                host="0.0.0.0",
                port=PORT,
                log_level="info"
            )
        ).serve()
    )

    bot = asyncio.create_task(run_bot())

    await asyncio.gather(server, bot)


if __name__ == "__main__":
    asyncio.run(main())
