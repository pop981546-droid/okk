#!/usr/bin/env python3
import os
import sys
import subprocess
import shutil
import tempfile
import asyncio
import time
import zipfile
import ffmpeg
from shlex import join

# ---------------------- AUTO-INSTALL DEPENDENCIES ----------------------
REQUIRED = [
    "pyrogram", "tgcrypto", "rarfile", "py7zr", "pyzipper",
    "pyminizip", "ffmpeg-python", "mutagen"
]

def ensure_installed(pkg):
    try:
        __import__(pkg.split('-')[0])
    except ImportError:
        print(f"📦 Installing missing package: {pkg} ...")
        subprocess.run([sys.executable, "-m", "pip", "install", pkg, "--upgrade", "--no-cache-dir"])

for p in REQUIRED:
    ensure_installed(p)

# ----------------------------------------------------------------------
from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.errors import RPCError
import rarfile, py7zr, pyzipper, pyminizip

# Audio metadata imports
import mutagen.id3 as id3
from mutagen.aac import AAC
from mutagen.aiff import AIFF
from mutagen.asf import ASF
from mutagen.easyid3 import EasyID3
from mutagen.flac import FLAC
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4
from mutagen.oggopus import OggOpus
from mutagen.oggvorbis import OggVorbis
from mutagen.wave import WAVE

# ---------- CONFIG ----------
BOT_TOKEN = "8460665922:AAGESXdCNyRa3h22zQ0abeHSo5DJsRIXGmg"
API_ID = 14029127
API_HASH = "72cac79d6c73536769b2f5ed08cebe4f"
# ----------------------------------------------------------------------

