# CLAUDE.md

Guidance for working on this project. The user-facing docs are in `README.md`.

## What this is

A personal Python tool that downloads YouTube and YouTube Music songs, playlists and albums as MP3s with yt-dlp, for a car head unit on a FAT32 USB stick.

- `main.py`: CLI. Asks for a URL, shows the mode, asks to proceed, then downloads each track.
- `downloader_lib.py`: all the logic (download, YouTube Music lookup, filenames).
- `README.md`: user docs. Keep it in step with behaviour changes.
- `pyproject.toml`, `uv.lock`: dependencies, managed with uv. Don't use pip or requirements.txt.

## Running it

```bash
uv sync
uv run main.py                                  # guest mode, saves to downloads/
uv run main.py --output claude-downloads        # choose the output folder
uv run main.py --cookies cookies.txt            # logged-in mode (private playlists, Supermix)
```

- The script reads the URL from stdin. When piping input, send the URL and then `y` for "Proceed?".
- Always write run output to a log in the scratchpad folder, and link that log to the user with its full path. The user watches progress through `tail -f ... | tr '\r' '\n'`.
- Never print cookie values.

## Cookies and login

- `cookies.txt` is the user's YouTube login session. It is gitignored. Never commit it, print it or share it.
- Guest mode fails on some tracks with "Sign in to confirm you're not a bot". Logged-in mode fixes it.
- "The playlist does not exist" from a logged-in run means the cookies expired. Ask the user to sign in to YouTube in Chrome, re-export `cookies.txt` and replace the file. Then check the listing again before starting a download.
- Some tracks are "only available to Music Premium members". The signed-in account must have Music Premium for those.
- Supermix returns 50 songs per run, not 500. It is a changing mix, so run it again to get new tracks.
- The Supermix playlist URL is saved in the user's memory, not in this file.

## yt-dlp

- Update yt-dlp: `uv lock --upgrade-package yt-dlp --prerelease allow && uv sync`.
- Remote JS solver: `uv run yt-dlp --remote-components ejs:github --update`.
- Guest mode uses the ios and android clients. Logged-in mode uses `web_music`, because ios and android ignore cookies.
- "Requested format is not available" is often transient. `download_track` retries three times.

## How tracks are matched to YouTube Music

Playlists usually point to music videos. The script looks up the YouTube Music version before downloading.

- The lookup matches on song name and artist. It does not check length. Music videos often run longer than the audio (intros, outros). A length check rejected correct matches, and a length-only match once downloaded the wrong song, so the rule is name and artist only.
- Title match: one name contains the other after cleanup. Cleanup removes brackets, quotes and the leading artist, so "Dominic Fike "Babydoll" (Official Audio)" matches "Babydoll".
- Artist match: a hit artist must appear in the track's artist or title, or the other way round.
- Originals are preferred. Hits whose title or artist has a version word (remix, cover, live, acoustic, karaoke, sped up, slowed, reverb, version, edit, mix, orchestral, piano, unplugged, lofi, demo, extended, acapella, stripped) are skipped, unless the track name has that word too. Remixes once replaced a track.
- Karaoke is covered by the version words.
- If nothing matches, the video version downloads. If the user links a YouTube Music URL directly, it can be downloaded directly. The search sometimes misses songs that the link finds (for example "Want You Back" by 5 Seconds of Summer).

## Filenames and skipping

- Filename is `Artist - Title.mp3`. The artist falls back to the uploader. HTML codes are decoded (`&amp;` becomes `&`). Repeated names in an artist list are removed. Characters FAT32 rejects are stripped.
- Skipping checks whether the final filename already exists. The name depends on the lookup result, so a track that falls back to the video gets a different name and is downloaded again. A renamed file is downloaded again on the next run.
- Before a bulk change to the folder, do a dry run first. Show the user the list and wait for a yes before deleting or downloading.

## Files and git

- `claude-downloads/` is the user's test and output folder inside the project. It is untracked and stays out of git. Keep test MP3s there.
- Logs go in the scratchpad folder. Delete old logs when the user asks, and keep only the current run.
- Commit and push only when the user asks. Commit messages are plain text with no Claude or Anthropic attribution.
- Deleting files needs the user's confirmation, as do replacements that remove the old copy.

## Things that were removed on purpose

- Lyrics embedding (LRCLIB and YouTube Music lyrics) and `mutagen`. The car head unit did not show lyrics from either.
- M3U playlists. The head unit does not support them.
- Scheduled or automatic sync. The user declined scheduling.

## Car head unit notes

- The USB stick must be FAT32 with an MBR partition table, named "car drive".
- The head unit shuffles everything on the stick, not one folder. Use a stick per mix if that matters.
- Avoid putting macOS `._` files and hidden folders on the stick.

## Working with the user

- They read progress through the log, so keep the log links current.
- Give plain answers and short status updates. Say clearly what changed and what is still pending.
- When a fix is wrong, check the live behaviour before saying it works. Test with the real track when possible.
