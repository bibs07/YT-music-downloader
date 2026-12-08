import argparse
import os
import yt_dlp
from downloader_lib import YDL_OPTS, download_track, login_opts

def playlist_urls(url, login=None):
    """Return a watch URL for every track in a playlist."""
    with yt_dlp.YoutubeDL({**YDL_OPTS, 'extract_flat': True, **(login or {})}) as ydl:
        info = ydl.extract_info(url, download=False)
    return [f"https://www.youtube.com/watch?v={e['id']}" for e in info.get('entries') or [] if e and e.get('id')]

def main():
    parser = argparse.ArgumentParser(description="Download YouTube Music songs and playlists as MP3s.")
    parser.add_argument('-o', '--output', default='downloads',
                        help="folder to save MP3s in (default: downloads)")
    login = parser.add_mutually_exclusive_group()
    login.add_argument('-b', '--browser',
                       help="read your YouTube login from this browser (e.g. chrome) to reach private playlists")
    login.add_argument('-c', '--cookies',
                       help="Netscape cookies.txt exported from your browser, for private playlists")
    args = parser.parse_args()

    if args.cookies and not os.path.isfile(args.cookies):
        parser.error(f"cookies file not found: {args.cookies}")

    os.makedirs(args.output, exist_ok=True)
    login = login_opts(args.browser, args.cookies)

    if args.cookies:
        mode = f"logged in (cookies: {args.cookies})"
    elif args.browser:
        mode = f"logged in (browser: {args.browser})"
    else:
        mode = "guest (no login)"
    print(f"Mode: {mode}")

    print("\n--- YT Music Downloader ---")
    url = input("Paste Song or Playlist URL: ").strip()
    is_playlist = "list=" in url and "watch?v=" not in url

    try:
        urls = playlist_urls(url, login) if is_playlist else [url]
    except Exception as e:
        print(f"❌ Access Error: {e}")
        return

    if not urls:
        print("No tracks found.")
        return

    print(f"Targeting {len(urls)} song(s).")
    if input("Proceed? (y/n): ").strip().lower() != 'y':
        print("Cancelled.")
        return

    counts = {'done': 0, 'skipped': 0, 'failed': 0}
    try:
        for i, track in enumerate(urls, 1):
            print(f"[{i}/{len(urls)}]", end=" ")
            counts[download_track(track, args.output, login)] += 1
    except KeyboardInterrupt:
        print("\n🛑 Interrupted.")
        return

    print(f"🎉 Finished. Done: {counts['done']}, skipped: {counts['skipped']}, failed: {counts['failed']}")

if __name__ == "__main__":
    main()
