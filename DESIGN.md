# Rhythm (Linux)

A native Linux music library and player. Not affiliated with or derived from Apple.

## Clean-room rules
- Code is written from public documentation (GTK, GStreamer, mutagen, Python stdlib) and our own design.
- Do not decompile, disassemble, or inspect Apple's binaries (including iTunes for Windows).
- Do not copy Apple artwork, icons, strings, or layout assets. Use generic system icons only.
- The playlist file format is our own JSON format (see `playlists.py`), not a copy of any Apple format.

## Milestone 1 (done)
- Scan a music folder for audio files; read tags with mutagen (fall back to the filename).
- Searchable track list.
- Playlists: create, delete, add tracks, remove tracks; saved as JSON.
- Playback via GStreamer `playbin`: play, pause/resume, stop, previous, next, auto-advance.

## Milestone 2 (done)
- Settings saved to `~/.config/rhythm-linux/settings.json` (last music folder used when `--music-dir` is not given).
- Progress bar with elapsed/total time and click-to-seek.
- Play/pause state tracked by the player, not inferred from GStreamer.

## Milestone 3 (done)
- Sort the library by artist, album, title, or file name (library view only; playlists keep their order).
- Album art: embedded cover (ID3 APIC, MP4 covr, FLAC pictures) shown in the footer while playing.
- Drag and drop: drop a folder to make it the music folder (saved); drop audio files to add them for this session.

## Milestone 4 (done)
- Library scan runs on a background thread; results are ignored if a newer scan has started.
- Track rows are added in batches of 250, so large libraries load without freezing the window.
- Application launcher entry: `~/.local/share/applications/rhythm-linux.desktop`.

## Milestone 5 (done)
- Shuffle (toggle) and repeat (off → all → one) in the footer.
- Playback order lives in `rhythm_linux/queue.py`, separate from the GTK code, so it's unit-tested.
- Turning shuffle on keeps the current track playing first; repeat-all reshuffles on each pass.

## Milestone 6 (done)
- Volume slider (0–100%) and mute toggle in the footer; the level is saved in settings and restored on launch.
- Mute stays on across track changes; moving the slider unmutes.

## Milestone 7 (done)
- Playlists can be reordered with Move up / Move down.
- Dropped files, shuffle, repeat and volume are remembered between launches (`settings.json`).
- Keyboard shortcuts: Space play/pause, Ctrl+F search, Ctrl+Left/Right previous/next, S shuffle, R repeat, M mute. Letter keys are ignored while a text field has focus.

## Milestone 8 (done)
- Albums and Artists views in the sidebar. Each group shows its track count; activating a group plays all of its tracks.
- Grouping lives in `library.group_tracks` (unit-tested). Blank album or artist values are grouped as "Unknown".
- Search filters group names in these views.

## Milestone 9 (done)
- Ratings (0–5 stars) chosen from a dropdown for the selected track. Each track row shows its stars and play count.
- Play count and last-played time are recorded each time a track starts.
- Stored in `stats.json` in the data folder, separate from playlists. Store logic is in `rhythm_linux/stats.py` (unit-tested).
- Sorting by rating and by play count is available in the sort dropdown ("Rating" and "Most played", highest first).

## Milestone 10 (done)
- "Up Next" in the sidebar lists the tracks queued after the current one, in play order.
- Activating a row in Up Next jumps to that track and keeps the rest of the queue.
- With Up Next selected, the Remove and Move up/down buttons remove or reorder queued tracks. Removed tracks stay out of the queue on repeat-all wraps.
- Queue logic is `PlaybackQueue.upcoming()` and `jump()` (unit-tested). Up Next refreshes when the track changes.

## Milestone 11 (done)
- Playlists can be renamed. Select a playlist, type the new name in the "Rename selected playlist" field, and press Enter. Duplicate or empty names are refused with a message.
- Rename keeps the playlist's tracks and its place in the file (`PlaylistStore.rename`, unit-tested).

## Milestone 12 (done)
- Playlists can be exported to M3U (`#EXTM3U` with absolute paths) and imported from M3U. M3U is a plain-text open format.
- Import resolves relative entries against the file's folder, skips files that are missing, and reports how many were skipped. Store logic is `PlaylistStore.export_m3u` and `import_m3u` (unit-tested).

## Milestone 13 (done)
- The playlist and rating buttons above the track list wrap onto more lines in a narrow window, so none run off the edge. Checked with a screenshot in a tiled Hyprland window.

## Milestone 14 (done)
- Gapless playback: the next track in Up Next is handed to GStreamer before the current one ends (playbin `about-to-finish`), so there is no silence between tracks.
- The GStreamer thread only sets the URI. The queue, now-playing display and play count update on the GTK main loop.
- Repeat-one and the end of the list use the normal end-of-stream path. Changes to the queue, shuffle or repeat re-prepare the next track.
- Checked headlessly with three real files (MP3, FLAC, M4A): the second and third tracks started without a second `play_file` call, and playback stopped at the end of the queue.

## Milestone 15 (done)
- Equalizer: a preset dropdown in the header bar with Flat, Bass boost, Treble boost and Vocal. The choice is saved in `settings.json`.
- Ten-band GStreamer `equalizer-10bands` is set as the playbin audio filter. If the element is missing, playback still works and the dropdown reports that the equalizer is unavailable.
- Preset values are in `rhythm_linux/equalizer.py` (unit-tested). Checked headlessly: saved preset applied at startup, dropdown change applied and saved, playback continued.

