"""Send files to a paired phone with KDE Connect (kdeconnect-cli). Sends only; never reads phone storage."""
from __future__ import annotations

import logging
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

SEND_TIMEOUT_SECONDS = 300

log = logging.getLogger(__name__)


@dataclass
class SendResult:
    sent: list[Path] = field(default_factory=list)
    failed: list[tuple[Path, str]] = field(default_factory=list)


def available() -> bool:
    return shutil.which("kdeconnect-cli") is not None


def paired_device_ids() -> list[str]:
    """IDs of paired devices. Empty if the tool is missing or nothing is paired."""
    if not available():
        return []
    result = subprocess.run(["kdeconnect-cli", "-l", "--id-only"], capture_output=True,
                            text=True, timeout=30, check=False)
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def send_files(device_id: str, paths: list[Path]) -> SendResult:
    """Share each file with the phone. One failure does not stop the others."""
    result = SendResult()
    for path in paths:
        path = Path(path)
        try:
            proc = subprocess.run(["kdeconnect-cli", "-d", device_id, "--share", str(path)],
                                  capture_output=True, text=True, errors="replace",
                                  timeout=SEND_TIMEOUT_SECONDS, check=False)
        except subprocess.TimeoutExpired:
            result.failed.append((path, "timed out"))
            continue
        except OSError as exc:  # the tool vanished or cannot be run
            result.failed.append((path, exc.strerror or str(exc)))
            continue
        except Exception as exc:
            # Broad on purpose: losing the results so far would hide what already reached the phone.
            log.exception("KDE Connect send failed for %s", path)
            result.failed.append((path, str(exc)))
            continue
        if proc.returncode == 0:
            result.sent.append(path)
        else:
            reason = (proc.stderr or proc.stdout).strip() or "kdeconnect-cli failed"
            result.failed.append((path, reason))
    return result
