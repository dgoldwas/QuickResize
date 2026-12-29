"""Reading and replacing files that another program may hold open for a moment.

A virus scanner, indexer, or backup program often opens a file right after it was
written. Until it lets go, Windows refuses to replace the file, and usually reports
that as "Access is denied", the same as for a missing permission. These functions wait
out a short hold, and fail at once when waiting cannot help. They block, so call them
away from the UI thread.
"""

from __future__ import annotations

import ctypes
import errno
import os
import stat
import sys
import time
from ctypes import wintypes
from pathlib import Path

WAITS = (0.02, 0.04, 0.08, 0.16, 0.32)  # Seconds between tries, about 0.6 in all.

ERROR_ACCESS_DENIED = 5
ERROR_SHARING_VIOLATION, ERROR_LOCK_VIOLATION, ERROR_USER_MAPPED_FILE = 32, 33, 1224
_IN_USE = (ERROR_SHARING_VIOLATION, ERROR_LOCK_VIOLATION, ERROR_USER_MAPPED_FILE)
_GENERIC_READ, _DELETE = 0x80000000, 0x00010000
_SHARE_ALL, _OPEN_EXISTING, _INVALID_HANDLE = 7, 3, ctypes.c_void_p(-1).value

if sys.platform == "win32":
    # A private library object, so these signatures cannot clash with other ctypes users.
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    _kernel32.CreateFileW.restype = ctypes.c_void_p
    _kernel32.CloseHandle.argtypes = [ctypes.c_void_p]


class FileInUseError(PermissionError):
    """Another program kept the file open for longer than was worth waiting."""


def _forbidden(path: Path, access: int) -> bool:
    """Whether permissions, rather than another program, keep this process from the file."""
    if sys.platform != "win32" or path.is_dir():
        return True
    handle = _kernel32.CreateFileW(str(path), access, _SHARE_ALL, None, _OPEN_EXISTING, 0, None)
    if handle != _INVALID_HANDLE:
        _kernel32.CloseHandle(handle)
        return False
    return ctypes.get_last_error() == ERROR_ACCESS_DENIED


def _read_only(path: Path) -> bool:
    try:
        return bool(path.stat().st_file_attributes & stat.FILE_ATTRIBUTE_READONLY)
    except (OSError, AttributeError):
        return False


def read_text(path: Path, waits: tuple[float, ...] = WAITS) -> str:
    for wait in (*waits, None):
        try:
            return path.read_text(encoding="utf-8")
        except PermissionError as error:
            if _forbidden(path, _GENERIC_READ):
                raise
            if wait is None:
                raise FileInUseError(errno.EACCES, f"{path.name} is in use by another program") from error
        time.sleep(wait)
    raise AssertionError("unreachable")


def replace(temporary: Path, target: Path) -> None:
    """Move a finished file into place. Whatever happens, `target` is the whole old file or the whole new one."""
    for wait in (*WAITS, None):
        try:
            os.replace(temporary, target)
            return
        except OSError as error:
            code = getattr(error, "winerror", None)
            if code != ERROR_ACCESS_DENIED and code not in _IN_USE:
                raise
            kept = f"{target.name} could not be replaced because {{}}. The old file was kept" if target.exists() else f"{target.name} could not be saved because {{}}"
            if code == ERROR_ACCESS_DENIED:
                if _read_only(target):
                    raise PermissionError(errno.EACCES, kept.format("it is read-only")) from error
                if _forbidden(target, _DELETE):
                    raise PermissionError(errno.EACCES, kept.format("you don't have permission to change it")) from error
            if wait is None:
                raise FileInUseError(errno.EACCES, kept.format("another program is using it")) from error
        time.sleep(wait)


def discard(temporary: Path) -> None:
    """Delete a temporary file, waiting out a hold. A leftover must not hide why saving failed."""
    for wait in (*WAITS, None):
        try:
            temporary.unlink(missing_ok=True)
            return
        except OSError:
            if wait is None:
                return
        time.sleep(wait)