## Milestone 16 (done)
- Crossfade: a header bar dropdown with Off, 3 s, 6 s and 10 s. The choice is saved in `settings.json` (`crossfade`, seconds, clamped to 0–12).
- The player has two playbins. During a fade, the next track starts in the idle one while the current one fades out (`crossfade_levels` in `player.py`, unit-tested). Each bin has its own equalizer and mute state, so the equalizer and mute stay correct during the overlap.
- A fade starts when the remaining time is within the crossfade length. Tracks no longer than twice the crossfade length are handed off gaplessly instead.
- When crossfade is on, the gapless `about-to-finish` hand-off is deferred to the fade for tracks long enough to fade, because playbin fires that signal about one second before the end.
- Checked headlessly with two 3 s tones and a 1 s fade: volumes moved through the fade (about 1.0/0.0 to 0.3/0.7), `play_file` ran once, and the queue advanced. Gapless with crossfade off still passes.

## Milestone 17 (done)
- Filter dropdown next to the search box: All tracks, Rated 1+ stars, Rated 3+ stars, Rated 5 stars, Never played. It applies to the library and to playlists, and combines with search and sort.
- Filter logic is `filter_by_stats` in `stats.py` (unit-tested). Checked headlessly with rated and unrated test files: the filtered list and the visible rows matched.
- A play or a rating change re-runs an active filter, so a track that no longer matches leaves the list. Group views (Albums, Artists) are not filtered.

## Milestone 18 (done)
- "Export shown to folder…" copies the tracks in the current list (after search and filter) into a folder you choose. It works for the library, playlists, Up Next and the iPhone view. Group views (Albums, Artists) have no files to export.
- Copies keep their file names and never overwrite: a clash becomes `name (2).ext`. Copying runs on a worker thread; the status line reports how many copied and any failures. Logic is `rhythm_linux/export.py` (unit-tested). Checked headlessly: search narrowed the list to two tracks and exactly those two were copied.
- This is the Linux-side step for getting music to the phone.

## Milestone 19 (done)
- "Send shown to phone" sends the tracks in the current list to the first paired phone, using KDE Connect (`kdeconnect-cli --share`, one file at a time). Logic is `rhythm_linux/phone_send.py` (unit-tested with a stubbed `kdeconnect-cli`).
- Files arrive in the folder KDE Connect saves to on the phone, not in Apple Music. Checked on a real phone: a 10 MB FLAC was received and plays.
- Sending runs on a worker thread. The status line reports how many were sent and any failure, including "No paired phone" when nothing is paired.
- Only the sending direction is built. Nothing is read from the phone's storage.

## Since Milestone 19
- Startup check for `ifuse`, `ideviceinfo` and `kdeconnect-cli`; a missing tool is named in the status bar and in the phone action that needs it (`phone_tools.py`).
- Phone reads give up after 60 s (`PHONE_READ_TIMEOUT_S`) with "The phone did not answer", and the mount is released in the background.
- Library and tag readers catch specific errors only (`library.py`). Damaged `settings.json`, `playlists.json` or `stats.json` is moved to `.json.bak` and the app starts with defaults. A file that could not be read or backed up is not overwritten by a later save unless it is first preserved as `.json.bak`; if that fails, the save fails and leaves the file in place.
- Warnings and errors go to `rhythm-linux.log` in the data folder (rotated at 1 MB, 3 kept). `--version` prints the version from `rhythm_linux/__init__.py`.
- The track list is a virtualised `Gtk.ListView`. Search waits 250 ms after typing stops.
- Icon-only controls, sliders, drop-downs and album art have accessible names (`_named()` in `ui.py`).
- Data locations and reset steps are in `README.md`. The app makes no network calls except KDE Connect on the local network.

## Later
- iPhone sync (see below). Paused until there is music on the phone or computer to test with.

## iPhone sync status
- Phone is paired and readable via libimobiledevice and `ifuse` (read-only). `usbmuxd` is running.
- The phone currently has no music files, so there is nothing to test a transfer with.
- Read-only browse (`rhythm_linux/iphone.py`): `python3 -m rhythm_linux.iphone` prints the connected phone and its audio files. It mounts with `ifuse -o ro` in `~/.cache/rhythm-linux/iphone-mount` and unmounts afterwards. Listing ignores symlinks and stops at depth 6 (unit-tested). Nothing writes to the phone.
- Sidebar entry "iPhone (read-only)": selecting it mounts the phone read-only on a worker thread and lists its audio files (file name, folder). Activating a file plays the list from that point, read straight from the read-only mount. Play counts are keyed by device and file (`iphone:<UDID>:<path on the phone>`), not by mount path, so they survive a remount. The mount is released when the window closes or the app quits, and a mount still in progress at quit is waited for first. Checked headlessly: the real phone reports 0 files; fake files render and the search filters them; a real MP3/FLAC from the mount plays with the footer advancing and leaves no mount behind.
- Decided: no writes to `iTunes_Control` or Apple's music database. Option 2 (copy into a file-sharing app) is the next candidate if we want the phone to receive files.
