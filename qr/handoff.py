"""Passes files dropped on the app's icon or a shortcut to a window that is already open.

Windows starts the EXE with the dropped paths as arguments. A running copy listens on
a hidden message-only window, and the new process sends it the paths and exits. Only
copies started from the same file talk to each other, so an installed and a portable
copy keep their own queues and settings.
"""

from __future__ import annotations

import ctypes
import json
import os
import sys
import zlib
from collections.abc import Callable
from ctypes import wintypes
from pathlib import Path

WM_COPYDATA = 0x004A
HWND_MESSAGE = -3
SMTO_ABORTIFHUNG = 0x0002
SEND_TIMEOUT_MS = 5000
PATHS_MESSAGE = 0x51525A31  # Marks our own payload among any WM_COPYDATA messages.


def paths_from_arguments(arguments: list[str]) -> list[Path]:
    """Absolute paths, because the window receiving them may have another working folder."""
    return [Path(os.path.abspath(argument)) for argument in arguments if argument]


def channel_name() -> str:
    program = sys.executable if getattr(sys, "frozen", False) else sys.argv[0]
    key = os.path.normcase(os.path.realpath(program))
    return f"QuickResize.Queue.{zlib.crc32(key.encode('utf-8', 'surrogatepass')):08x}"


if sys.platform == "win32":
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    class COPYDATASTRUCT(ctypes.Structure):
        _fields_ = [("dwData", ctypes.c_size_t), ("cbData", wintypes.DWORD), ("lpData", ctypes.c_void_p)]

    class WNDCLASSW(ctypes.Structure):
        _fields_ = [
            ("style", wintypes.UINT),
            ("lpfnWndProc", WNDPROC),
            ("cbClsExtra", ctypes.c_int),
            ("cbWndExtra", ctypes.c_int),
            ("hInstance", wintypes.HINSTANCE),
            ("hIcon", wintypes.HANDLE),
            ("hCursor", wintypes.HANDLE),
            ("hbrBackground", wintypes.HANDLE),
            ("lpszMenuName", wintypes.LPCWSTR),
            ("lpszClassName", wintypes.LPCWSTR),
        ]

    # Private library objects, so these signatures cannot clash with other ctypes users.
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    _kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    _user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
    _user32.RegisterClassW.restype = wintypes.ATOM
    _user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, wintypes.HINSTANCE]
    _user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
    ]
    _user32.CreateWindowExW.restype = wintypes.HWND
    _user32.DestroyWindow.argtypes = [wintypes.HWND]
    _user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _user32.DefWindowProcW.restype = LRESULT
    _user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    _user32.FindWindowExW.restype = wintypes.HWND
    _user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _user32.AllowSetForegroundWindow.argtypes = [wintypes.DWORD]
    _user32.SendMessageTimeoutW.argtypes = [
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, ctypes.c_void_p,
        wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
    ]
    _user32.SendMessageTimeoutW.restype = LRESULT


class Receiver:
    """Listens for paths on the UI thread. `accept` returns False to turn them away.

    `accept` runs while the sender waits, so it must return promptly.
    """

    def __init__(self, accept: Callable[[list[Path]], bool], name: str | None = None):
        self._accept = accept
        self._name = name or channel_name()
        self._hwnd = None
        if sys.platform != "win32":
            return
        self._procedure = WNDPROC(self._on_message)  # Windows keeps only a raw pointer to this.
        self._instance = _kernel32.GetModuleHandleW(None)
        window_class = WNDCLASSW(lpfnWndProc=self._procedure, hInstance=self._instance, lpszClassName=self._name)
        if _user32.RegisterClassW(ctypes.byref(window_class)):
            self._hwnd = _user32.CreateWindowExW(0, self._name, None, 0, 0, 0, 0, 0, HWND_MESSAGE, None, self._instance, None)

    def close(self) -> None:
        if self._hwnd:
            _user32.DestroyWindow(self._hwnd)
            _user32.UnregisterClassW(self._name, self._instance)
            self._hwnd = None

    def _on_message(self, hwnd: int, message: int, wparam: int, lparam: int) -> int:
        if message != WM_COPYDATA:
            return _user32.DefWindowProcW(hwnd, message, wparam, lparam)
        try:
            data = COPYDATASTRUCT.from_address(lparam)
            if data.dwData != PATHS_MESSAGE:
                return 0
            paths = json.loads(ctypes.string_at(data.lpData, data.cbData))
            return int(self._accept([Path(path) for path in paths]))
        except Exception:  # Turned away, so the sender opens its own window.
            return 0


def send_to_running(paths: list[Path], name: str | None = None) -> bool:
    """Give the paths to a running copy. False means this process should open them itself."""
    if sys.platform != "win32" or not paths:
        return False
    payload = json.dumps([str(path) for path in paths]).encode("ascii")
    buffer = ctypes.create_string_buffer(payload, len(payload))
    data = COPYDATASTRUCT(PATHS_MESSAGE, len(payload), ctypes.cast(buffer, ctypes.c_void_p))
    hwnd = None
    while hwnd := _user32.FindWindowExW(HWND_MESSAGE, hwnd, name or channel_name(), None):
        # Windows lets only the process the user just started hand over the foreground.
        process = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process))
        _user32.AllowSetForegroundWindow(process.value)
        accepted = ctypes.c_size_t()
        sent = _user32.SendMessageTimeoutW(
            hwnd, WM_COPYDATA, 0, ctypes.byref(data), SMTO_ABORTIFHUNG, SEND_TIMEOUT_MS, ctypes.byref(accepted)
        )
        if sent and accepted.value:
            return True
    return False
