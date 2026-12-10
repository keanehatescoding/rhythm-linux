"""User settings stored as JSON in the XDG config directory."""
from __future__ import annotations

import json
import logging
import os
import shutil
from pathlib import Path

log = logging.getLogger("rhythm_linux")


class Settings:
    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self._data: dict = {}
        # True while an existing file's contents were not loaded (unreadable, or the
        # backup of a damaged file failed) and the original is not preserved yet.
        # save() must preserve it first -- or fail, leaving it in place.
        self._unloaded_file = False

    def load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("top level must be an object")
            self._data = data
            self._unloaded_file = False
        except FileNotFoundError:
            self._data = {}
            self._unloaded_file = False
        except OSError as exc:
            # Unreadable for another reason (permissions, the path is a directory, ...):
            # start with defaults instead of crashing at startup. The next save
            # preserves the original first, or fails without replacing it.
            log.warning("could not read settings from %s: %s; using defaults", self.path, exc)
            self._data = {}
            self._unloaded_file = True
        except (ValueError, TypeError):
            # Keep the unreadable file as a backup rather than overwriting it on the next save.
            try:
                os.replace(self.path, self.path.with_suffix(".json.bak"))
            except OSError as exc:
                log.warning("could not back up damaged settings file %s: %s; using defaults",
                            self.path, exc)
                self._unloaded_file = True
            else:
                self._unloaded_file = False
            self._data = {}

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
            log.warning("could not back up unread settings file %s to %s: %s; "
                        "refusing to overwrite it", self.path, backup, exc)
            raise
        self._unloaded_file = False

    def save(self) -> None:
        if self._unloaded_file:
            self._preserve_unloaded_file()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    @property
    def music_dir(self) -> str | None:
        value = self._data.get("music_dir")
        return value if isinstance(value, str) and value else None

    @music_dir.setter
    def music_dir(self, value: str) -> None:
        self._data["music_dir"] = value
        self.save()

    @property
    def volume(self) -> float:
        value = self._data.get("volume", 1.0)
        if not isinstance(value, (int, float)):
            return 1.0
        try:
            return min(max(float(value), 0.0), 1.0)
        except (TypeError, ValueError, OverflowError):
            return 1.0

    @volume.setter
    def volume(self, value: float) -> None:
        try:
            self._data["volume"] = round(min(max(float(value), 0.0), 1.0), 2)
        except (TypeError, ValueError, OverflowError):
            self._data["volume"] = 1.0
        self.save()

    @property
    def shuffle(self) -> bool:
        value = self._data.get("shuffle", False)
        return value if isinstance(value, bool) else False

    @shuffle.setter
    def shuffle(self, value: bool) -> None:
        self._data["shuffle"] = bool(value)
        self.save()

    @property
    def repeat(self) -> str:
        value = self._data.get("repeat", "off")
        return value if value in ("off", "all", "one") else "off"

    @repeat.setter
    def repeat(self, value: str) -> None:
        self._data["repeat"] = value
        self.save()

    @property
    def equalizer(self) -> str:
        value = self._data.get("equalizer", "Flat")
        return value if isinstance(value, str) and value else "Flat"

    @equalizer.setter
    def equalizer(self, value: str) -> None:
        self._data["equalizer"] = str(value)
        self.save()

    @property
    def crossfade(self) -> float:
        """Seconds of overlap between tracks. 0 means off."""
        value = self._data.get("crossfade", 0)
        if not isinstance(value, (int, float)):
            return 0.0
        try:
            return min(max(float(value), 0.0), 12.0)
        except (TypeError, ValueError, OverflowError):
            return 0.0

    @crossfade.setter
    def crossfade(self, seconds: float) -> None:
        try:
            self._data["crossfade"] = min(max(float(seconds), 0.0), 12.0)
        except (TypeError, ValueError, OverflowError):
            self._data["crossfade"] = 0.0
        self.save()

    @property
    def extra_files(self) -> list[str]:
        value = self._data.get("extra_files", [])
        return [str(p) for p in value] if isinstance(value, list) else []

    @extra_files.setter
    def extra_files(self, paths: list[str]) -> None:
        self._data["extra_files"] = [str(p) for p in paths]
        self.save()
