import os
import re
import yt_dlp

YDL_OPTS = {
    'quiet': True,
    'no_warnings': True,
    'nocheckcertificate': True,
    'allow_remote_components': True,
    'js_runtimes': {'node': {}},
    'extractor_args': {'youtube': {'player_client': ['ios', 'android'], 'skip': ['dash', 'hls']}},
}

DOWNLOAD_OPTS = {
    **YDL_OPTS,
    'noplaylist': True,
    'format': 'bestaudio/best',
    'outtmpl': 'downloads/%(artist)s - %(title)s.%(ext)s',
    'writethumbnail': True,
    'postprocessors': [
        {'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '192'},
        {'key': 'FFmpegThumbnailsConvertor', 'format': 'jpg'},
        {'key': 'EmbedThumbnail'},
        {'key': 'FFmpegMetadata'},
    ],
}

def sanitize(name):
    # Strip characters that FAT32 USB drives and filesystems reject
    return re.sub(r'[\\/*?:"<>|]', '', name)

def download_track(url):
    """Download one track as a tagged MP3. Returns 'done', 'skipped' or 'failed'."""
    try:
        with yt_dlp.YoutubeDL(DOWNLOAD_OPTS) as ydl:
            info = ydl.extract_info(url, download=False)
            raw = os.path.splitext(ydl.prepare_filename(info))[0]
            final = os.path.join(os.path.dirname(raw), sanitize(os.path.basename(raw))) + '.mp3'

            if os.path.exists(final):
                print(f"⏭️  SKIPPING: {os.path.basename(final)}")
                return 'skipped'

            ydl.download([url])

        os.replace(raw + '.mp3', final)
        print(f"✅ DONE: {os.path.basename(final)}")
        return 'done'
    except Exception as e:
        print(f"🚫 FAILED: {url} | {str(e)[:100]}")
        return 'failed'
