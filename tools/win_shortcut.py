#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Windows 快捷方式（.lnk）读写：纯 ctypes COM，不调 PowerShell。

只做两件事：create_shortcut / read_shortcut。其它（注册表、图标拷贝）在 register_app.py。
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os

ole32 = ctypes.windll.ole32
ole32.CoInitialize(None)

CLSID_ShellLink = "{00021401-0000-0000-C000-000000000046}"
IID_IShellLinkW = "{000214F9-0000-0000-C000-000000000046}"
IID_IPersistFile = "{0000010b-0000-0000-C000-000000000046}"

CLSCTX_INPROC_SERVER = 1
STGM_READ = 0


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


def _guid(text: str) -> GUID:
    g = GUID()
    ole32.CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(g))
    return g


def _vtbl(ptr):
    return ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]


def _fn(ptr, index, restype, *argtypes):
    return ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(_vtbl(ptr)[index])


def _create() -> ctypes.c_void_p:
    p = ctypes.c_void_p()
    hr = ole32.CoCreateInstance(ctypes.byref(_guid(CLSID_ShellLink)), None, CLSCTX_INPROC_SERVER,
                                ctypes.byref(_guid(IID_IShellLinkW)), ctypes.byref(p))
    if hr != 0:
        raise OSError(f"CoCreateInstance(ShellLink) 失败 hr=0x{hr & 0xFFFFFFFF:08x}")
    return p


def _release(p):
    _fn(p, 2, ctypes.c_ulong)(p)


def _persist(p):
    q = ctypes.c_void_p()
    hr = _fn(p, 0, ctypes.c_long, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(
        p, ctypes.byref(_guid(IID_IPersistFile)), ctypes.byref(q))
    if hr != 0:
        raise OSError(f"QueryInterface(IPersistFile) 失败 hr=0x{hr & 0xFFFFFFFF:08x}")
    return q


def create_shortcut(lnk_path: str, target: str, arguments: str = "", workdir: str = "",
                    icon: str = "", description: str = "", show_cmd: int = 1) -> str:
    p = _create()
    try:
        _fn(p, 20, ctypes.c_long, ctypes.c_wchar_p)(p, os.path.abspath(target))
        _fn(p, 11, ctypes.c_long, ctypes.c_wchar_p)(p, arguments)
        _fn(p, 9, ctypes.c_long, ctypes.c_wchar_p)(p, workdir or os.path.dirname(target))
        _fn(p, 7, ctypes.c_long, ctypes.c_wchar_p)(p, description or "Aster AI")
        if icon:
            _fn(p, 17, ctypes.c_long, ctypes.c_wchar_p, ctypes.c_int)(p, icon, 0)
        _fn(p, 15, ctypes.c_long, ctypes.c_int)(p, show_cmd)
        pf = _persist(p)
        try:
            os.makedirs(os.path.dirname(os.path.abspath(lnk_path)), exist_ok=True)
            hr = _fn(pf, 6, ctypes.c_long, ctypes.c_wchar_p, ctypes.c_int)(pf, os.path.abspath(lnk_path), 1)
            if hr != 0:
                raise OSError(f"IPersistFile.Save 失败 hr=0x{hr & 0xFFFFFFFF:08x}")
        finally:
            _release(pf)
    finally:
        _release(p)
    return lnk_path


def read_shortcut(lnk_path: str) -> dict:
    p = _create()
    try:
        pf = _persist(p)
        try:
            hr = _fn(pf, 5, ctypes.c_long, ctypes.c_wchar_p, ctypes.c_int)(pf, os.path.abspath(lnk_path), STGM_READ)
            if hr != 0:
                raise OSError(f"IPersistFile.Load 失败 hr=0x{hr & 0xFFFFFFFF:08x}")
        finally:
            _release(pf)
        buf = ctypes.create_unicode_buffer(1024)
        args = ctypes.create_unicode_buffer(1024)
        wd = ctypes.create_unicode_buffer(1024)
        icol = ctypes.create_unicode_buffer(1024)
        idx = ctypes.c_int(0)
        _fn(p, 3, ctypes.c_long, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint)(
            p, buf, 1024, None, 0)
        _fn(p, 10, ctypes.c_long, ctypes.c_wchar_p, ctypes.c_int)(p, args, 1024)
        _fn(p, 8, ctypes.c_long, ctypes.c_wchar_p, ctypes.c_int)(p, wd, 1024)
        _fn(p, 16, ctypes.c_long, ctypes.c_wchar_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int))(
            p, icol, 1024, ctypes.byref(idx))
        return {"target": buf.value, "args": args.value, "workdir": wd.value,
                "icon": icol.value, "icon_index": idx.value}
    finally:
        _release(p)


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        for k, v in read_shortcut(sys.argv[1]).items():
            print(f"{k:10} {v}")