app = Client("zipunzip_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)

# ---------- Audio Metadata & Conversion Functions ----------
async def run_shell_cmds(cmd):
    """Run shell commands asynchronously"""
    process = await asyncio.create_subprocess_shell(
        cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await process.communicate()
    return stdout.decode(), stderr.decode(), process.returncode

async def get_audio_metadata(file_path):
    file_ext = file_path.split(".")[-1].lower()
    audio_meta = {"performer": None, "title": None, "duration": None}

    try:
        if file_ext in ["mp3"]:
            audio = MP3(file_path, ID3=EasyID3)
        elif file_ext in ["m4a", "alac"]:
            audio = MP4(file_path)
        elif file_ext in ["flac"]:
            audio = FLAC(file_path)
        elif file_ext in ["aif", "aiff"]:
            audio = AIFF(file_path)
        elif file_ext in ["ogg"]:
            audio = OggVorbis(file_path)
        elif file_ext in ["opus"]:
            audio = OggOpus(file_path)
        elif file_ext in ["wav"]:
            audio = WAVE(file_path)
        elif file_ext in ["wma"]:
            audio = ASF(file_path)
        elif file_ext in ["aac"]:
            audio = AAC(file_path)
        else:
            return audio_meta
        
        audio_meta["duration"] = int(audio.info.length)
        
        if file_ext == "mp3":
            audio_meta["performer"] = audio.get("artist", [None])[0]
            audio_meta["title"] = audio.get("title", [None])[0]
        elif file_ext in ["m4a", "alac"]:
            audio_meta["performer"] = audio.tags.get("\xa9ART", [None])[0]
            audio_meta["title"] = audio.tags.get("\xa9nam", [None])[0]
        elif file_ext == "flac":
            audio_meta["performer"] = audio.get("artist", [None])[0]
            audio_meta["title"] = audio.get("title", [None])[0]
        elif file_ext in ["aif", "aiff"]:
            audio_meta["performer"] = audio.get("artist", [None])[0]
            audio_meta["title"] = audio.get("title", [None])[0]
        elif file_ext == "ogg":
            audio_meta["performer"] = audio.get("artist", [None])[0]
            audio_meta["title"] = audio.get("title", [None])[0]
        elif file_ext == "opus":
            audio_meta["performer"] = audio.get("artist", [None])[0]
            audio_meta["title"] = audio.get("title", [None])[0]
        elif file_ext == "wav":
            # WAV doesn't have a standard tagging system
            pass
        elif file_ext == "wma":
            audio_meta["performer"] = audio.tags.get("Author", [None])[0]
            audio_meta["title"] = audio.tags.get("WM/AlbumTitle", [None])[0]
        elif file_ext == "aac":
            # AAC tagging is not standardized
            pass
    except Exception:
        return audio_meta
    
    return audio_meta

async def convert_and_save(file_path, target_format, metadata):
    directory, filename = os.path.split(file_path)
    basename, _ = os.path.splitext(filename)
    new_file = os.path.join(directory, f"{basename}.{target_format}")

    cmd = ["ffmpeg", "-i", file_path, "-vn", new_file]
    await run_shell_cmds(join(cmd))
    
    if target_format == "mp3":
        audio = MP3(new_file, ID3=EasyID3)
        audio["artist"] = metadata["performer"]
        audio["title"] = metadata["title"]
        audio.save()
    elif target_format in ["m4a", "alac"]:
        audio = MP4(new_file)
        audio.tags["\xa9ART"] = metadata["performer"]
        audio.tags["\xa9nam"] = metadata["title"]
        audio.save()
    elif target_format == "flac":
        audio = FLAC(new_file)
        audio["artist"] = metadata["performer"]
        audio["title"] = metadata["title"]
        audio.save()
    elif target_format in ["aif", "aiff"]:
        audio = AIFF(new_file)
        # The metadata have to be a Frame instance
        audio["artist"] = id3.TextFrame(encoding=3, text=[metadata["performer"]])
        audio["title"] = id3.TextFrame(encoding=3, text=[metadata["title"]])
        audio.save()
    elif target_format == "ogg":
        audio = OggVorbis(new_file)
        audio["artist"] = metadata["performer"]
        audio["title"] = metadata["title"]
        audio.save()
    elif target_format == "opus":
        audio = OggOpus(new_file)
        audio["artist"] = metadata["performer"]
        audio["title"] = metadata["title"]
        audio.save()
    elif target_format == "wav":
        audio = WAVE(new_file)
        audio.save()
    elif target_format == "wma":
        audio = ASF(new_file)
        audio.tags["Author"] = metadata["performer"]
        audio.tags["WM/AlbumTitle"] = metadata["title"]
        audio.save()
    elif target_format == "aac":
        audio = AAC(new_file)
        audio.save()
    
    return new_file

# ---------- Utilities ----------
def human_size(n):
    for unit in ['B','KB','MB','GB','TB']:
        if n < 1024.0:
            return f"{n:3.1f}{unit}"
        n /= 1024.0
    return f"{n:.1f}PB"

async def edit_progress(msg: Message, prefix: str, received: int, total: int, started_at: float):
    elapsed = max(time.time() - started_at, 0.001)
    speed = received / elapsed
    pct = f"{(received/total*100):.1f}%" if total else "?"
    txt = (f"{prefix}\n"
           f"{human_size(received)} / {human_size(total)} ({pct})\n"
           f"⚡ {human_size(speed)}/s | ⏱ {int(elapsed)}s")
    try:
        await msg.edit(txt)
    except RPCError:
        pass

def make_progress_callback(msg, prefix):
    started = time.time()
    last_edit = {"t": 0}
    async def progress(current, total):
        now = time.time()
        if now - last_edit["t"] < 1 and current != total:
            return
        last_edit["t"] = now
        await edit_progress(msg, prefix, current, total, started)
    return progress

# ---------- Extraction ----------
def try_extract(archive_path, dest_dir, password=None):
    ext = archive_path.lower()
    try:
        if ext.endswith(".zip"):
            try:
                with pyzipper.AESZipFile(archive_path) as z:
                    if password:
                        z.pwd = password.encode()
                    z.extractall(dest_dir)
                return True, "✅ Extracted ZIP successfully"
            except Exception:
                pass
            try:
                with zipfile.ZipFile(archive_path) as z:
                    if password:
                        z.extractall(dest_dir, pwd=password.encode())
                    else:
                        z.extractall(dest_dir)
                return True, "✅ Extracted ZIP"
            except Exception as e:
                return False, str(e)

        elif ext.endswith(".7z"):
            with py7zr.SevenZipFile(archive_path, mode='r', password=password) as a:
                a.extractall(path=dest_dir)
            return True, "✅ Extracted 7Z"

        elif ext.endswith(".rar"):
            rf = rarfile.RarFile(archive_path)
            if password:
                rf.extractall(dest_dir, pwd=password)
            else:
                rf.extractall(dest_dir)
            return True, "✅ Extracted RAR"

        elif ext.endswith((".tar", ".gz", ".bz2", ".xz")):
            import tarfile
            with tarfile.open(archive_path, "r:*") as tar:
                tar.extractall(dest_dir)
            return True, "✅ Extracted TAR/GZ"
        else:
            return False, "❌ Unknown format"
    except Exception as e:
        return False, f"❌ Extraction failed: {e}"

# ---------- Handlers ----------
@app.on_message(filters.command("start"))
async def start_cmd(_, m):
    await m.reply_text(
        "👋 **Welcome to Zip/Unzip Bot!**\n\n"
        "📦 Send me any archive (.zip, .7z, .rar, .tar.gz, etc.)\n"
        "🔑 If it has a password, reply `/password yourpass`\n"
        "🧩 I'll extract and return the files!\n\n"
        "To zip files:\n`/zip password=pass name=file.zip`\n\n"
        "🎵 Audio Conversion:\n`/convert mp3` (reply to audio file)\n"
        "Supported formats: mp3, m4a, flac, wav, ogg, opus"
    )

password_store = {}

@app.on_message(filters.command("password"))
async def password_cmd(_, m):
    if not m.reply_to_message:
        return await m.reply_text("⚠️ Reply to the archive with `/password yourpass`")
    pw = " ".join(m.command[1:]) or None
    if not pw:
        return await m.reply_text("⚠️ Provide a password: `/password mypass123`")
    password_store[m.reply_to_message.id] = pw
    await m.reply_text("🔐 Password saved for that file!")

# ---------- Audio Conversion Handler ----------
@app.on_message(filters.command("convert"))
async def convert_audio(c, m):
    if not m.reply_to_message or not m.reply_to_message.audio and not m.reply_to_message.document:
        return await m.reply_text("⚠️ Reply to an audio file with `/convert format`\n\nSupported formats: mp3, m4a, flac, wav, ogg, opus")
    
    target_format = m.command[1].lower() if len(m.command) > 1 else "mp3"
    supported_formats = ["mp3", "m4a", "flac", "wav", "ogg", "opus", "aac", "alac", "aiff", "wma"]
    
    if target_format not in supported_formats:
        return await m.reply_text(f"❌ Unsupported format. Choose from: {', '.join(supported_formats)}")
    
    msg = await m.reply_text(f"🔄 Converting to {target_format.upper()}...")
    
    temp = tempfile.mkdtemp(prefix="tgconvert_")
    
    try:
        # Download the file
        if m.reply_to_message.audio:
            file_path = await m.reply_to_message.download(temp)
        else:
            file_path = await m.reply_to_message.download(temp)
        
        # Get original metadata
        metadata = await get_audio_metadata(file_path)
        
        # Convert the file
        converted_path = await convert_and_save(file_path, target_format, metadata)
        
        # Send the converted file
        await msg.edit(f"✅ Converted to {target_format.upper()}\n📤 Uploading...")
        
        # Get file info for caption
        file_size = os.path.getsize(converted_path)
        caption = f"🎵 {os.path.basename(converted_path)}\n💾 {human_size(file_size)}"
        
        if metadata.get("title") or metadata.get("performer"):
            caption += f"\n🎤 {metadata.get('performer', 'Unknown')} - {metadata.get('title', 'Unknown')}"
        
        # Send as audio if it's an audio format
        await c.send_document(
            m.chat.id,
            converted_path,
            caption=caption
        )
        
        await msg.delete()
        
    except Exception as e:
        await msg.edit(f"❌ Conversion failed: {str(e)}")
    finally:
        shutil.rmtree(temp)

# ---------- MAIN UNZIP HANDLER ----------
@app.on_message(filters.document)
async def handle_doc(c, m):
    # Skip if it's a command reply for conversion
    if m.reply_to_message and m.text and m.text.startswith("/convert"):
        return
    
    doc = m.document
    name = doc.file_name
    size = doc.file_size or 0
    
    # Check if it's an audio file for metadata display
    audio_extensions = ['.mp3', '.m4a', '.flac', '.wav', '.ogg', '.opus', '.aac', '.alac', '.aiff', '.wma']
    if any(name.lower().endswith(ext) for ext in audio_extensions):
        # This is an audio file, we'll handle it separately if needed
        # For now, just pass through to normal document handling
        pass
    
    msg = await m.reply_text(f"⬇️ Downloading **{name}** ({human_size(size)})...")

    temp = tempfile.mkdtemp(prefix="tgzip_")
    path = os.path.join(temp, name)
    pw = password_store.pop(m.id, None)

    try:
        await c.download_media(m, path, progress=make_progress_callback(msg, f"Downloading {name}"))
    except Exception as e:
        await msg.edit(f"❌ Download failed: {e}")
        shutil.rmtree(temp)
        return

    await msg.edit("📂 Extracting...")
    ok, out = try_extract(path, os.path.join(temp, "out"), pw)
    if not ok:
        await msg.edit(out)
        shutil.rmtree(temp)
        return

    out_dir = os.path.join(temp, "out")
    files = []
    for root, _, fns in os.walk(out_dir):
        for f in fns:
            files.append(os.path.join(root, f))

    if not files:
        await msg.edit("❌ No files found inside the archive.")
        shutil.rmtree(temp)
        return

    await msg.edit(f"✅ Extracted {len(files)} file(s). Sending...")

    sent_count = 0
    for fpath in files:
        fname = os.path.basename(fpath)
        try:
            ext = fname.lower().split(".")[-1]
            
            # Handle video files with thumbnails
            if ext in ["mp4", "mkv", "mov", "avi", "webm", "flv"]:
                # Create Telegram-compatible thumbnail
                thumb_path = os.path.join(temp, f"{fname}.jpg")
                try:
                    (
                        ffmpeg
                        .input(fpath, ss=1)
                        .output(thumb_path, vframes=1)
                        .overwrite_output()
                        .run(quiet=True)
                    )
                except Exception:
                    thumb_path = None

                # Send as native video
                await c.send_video(
                    m.chat.id,
                    fpath,
                    caption=f"🎬 {fname}",
                    thumb=thumb_path if thumb_path and os.path.exists(thumb_path) else None,
                    supports_streaming=True
                )
            
            # Handle audio files with metadata
            elif ext in ["mp3", "m4a", "flac", "wav", "ogg", "opus", "aac"]:
                metadata = await get_audio_metadata(fpath)
                caption = f"🎵 {fname}"
                
                if metadata.get("title") or metadata.get("performer"):
                    caption += f"\n🎤 {metadata.get('performer', 'Unknown')} - {metadata.get('title', 'Unknown')}"
                
                if metadata.get("duration"):
                    minutes = metadata["duration"] // 60
                    seconds = metadata["duration"] % 60
                    caption += f"\n⏱ {minutes}:{seconds:02d}"
                
                await c.send_audio(
                    m.chat.id,
                    fpath,
                    caption=caption,
                    performer=metadata.get("performer"),
                    title=metadata.get("title"),
                    duration=metadata.get("duration")
                )
            
            # Handle other files as documents
            else:
                await c.send_document(m.chat.id, fpath, caption=f"📄 {fname}")
            
            sent_count += 1
            await asyncio.sleep(1)
        except Exception as e:
            await m.reply_text(f"⚠️ Failed to send {fname}: {e}")

    await msg.edit(f"📤 Sent {sent_count} file(s) successfully!")
    shutil.rmtree(temp)

# ---------- ZIP CREATION HANDLER ----------
@app.on_message(filters.command("zip"))
async def zip_cmd(c, m):
    params = {}
    for token in m.text.split():
        if "=" in token:
            k, v = token.split("=", 1)
            params[k.lower()] = v
    pw = params.get("password")
    name = params.get("name", f"archive_{int(time.time())}.zip")

    if not m.reply_to_message or not m.reply_to_message.document:
        return await m.reply_text("⚠️ Reply to a file or document to zip it.")

    msg = await m.reply_text("⬇️ Downloading file for ZIP...")
    temp = tempfile.mkdtemp(prefix="tgzip_")
    doc = m.reply_to_message.document
    path = os.path.join(temp, doc.file_name)

    await c.download_media(m.reply_to_message, path, progress=make_progress_callback(msg, f"Downloading {doc.file_name}"))
    out_path = os.path.join(temp, name)

    try:
        if pw:
            pyminizip.compress(path, None, out_path, pw, 5)
        else:
            with zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                zf.write(path, arcname=doc.file_name)
    except Exception as e:
        await msg.edit(f"❌ ZIP creation failed: {e}")
        shutil.rmtree(temp)
        return

    upmsg = await msg.edit("⬆️ Uploading ZIP file...")
    await c.send_document(m.chat.id, out_path, progress=make_progress_callback(upmsg, f"Uploading {name}"))
    await upmsg.delete()
    shutil.rmtree(temp)

# ---------- START BOT ----------
if __name__ == "__main__":
    print("🚀 Starting Telegram Zip/Unzip Bot...")
    app.run()
