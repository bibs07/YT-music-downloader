import html
import os
import re
import time
import yt_dlp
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

def clean_artist(artist):
    """Drop repeated names from an artist list: "A, B, A, B, B" becomes "A, B"."""
    seen, names = set(), []
    for name in re.split(r',\s*', artist):
        name = name.strip()
        if name and name.lower() not in seen:
            seen.add(name.lower())
            names.append(name)
    return ', '.join(names)

def track_filename(info):
    # Artist falls back to the uploader channel, matching the artist tag.
    # YouTube titles can hold HTML codes such as "&amp;", so decode them first.
    artist = clean_artist(html.unescape(info.get('artist') or info.get('uploader') or 'Unknown'))
    title = html.unescape(info.get('title') or 'Unknown')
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

VERSION_WORDS = ['karaoke', 'remix', 'cover', 'live', 'acoustic', 'instrumental', 'sped up', 'slowed',
                 'reverb', 'version', 'edit', 'mix', 'orchestral', 'piano', 'unplugged', 'lofi', 'demo',
                 'extended', 'acapella', 'stripped']

def _version_words(text):
    """Words that mark a non-original version, such as "remix" or "live"."""
    text = text.lower()
    return {w for w in VERSION_WORDS if re.search(r'\b' + w + r'\b', text)}

def _norm(text):
    # Lowercase and drop punctuation and spaces, so "Dooron Dooron" matches "dooron-dooron"
    return re.sub(r'[\W_]+', '', text.lower())

def _core_title(title, artist=''):
    """Reduce a title to the song name: drop "(Official Audio)"-style suffixes, quotes and a leading artist."""
    t = re.sub(r'\s*[\(\[][^\)\]]*[\)\]]', '', title)
    t = t.replace('"', '').replace('“', '').replace('”', '').strip()
    if artist and t.lower().startswith(artist.lower()):
        t = t[len(artist):].lstrip(' -:')
    return _norm(t)

def music_version(info):
    """Return the YouTube Music song ID for this track, or None.

    Matched on song name and artist only. Length is not used: music videos run
    longer than the audio, so a length check rejects correct matches.
    """
    try:
        artist = info.get('artist') or info.get('uploader') or ''
        title = info.get('track') or info.get('title') or ''
        if not title:
            return None
        wanted_title = _core_title(title, artist)
        wanted_artist = _norm(artist)
        if not wanted_title:
            return None
        # Prefer the original: skip remixes, covers, live and karaoke versions unless the track asks for one
        wanted_versions = _version_words(title)
        hits = []
        for hit in YTMusic().search(f'{artist} {title}', filter='songs', limit=10):
            hit_title = hit.get('title') or ''
            hit_artists = [a.get('name', '') for a in hit.get('artists') or []]
            if (_version_words(hit_title) | _version_words(' '.join(hit_artists))) - wanted_versions:
                continue
            hit_core = _core_title(hit_title, hit_artists[0] if hit_artists else '')
            if not hit_core or not (hit_core in wanted_title or wanted_title in hit_core):
                continue
            # Artist: a hit artist should appear in the original artist or title, or the other way round
            hit_artist_norms = [_norm(a) for a in hit_artists if _norm(a)]
            if not any(a in wanted_artist or wanted_artist in a for a in hit_artist_norms) and \
               not any(a and a in _norm(title) for a in hit_artist_norms):
                continue
            # Exact song-name matches first, then partial ones
            hits.append((hit_core != wanted_title, hit['videoId']))
        if hits:
            return min(hits)[1]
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
            print(f"✅ DONE: {os.path.basename(final)}")
            return 'done'
        except Exception as e:
            if attempt == attempts:
                print(f"🚫 FAILED: {url} | {str(e)[:100]}")
                return 'failed'
            time.sleep(2)
    return 'failed'
