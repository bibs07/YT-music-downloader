import os
import re
import time
import yt_dlp
import json
import urllib.parse
import urllib.request
from mutagen.id3 import ID3, SYLT, USLT
from ytmusicapi import YTMusic

YDL_OPTS = {
    'quiet': True,
    'no_warnings': True,
    'nocheckcertificate': True,
    'remote_components': ['ejs:github'],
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

def login_opts(browser=None, cookies=None):
    """yt-dlp options that sign in to YouTube, to reach private playlists.

    Logged-in sessions only work with the web_music client; ios/android skip cookies.
    """
    login = {'extractor_args': {'youtube': {'player_client': ['web_music'], 'skip': ['hls']}}}
    if cookies:
        return {**login, 'cookiefile': cookies}
    if browser:
        return {**login, 'cookiesfrombrowser': (browser,)}
    return {}

def lrclib_synced(artist, title, duration):
    """Return LRC-format synced lyrics from LRCLIB, or None if no close match."""
    query = urllib.parse.urlencode({'artist_name': artist, 'track_name': title})
    req = urllib.request.Request(f'https://lrclib.net/api/search?{query}',
                                 headers={'User-Agent': 'yt-music-downloader'})
    with urllib.request.urlopen(req, timeout=20) as r:
        results = json.load(r)
    for result in results:
        # Match on length so a cover or remix with the same name is skipped
        if result.get('syncedLyrics') and abs((result.get('duration') or 0) - duration) <= 3:
            return result['syncedLyrics']
    return None

def lrc_to_sylt(lrc):
    """Convert LRC lines ([mm:ss.xx]text) to SYLT (text, milliseconds) pairs."""
    pairs = []
    for line in lrc.splitlines():
        m = re.match(r'\[(\d+):(\d+(?:\.\d+)?)\](.*)', line)
        if m:
            ms = int((int(m.group(1)) * 60 + float(m.group(2))) * 1000)
            pairs.append((m.group(3).strip(), ms))
    return pairs

def add_lyrics(mp3_path, info):
    """Embed lyrics in the MP3. Prefers time-synced (SYLT), then plain (USLT).

    Returns 'synced', 'plain' or None. Lyrics are optional, so any failure returns None.
    """
    artist = info.get('artist') or info.get('uploader') or 'Unknown'
    title = info.get('title') or 'Unknown'
    if title.lower().startswith(artist.lower() + ' - '):
        title = title[len(artist) + 3:]
    try:
        audio = ID3(mp3_path)
        lrc = lrclib_synced(artist, title, info.get('duration') or 0)
        if lrc:
            audio.delall('SYLT')
            audio.add(SYLT(encoding=3, lang='eng', format=2, type=1, desc='', text=lrc_to_sylt(lrc)))
            audio.save(mp3_path, v2_version=3)
            return 'synced'

        yt = YTMusic()
        browse_id = yt.get_watch_playlist(videoId=info['id']).get('lyrics')
        text = (yt.get_lyrics(browse_id) or {}).get('lyrics') if browse_id else None
        if text:
            audio.delall('USLT')
            audio.add(USLT(encoding=3, lang='eng', desc='', text=text))
            audio.save(mp3_path, v2_version=3)
            return 'plain'
    except Exception:
        pass
    return None

def music_version(info):
    """Return the YouTube Music song ID with the same length as this track, or None."""
    try:
        artist = info.get('artist') or info.get('uploader') or ''
        title = info.get('track') or info.get('title') or ''
        duration = info.get('duration') or 0
        if not title or not duration:
            return None
        for hit in YTMusic().search(f'{artist} {title}', filter='songs', limit=5):
            if abs((hit.get('duration_seconds') or 0) - duration) <= 3:
                return hit['videoId']
    except Exception:
        pass
    return None

def download_track(url, out_dir='downloads', login=None, attempts=3):
    """Download one track as a tagged MP3. Returns 'done', 'skipped' or 'failed'.

    YouTube sometimes returns an incomplete format list, which fails with
    "Requested format is not available", so each track gets a few tries.
    """
    for attempt in range(1, attempts + 1):
        try:
            # Temporary name by id; the final name is built in track_filename()
            opts = {**DOWNLOAD_OPTS, 'outtmpl': f'{out_dir}/%(id)s.%(ext)s', **(login or {})}
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
                # Prefer the YouTube Music version; keep the video if none matches
                music_id = music_version(info)
                if music_id and music_id != info['id']:
                    url = f'https://www.youtube.com/watch?v={music_id}'
                    info = ydl.extract_info(url, download=False)
                raw = os.path.splitext(ydl.prepare_filename(info))[0]
                final = os.path.join(os.path.dirname(raw), track_filename(info))

                if os.path.exists(final):
                    print(f"⏭️  SKIPPING: {os.path.basename(final)}")
                    return 'skipped'

                ydl.download([url])

            os.replace(raw + '.mp3', final)
            lyrics = add_lyrics(final, info)
            note = f" ({lyrics} lyrics)" if lyrics else " (no lyrics found)"
            print(f"✅ DONE: {os.path.basename(final)}{note}")
            return 'done'
        except Exception as e:
            if attempt == attempts:
                print(f"🚫 FAILED: {url} | {str(e)[:100]}")
                return 'failed'
            time.sleep(2)
    return 'failed'
