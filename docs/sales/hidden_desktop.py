"""A Windows desktop nobody sees: a window opened there can't appear on the screen, take the focus or reach the mouse.

rerun() starts the running script again on one. That copy asks Windows where it is, and goes on only if it is really there.
"""
import ctypes
import os
import subprocess
import sys
from ctypes import wintypes

PREFIX, VARIABLE = "QuickResizeShots-", "QUICKRESIZE_HIDDEN_DESKTOP"


class _Startup(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("reserved", wintypes.LPWSTR), ("desktop", wintypes.LPWSTR), ("title", wintypes.LPWSTR),
                *((name, wintypes.DWORD) for name in ("x", "y", "width", "height", "columns", "rows", "fill", "flags")),
                ("show", wintypes.WORD), ("more", wintypes.WORD), ("extra", ctypes.c_void_p), ("handles", wintypes.HANDLE * 3)]


class _Process(ctypes.Structure):
    _fields_ = [("process", wintypes.HANDLE), ("thread", wintypes.HANDLE), ("pid", wintypes.DWORD), ("thread_id", wintypes.DWORD)]


def current() -> str:
    """The desktop this thread's windows open on."""
    user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    user.GetThreadDesktop.restype = wintypes.HANDLE
    user.GetUserObjectInformationW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p]
    name = ctypes.create_unicode_buffer(256)
    user.GetUserObjectInformationW(user.GetThreadDesktop(kernel.GetCurrentThreadId()), 2, name, 512, None)
    return name.value


def rerun() -> None:
    """Call this before there is any window. It returns only in the copy on the hidden desktop."""
    name = os.environ.pop(VARIABLE, "")
    if name:
        if name.startswith(PREFIX) and current() == name:
            return
        raise SystemExit(f'No window was opened: this is the desktop "{current()}", not the hidden one "{name}".')
    user, kernel = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    user.CreateDesktopW.restype = kernel.GetStdHandle.restype = wintypes.HANDLE
    user.CreateDesktopW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel.SetHandleInformation.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD]
    name = f"{PREFIX}{os.getpid()}"
    if not user.CreateDesktopW(name, None, None, 0, 0x10000000, None):
        raise ctypes.WinError(ctypes.get_last_error())
    handles = [kernel.GetStdHandle(wintypes.DWORD(number & 0xFFFFFFFF)) for number in (-10, -11, -12)]
    for handle in filter(None, handles):
        kernel.SetHandleInformation(handle, 1, 1)
    startup = _Startup(size=ctypes.sizeof(_Startup), desktop=name, flags=0x100, handles=(wintypes.HANDLE * 3)(*handles))
    made, code = _Process(), wintypes.DWORD(1)
    line = ctypes.create_unicode_buffer(subprocess.list2cmdline([sys.executable, *sys.orig_argv[1:]]))
    os.environ[VARIABLE] = name
    # subprocess would ignore the desktop, so this calls Windows itself.
    if not kernel.CreateProcessW(None, line, None, None, True, 0, None, None, ctypes.byref(startup), ctypes.byref(made)):
        raise ctypes.WinError(ctypes.get_last_error())
    kernel.WaitForSingleObject(made.process, 0xFFFFFFFF)
    kernel.GetExitCodeProcess(made.process, ctypes.byref(code))
    raise SystemExit(code.value)
