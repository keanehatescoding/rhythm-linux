"""Per-track rating (0-5 stars), play count, and last-played time, stored as JSON.

File format: {"/abs/path/one.mp3": {"rating": 4, "plays": 12, "last_played": "2026-11-04T15:02:00"}, ...}
"""
from __future__ import annotations

import json
import logging
import os
import shutil
from datetime import datetime
from pathlib import Path

log = logging.getLogger("rhythm_linux")

MAX_RATING = 5


class TrackStats:
    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self._stats: dict[str, dict] = {}
        # True while an existing file's contents were not loaded (unreadable, or the
        # backup of a damaged file failed) and the original is not preserved yet.
        # save() must preserve it first -- or fail, leaving it in place.
        self._unloaded_file = False

    def load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("top level must be an object")
            self._stats = {str(k): dict(v) for k, v in data.items() if isinstance(v, dict)}
            self._unloaded_file = False
        except FileNotFoundError:
            self._stats = {}
            self._unloaded_file = False
        except OSError as exc:
            # Unreadable for another reason (permissions, the path is a directory, ...):
            # start with defaults instead of crashing at startup. The next save
            # preserves the original first, or fails without replacing it.
            log.warning("could not read stats from %s: %s; using defaults", self.path, exc)
            self._stats = {}
            self._unloaded_file = True
        except (ValueError, TypeError):
            # Keep the unreadable file as a backup rather than overwriting it.
            try:
                os.replace(self.path, self.path.with_suffix(".json.bak"))
            except OSError as exc:
                log.warning("could not back up damaged stats file %s: %s; using defaults",
                            self.path, exc)
                self._unloaded_file = True
            else:
                self._unloaded_file = False
            self._stats = {}

    def _preserve_unloaded_file(self) -> None:
        """Copy the not-loaded original file to .json.bak before save() replaces it.

        Raises OSError (leaving the original in place) if it cannot be preserved.
        """
        if not os.path.lexists(self.path):
            self._unloaded_file = False  # nothing left to preserve
            return
        backup = self.path.with_suffix(".json.bak")
        tmp_backup = self.path.with_suffix(".json.bak.tmp")
        try:
            try:
                os.unlink(tmp_backup)
            except FileNotFoundError:
                pass
            shutil.copyfile(self.path, tmp_backup)
            os.replace(tmp_backup, backup)
        except OSError as exc:
            try:
                os.unlink(tmp_backup)
            except OSError:
                pass
            log.warning("could not back up unread stats file %s to %s: %s; "
                        "refusing to overwrite it", self.path, backup, exc)
            raise
        self._unloaded_file = False

    def save(self) -> None:
        if self._unloaded_file:
            self._preserve_unloaded_file()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self._stats, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def rating(self, track_path: str) -> int:
        try:
            return max(0, min(MAX_RATING, int(self._stats.get(track_path, {}).get("rating", 0))))
        except (TypeError, ValueError, OverflowError):
            return 0

    def plays(self, track_path: str) -> int:
        try:
            return max(0, int(self._stats.get(track_path, {}).get("plays", 0)))
        except (TypeError, ValueError, OverflowError):
            return 0

    def last_played(self, track_path: str) -> str:
        value = self._stats.get(track_path, {}).get("last_played", "")
        return value if isinstance(value, str) else ""

    def set_rating(self, track_path: str, stars: int) -> None:
        """Set 0 (no rating) to MAX_RATING stars. Values outside that range are clamped."""
        stars = max(0, min(MAX_RATING, int(stars)))
        entry = self._stats.setdefault(track_path, {})
        entry["rating"] = stars
        self.save()

    def record_play(self, track_path: str, when: datetime | None = None) -> None:
        when = when or datetime.now()
        entry = self._stats.setdefault(track_path, {})
        try:
            plays = max(0, int(entry.get("plays", 0)))
        except (TypeError, ValueError, OverflowError):
            plays = 0
        entry["plays"] = plays + 1
        entry["last_played"] = when.isoformat(timespec="seconds")
        self.save()


STATS_SORTS = ("Rating", "Most played")


def sort_by_stats(tracks, stats: TrackStats, by: str) -> list:
    """Sort by rating or play count, highest first. Ties fall back to artist, then title."""
    if by == "Rating":
        def key(t):
            return (-stats.rating(t.play_key), t.artist.lower(), t.title.lower(), t.path)
    elif by == "Most played":
        def key(t):
            return (-stats.plays(t.play_key), t.artist.lower(), t.title.lower(), t.path)
    else:
        raise ValueError(f"not a stats sort: {by!r}")
    return sorted(tracks, key=key)


FILTERS = ("All tracks", "Rated 1+ stars", "Rated 3+ stars", "Rated 5 stars", "Never played")
_MIN_RATING_FOR_FILTER = {"Rated 1+ stars": 1, "Rated 3+ stars": 3, "Rated 5 stars": 5}


def filter_by_stats(tracks, stats: TrackStats, choice: str) -> list:
    """Keep tracks matching a rating or play-count filter from FILTERS. 'All tracks' keeps everything."""
    if choice == "All tracks":
        return list(tracks)
    if choice == "Never played":
        return [t for t in tracks if stats.plays(t.play_key) == 0]
    if choice in _MIN_RATING_FOR_FILTER:
        minimum = _MIN_RATING_FOR_FILTER[choice]
        return [t for t in tracks if stats.rating(t.play_key) >= minimum]
    raise ValueError(f"not a stats filter: {choice!r}")
