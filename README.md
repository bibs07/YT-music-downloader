# 🚗 YT Music Downloader

This script lets you download a single YouTube/YT Music video as an MP3 or grab an entire playlist in one go. It’s built to handle batches: a YouTube Music SuperMix gives you up to 50 songs per run, so run it again later to pick up new ones.

## 🛠️ System Requirements

Before setting up the Python environment, ensure these system-level dependencies are installed on your macOS.

1. External Dependencies
   - FFmpeg: Handles the conversion of video streams into high-quality MP3s.
   - Node.js (via NVM): Required for yt-dlp to solve YouTube's "n-challenge" JavaScript signatures.
   - uv: Manages the Python version and dependencies.

   ```Bash

   # Install Homebrew (if not present)

   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

   # Install FFmpeg and uv

   brew install ffmpeg uv

   # Install NVM and Node.js

   brew install nvm
   mkdir ~/.nvm
   nvm install node
   nvm use node
   ```

## 🚀 Installation & Provisioning

Follow these steps in order to set up the environment and authorize the necessary downloader components.

1.  Install dependencies

    `uv` reads `pyproject.toml`, creates `.venv/` and installs everything pinned in `uv.lock`. No manual venv activation is needed.

    ```Bash
    uv sync
    ```

2.  Update to the pre-release yt-dlp build

    YouTube frequently rolls out changes that break unauthenticated guest playlist pagination (often capping scans at 105 tracks). Re-lock yt-dlp to its latest pre-release so the newest pagination patches are active, then sync:

    ```Bash
    uv lock --upgrade-package yt-dlp --prerelease allow
    uv sync
    ```

3.  Provision Remote Components (Crucial)

    YouTube frequently updates its signature algorithms. You must explicitly authorize the external JavaScript solver and clear the local cache to ensure a clean handshake.

    ```Bash
    # Download and trust the EJS solver
    uv run yt-dlp --remote-components ejs:github --update

    # Clear stale session data
    uv run yt-dlp --rm-cache-dir
    ```

## 📖 Usage

- Launch the Orchestrator:

  ```Bash
  uv run main.py
  ```

- Choose the output folder with `-o` / `--output` (default: `downloads/`). The folder is created if it doesn't exist:

  ```Bash
  uv run main.py --output claude-downloads
  ```

- Private playlists and your Supermix: pass `-b` / `--browser` with the browser you're signed into to YouTube (e.g. `chrome`). yt-dlp reads the login cookies from that browser. Only do this for your own account and personal use, as it goes against YouTube's terms:

  ```Bash
  uv run main.py --browser chrome
  ```

- Or use a cookies file: while signed in to YouTube, export your cookies with a browser extension such as "Get cookies.txt LOCALLY", save the file as `cookies.txt` in the project folder (it's gitignored), then run:

  ```Bash
  uv run main.py --cookies cookies.txt
  ```

  The cookies file is your login session. Don't share it or commit it.

- Input URL: Paste a YouTube Music Playlist or Song URL when prompted.

- Guest Mode Logic: Without cookies, the script uses the ios and android client signatures to avoid the "Access Error" blocks common on desktop web requests.

- Logged-in Mode Logic: With `-c` or `-b`, the script uses the `web_music` client instead, because the ios and android clients ignore login cookies.

- Idempotency Check: Before downloading, the script checks the output folder for the expected filename (`Artist - Title.mp3`). Tracks already there are skipped, so re-running only downloads new tracks. Renaming a file makes the script download that track again.

## 📁 USB Formatting Guide

- For maximum compatibility with vehicle infotainment systems, use Disk Utility with these settings:

      Format: MS-DOS (FAT) / FAT32
      Scheme: Master Boot Record (MBR)

- File Sanitization: The script automatically strips illegal characters (\ / \* ? : " < > |) to ensure seamless writes to the FAT32 filesystem.

## 🔧 Technical Overview

- Metadata Tagging: yt-dlp's FFmpeg postprocessors write ID3 tags (Title, Artist) and embed Album Art.

- YouTube Music Version: Playlists often point to the music video or official audio upload of a song. Before downloading, the script searches YouTube Music and downloads the matching version. A result matches when its song name and artist match the track, so length is not checked (music videos often run longer than the audio). The script prefers the original: results with remix, cover, live, acoustic, karaoke or similar words in their names are skipped, unless the track name has that word too. If nothing matches, it downloads the video version.

- Filenames: HTML codes in YouTube titles (such as `&amp;`) are decoded to the real character, and repeated names in an artist list are removed (`A, B, A` becomes `A, B`).


- Image Processing: Thumbnails are converted to .jpg (via FFmpeg) for legacy car display compatibility.

- Retries: Each track gets three attempts, with a short pause between them. YouTube sometimes returns an incomplete format list, which fails with "Requested format is not available".

- Failure Tolerance: Wrapped in try/except blocks so that DRM-protected or restricted tracks are logged as 🚫 FAILED without interrupting the playlist queue. The run ends with a summary of done, skipped and failed tracks.

## Pro-Tip & Troubleshooting

- Playlist Capping at 100-105 Songs: If the scanning phase truncates your mix, YouTube has likely updated its guest session continuation tokens again. Drop back into your terminal and re-lock to the newest pre-release build:

  ```Bash
  uv lock --upgrade-package yt-dlp --prerelease allow
  uv sync
  ```

- Music Premium only tracks: Some tracks are available only to Music Premium members. Without a signed-in Premium account, they fail with "only available to Music Premium members". Use `--cookies` with a Premium account for these.

- Wave of 🚫 FAILED Messages: If you experience a sudden wave of 🚫 FAILED messages, it usually means your IP has been throttled. Running `uv run yt-dlp --rm-cache-dir` again or switching your network/VPN usually resolves the handshake block.

## ⚖️ Disclaimer

This project was created for educational purpose. Please use it responsibly and in compliance with YouTube's Terms of Service.
