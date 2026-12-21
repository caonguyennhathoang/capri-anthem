[English](README.md) · [Tiếng Việt](README.vi.md)

# Capri Anthem

A self-hosted Discord music bot by Shadrowsily, built with Python for Raspberry Pi 5. Play music from YouTube in a voice channel, manage playback from the bot's message, save playlists and earn listening XP.

The Discord interface and in-app help are currently in Vietnamese.

## Play music in Discord

1. Join a voice channel and use `/play query:…`. Paste a single YouTube video URL to queue it directly, or search for a song or artist and choose a result.
2. Use the playback buttons to pause, resume, skip, stop, inspect the queue, repeat a track or save it to a playlist.
3. Open `/rank` for your level, XP, listening time and request count. Use `/help` for commands and XP rules.

| Command | Purpose |
| --- | --- |
| `/play query:…` | Search for a track or add a single YouTube video |
| `/random keyword:lofi count:5` | Add 1–10 random tracks matching a search |
| `/queue` | View the current track and upcoming songs |
| `/pause`, `/resume`, `/skip`, `/stop` | Control playback. Stopping also clears the queue |
| `/join`, `/leave` | Connect to or leave your voice channel |
| `/rank [member]`, `/leaderboard`, `/frames` | View profiles, the server's top 10 listeners and frame unlocks |

The queue holds up to 100 pending tracks. Direct playback accepts individual YouTube videos. Personal and public playlists use the commands below.

The bot leaves after one minute in an empty voice channel, or after ten minutes without playback and with an empty queue. It posts the reason in the channel that most recently requested a connection or playback.

## Personal and public playlists

- Create a playlist with `/playlist create name:…`. Save a playing track with **Lưu vào playlist**, or open `/playlist info` and choose **Thêm bài hát** to add a URL without playing it.
- In `/playlist info`, the owner can reorder and remove tracks. Use `/playlist delete name:…` to remove a playlist.
- New playlists are private. Use `/playlist visibility` to make one public and `/playlist public` to find public playlist IDs.
- Use `/playlist play name name:…` for your own playlist, or `/playlist play public public_id:…` for a shared playlist. The `order` option selects saved order or shuffle.

## Listening XP and Capri Hack

| Activity | XP |
| --- | --- |
| Eligible listening in the same voice channel, without deafening | 10 XP per minute |
| Successfully request a track through `/play` or playlist playback | +2 XP per track for the requester |
| Requester listens to a regular track from the start through its natural end | +5 XP |
| Listen to tracks selected by `/random` | Listening-time XP |
| Be present and able to hear when a Capri Hack track ends naturally | +200 XP in addition to listening-time XP |

Leaving, deafening or pausing stops listening-time XP. XP and leaderboards are stored separately for each Discord server. Equip an unlocked title in `/rank` and browse upcoming frames with `/frames`.

**Capri Hack** can insert a surprise track after a song ends naturally. When eligible, the bot has a 30% chance to look for a track matching the most recent regular song's artist and style. A successful selection starts a 15-minute cooldown. A suitable track plays before the remaining queue. The bot filters out alternate uploads of recent and queued songs. It skips the event if it cannot find a suitable track.

## Run on Linux or Raspberry Pi OS

You need Python 3.13, FFmpeg on `PATH` and DejaVu Sans as a fallback font for rendered cards. Place a Deno executable for your system architecture at `bin/deno` and make it executable.

Create a bot application in the Discord Developer Portal. Invite it with the `bot` and `applications.commands` scopes. Grant **View Channel**, **Send Messages**, **Connect** and **Speak**, plus **Embed Links** and **Attach Files** for the complete controls and rank cards.

~~~bash
git clone https://github.com/caonguyennhathoang/capri-anthem.git ~/capri-anthem
cd ~/capri-anthem
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
bash anthem configure
.venv/bin/python bot.py
~~~

The configuration command prompts for the Discord token and stores it at `~/.config/capri-anthem/token`. Keep that file outside Git and never paste the token into issues or logs. Once the bot is online, join a voice channel and try `/help` followed by `/play`.

### Run as a user service

From `~/capri-anthem`, stop any foreground bot instance before starting the service.

~~~bash
install -Dm644 capri-anthem.service ~/.config/systemd/user/capri-anthem.service
systemctl --user daemon-reload
bash anthem start
bash anthem status
~~~

Use `bash anthem logs` to inspect the log and `bash anthem stop` to stop the service.

## Source layout

| File | Responsibility |
| --- | --- |
| [bot.py](bot.py) | Discord connection, guild commands and voice lifecycle |
| [music.py](music.py) | Per-server queues, search, audio playback, controls and Capri Hack |
| [playlists.py](playlists.py) | SQLite playlists, editing permissions and sharing IDs |
| [levels.py](levels.py) | Listening time, XP, equipped titles and rankings |
| [rank_card.py](rank_card.py), [leaderboard_card.py](leaderboard_card.py), [rank_titles.py](rank_titles.py) | Pillow cards, leaderboards and frames |
| [help_ui.py](help_ui.py) | Discord help and XP explanations |

yt-dlp downloads audio to temporary storage and FFmpeg prepares it for Discord voice. Playlists store URLs and track metadata. SQLite databases and logs live in `~/.local/state/capri-anthem/` on the host.

Run local tests with `.venv/bin/python -m unittest discover -v`.

## License

Project source and documentation are available under the [MIT License](LICENSE). Dependencies retain their own licenses. Rank cards include fallback decorations so the public source works without the private character-art collection.
