"""Playlists stored as JSON: {"Name": ["/abs/path/one.mp3", ...], ...}."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from urllib.parse import unquote, urlsplit

log = logging.getLogger("rhythm_linux")


class PlaylistStore:
    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self._playlists: dict[str, list[str]] = {}

    def load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("top level must be an object")
            playlists = {}
            for name, paths in data.items():
                if not isinstance(paths, list):
                    raise ValueError("playlist entries must be lists")
                playlists[str(name)] = [str(p) for p in paths]
            self._playlists = playlists
        except FileNotFoundError:
            self._playlists = {}
        except OSError as exc:
            # Unreadable for another reason (permissions, the path is a directory, ...):
            # start with defaults instead of crashing at startup.
            log.warning("could not read playlists from %s: %s; using defaults", self.path, exc)
            self._playlists = {}
        except (ValueError, TypeError):
            # Keep the unreadable file as a backup rather than overwriting it.
            try:
                os.replace(self.path, self.path.with_suffix(".json.bak"))
            except OSError as exc:
                log.warning("could not back up damaged playlists file %s: %s; using defaults",
                            self.path, exc)
            self._playlists = {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self._playlists, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def names(self) -> list[str]:
        return sorted(self._playlists, key=str.lower)

    def tracks(self, name: str) -> list[str]:
        return list(self._playlists[name])

    def create(self, name: str) -> None:
        name = name.strip()
        if not name:
            raise ValueError("playlist name is empty")
        if name in self._playlists:
            raise ValueError(f"playlist {name!r} already exists")
        self._playlists[name] = []
        try:
            self.save()
        except OSError:
            del self._playlists[name]
            raise

    def delete(self, name: str) -> None:
        removed = self._playlists.pop(name)
        try:
            self.save()
        except OSError:
            self._playlists[name] = removed
            raise

    def rename(self, old: str, new: str) -> None:
        new = new.strip()
        if not new:
            raise ValueError("playlist name is empty")
        if new == old:
            return
        if new in self._playlists:
            raise ValueError(f"playlist {new!r} already exists")
        # Rebuild the dict so the playlist keeps its place in the file.
        previous = self._playlists
        self._playlists = {(new if name == old else name): paths
                           for name, paths in self._playlists.items()}
        try:
            self.save()
        except OSError:
            self._playlists = previous
            raise

    def add_track(self, name: str, path: str) -> None:
        items = self._playlists[name]
        items.append(path)
        try:
            self.save()
        except OSError:
            items.pop()
            raise

    def remove_track(self, name: str, index: int) -> None:
        items = self._playlists[name]
        if not (0 <= index < len(items)):
            raise IndexError(index)
        removed = items.pop(index)
        try:
            self.save()
        except OSError:
            items.insert(index, removed)
            raise

    def export_m3u(self, name: str, dest: str | os.PathLike) -> None:
        """Write a playlist as a plain M3U file with absolute paths.

        Raises ValueError, writing nothing, if a path contains a line break.
        """
        tracks = self._playlists[name]
        # M3U is one entry per line, so such a path would be read back as several.
        if any(track.splitlines() != [track] for track in tracks):
            raise ValueError("a file name contains a line break, which M3U cannot store")
        lines = ["#EXTM3U"] + tracks
        Path(dest).write_text("\n".join(lines) + "\n", encoding="utf-8")

    def import_m3u(self, src: str | os.PathLike, name: str | None = None) -> int:
        """Create a playlist from an M3U file. Relative entries are resolved against the file's folder.

        Entries may also be file:// URIs. Entries whose files do not exist are skipped.
        Returns how many were skipped.
        """
        src = Path(src)
        name = (name or src.stem).strip()
        if not name:
            raise ValueError("playlist name is empty")
        if name in self._playlists:
            raise ValueError(f"playlist {name!r} already exists")
        tracks, skipped = [], 0
        # utf-8-sig drops the byte order mark many Windows tools put before the first line.
        for raw in src.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            path = _entry_path(line)
            if path is None:
                skipped += 1
                continue
            if not path.is_absolute():
                path = src.parent / path
            if path.is_file():
                tracks.append(str(path))
            else:
                skipped += 1
        self._playlists[name] = tracks
        try:
            self.save()
        except OSError:
            del self._playlists[name]
            raise
        return skipped

    def move_track(self, name: str, index: int, delta: int) -> int:
        """Move one entry up (delta=-1) or down (delta=+1). Returns the entry's new index."""
        items = self._playlists[name]
        target = index + delta
        if not (0 <= index < len(items) and 0 <= target < len(items)):
            return index
        items[index], items[target] = items[target], items[index]
        try:
            self.save()
        except OSError:
            items[index], items[target] = items[target], items[index]
            raise
        return target


def _entry_path(line: str) -> Path | None:
    """The path an M3U entry names: a plain path, or a local file:// URI. None for other URLs."""
    if not line.lower().startswith("file://"):
        return Path(line)
    try:
        parts = urlsplit(line)
    except ValueError:
        return None  # malformed, e.g. a bad bracketed host
    if parts.netloc.lower() not in ("", "localhost"):
        return None  # a file on another host
    try:
        # Replacing bad bytes with U+FFFD could name a different, existing file.
        return Path(unquote(parts.path, errors="strict"))
    except UnicodeDecodeError:
        return None
