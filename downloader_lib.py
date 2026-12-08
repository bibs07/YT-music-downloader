import os
import re
import time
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

def track_filename(info):
    # Artist falls back to the uploader channel, matching the artist tag
    artist = info.get('artist') or info.get('uploader') or 'Unknown'
    title = info.get('title') or 'Unknown'
    # Drop a leading "Artist - " from the title to avoid "Artist - Artist - Song"
    if title.lower().startswith(artist.lower() + ' - '):
        title = title[len(artist) + 3:]
    return sanitize(f"{artist} - {title}") + '.mp3'

def download_track(url, out_dir='downloads', attempts=3):
    """Download one track as a tagged MP3. Returns 'done', 'skipped' or 'failed'.

    YouTube sometimes returns an incomplete format list, which fails with
    "Requested format is not available", so each track gets a few tries.
    """
    for attempt in range(1, attempts + 1):
        try:
            # Temporary name by id; the final name is built in track_filename()
            opts = {**DOWNLOAD_OPTS, 'outtmpl': f'{out_dir}/%(id)s.%(ext)s'}
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
                raw = os.path.splitext(ydl.prepare_filename(info))[0]
                final = os.path.join(os.path.dirname(raw), track_filename(info))

                if os.path.exists(final):
                    print(f"⏭️  SKIPPING: {os.path.basename(final)}")
                    return 'skipped'

                ydl.download([url])

            os.replace(raw + '.mp3', final)
            print(f"✅ DONE: {os.path.basename(final)}")
            return 'done'
        except Exception as e:
            if attempt == attempts:
                print(f"🚫 FAILED: {url} | {str(e)[:100]}")
                return 'failed'
            time.sleep(2)
    return 'failed'
