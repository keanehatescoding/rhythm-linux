"""Playlists stored as JSON: {"Name": ["/abs/path/one.mp3", ...], ...}."""
from __future__ import annotations

import json
import logging
import os
import shutil
from pathlib import Path

log = logging.getLogger("rhythm_linux")


class PlaylistStore:
    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self._playlists: dict[str, list[str]] = {}
        # True while an existing file's contents were not loaded (unreadable, or the
        # backup of a damaged file failed) and the original is not preserved yet.
        # save() must preserve it first -- or fail, leaving it in place.
        self._unloaded_file = False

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
            self._unloaded_file = False
        except FileNotFoundError:
            self._playlists = {}
            self._unloaded_file = False
        except OSError as exc:
            # Unreadable for another reason (permissions, the path is a directory, ...):
            # start with defaults instead of crashing at startup. The next save
            # preserves the original first, or fails without replacing it.
            log.warning("could not read playlists from %s: %s; using defaults", self.path, exc)
            self._playlists = {}
            self._unloaded_file = True
        except (ValueError, TypeError):
            # Keep the unreadable file as a backup rather than overwriting it.
            try:
                os.replace(self.path, self.path.with_suffix(".json.bak"))
            except OSError as exc:
                log.warning("could not back up damaged playlists file %s: %s; using defaults",
                            self.path, exc)
                self._unloaded_file = True
            else:
                self._unloaded_file = False
            self._playlists = {}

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
            log.warning("could not back up unread playlists file %s to %s: %s; "
                        "refusing to overwrite it", self.path, backup, exc)
            raise
        self._unloaded_file = False

    def save(self) -> None:
        if self._unloaded_file:
            self._preserve_unloaded_file()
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
        self.save()

    def delete(self, name: str) -> None:
        del self._playlists[name]
        self.save()

    def rename(self, old: str, new: str) -> None:
        new = new.strip()
        if not new:
            raise ValueError("playlist name is empty")
        if new == old:
            return
        if new in self._playlists:
            raise ValueError(f"playlist {new!r} already exists")
        # Rebuild the dict so the playlist keeps its place in the file.
        self._playlists = {(new if name == old else name): paths
                           for name, paths in self._playlists.items()}
        self.save()

    def add_track(self, name: str, path: str) -> None:
        self._playlists[name].append(path)
        self.save()

    def remove_track(self, name: str, index: int) -> None:
        del self._playlists[name][index]
        self.save()

    def export_m3u(self, name: str, dest: str | os.PathLike) -> None:
        """Write a playlist as a plain M3U file with absolute paths."""
        lines = ["#EXTM3U"] + self._playlists[name]
        Path(dest).write_text("\n".join(lines) + "\n", encoding="utf-8")

    def import_m3u(self, src: str | os.PathLike, name: str | None = None) -> int:
        """Create a playlist from an M3U file. Relative entries are resolved against the file's folder.

        Entries whose files do not exist are skipped. Returns how many were skipped.
        """
        src = Path(src)
        name = (name or src.stem).strip()
        if not name:
            raise ValueError("playlist name is empty")
        if name in self._playlists:
            raise ValueError(f"playlist {name!r} already exists")
        tracks, skipped = [], 0
        for raw in src.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            path = Path(line)
            if not path.is_absolute():
                path = src.parent / path
            if path.is_file():
                tracks.append(str(path))
            else:
                skipped += 1
        self._playlists[name] = tracks
        self.save()
        return skipped

    def move_track(self, name: str, index: int, delta: int) -> int:
        """Move one entry up (delta=-1) or down (delta=+1). Returns the entry's new index."""
        items = self._playlists[name]
        target = index + delta
        if not (0 <= index < len(items) and 0 <= target < len(items)):
            return index
        items[index], items[target] = items[target], items[index]
        self.save()
        return target
