# NetEase Free Likes

[简体中文](README.md) · English

Listen to your liked songs on repeat without one-minute previews interrupting the queue. This Windows tool creates **我喜欢的音乐（免费版）** (“Liked Songs – Free Edition”), a private playlist on your NetEase Cloud Music account. It keeps songs that NetEase marks as free to play in full, in the same order as your likes.

Keep liking and unliking songs as usual, including on your phone. The tool reads your original likes and only writes to the private playlist it creates. It uses track IDs and playback permissions without downloading audio.

## Get started

You need 64-bit Windows, Python 3.10 or later, Windows PowerShell 5.1, and the Microsoft Edge WebView2 Runtime. Download or clone this repository into a folder you plan to keep. Open PowerShell in that folder.

### 1. Install the dependency and sign in

```powershell
python -m pip install -r requirements.txt
python login.py
```

Sign in to NetEase Cloud Music on its official website in the window that opens. Use the account whose likes you want to sync. The window closes once it receives your sign-in session.

### 2. Preview and create the playlist

```powershell
python sync.py
```

The preview shows how many songs qualify and how many would be added or removed. To apply the changes, run the following command.

```powershell
python sync.py --sync
```

Open **我喜欢的音乐（免费版）** in NetEase Cloud Music and start playback from that playlist. An existing queue may still contain previews from your original likes.

### 3. Turn on automatic sync

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\schedule.ps1 install
```

Windows Task Scheduler runs the sync every 30 minutes while you are signed in to Windows. The computer needs an internet connection. You can close the NetEase desktop app. The task runs locally and needs no GitHub credentials or GitHub Actions.

## Everyday use

The playlist name, shortcuts, and status messages are in Chinese.

| What you want to do | How to do it |
| --- | --- |
| Sync now | Double-click [立即同步.cmd](立即同步.cmd) in the project folder. |
| Renew an expired session | Double-click [重新登录.cmd](重新登录.cmd) and sign in with the same account. A sync follows automatically. |
| Check the last result | Paste `%LOCALAPPDATA%\NeteaseFreeLikes\status.txt` into the File Explorer address bar. |

**Make edits in your original likes.** Each sync restores the filtered playlist and its order. It may remove songs added manually to the copy. Renaming the copy or making it public stops synchronization. If you already have a playlist with the same name, the tool leaves it alone and asks you to rename it.

## Manage the scheduled task

The task uses absolute paths. Before moving the project folder, remove the task, then run the install command again from the new location.

```powershell
# Check the last result and next scheduled run
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\schedule.ps1 status

# Stop automatic sync and keep the playlist
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\schedule.ps1 remove

# Run the offline tests
python -m unittest -v
```

## How tracks are selected

1. The tool cross-checks the playlist's track IDs against the account's likes. It reads track details in batches so that songs beyond the first 1,000 are included. NetEase may omit personal cloud uploads from the displayed count.
2. Both fee flags must be `0` or `8`. A track also needs a normal status, a playable bitrate, and evidence of a free audio quality. Songs that require VIP only for downloads or higher-quality audio can stay.
3. Each run checks permissions again. It adds newly eligible tracks and removes unliked, paid-only, or unavailable tracks from the copy. If the source data is incomplete or no tracks qualify, it stops before writing. After changes, it reads back the playlist to verify membership and order.

Availability reflects the permissions NetEase reports at sync time. Licensing, web endpoints, and session validity can change.

## Privacy

On first sign-in, the tool downloads a pinned Microsoft WebView2 SDK package from NuGet, verifies its SHA-256 hash, and extracts three DLLs. A dedicated InPrivate window handles sign-in. Windows DPAPI encrypts the session for the current Windows user.

The session, playlist binding, status report, and sign-in components stay in `%LOCALAPPDATA%\NeteaseFreeLikes`. Keep that folder private. The tool checks the account, playlist ID, name, type, and privacy setting before updating the copy.
