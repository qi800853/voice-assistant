"""Windows DPAPI 加解密：当前用户绑定的密钥保护。"""

from __future__ import annotations

import base64
import ctypes
import sys
from ctypes import wintypes

CRYPTPROTECT_UI_FORBIDDEN = 0x1


class DpapiError(Exception):
    pass


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _kernel32() -> ctypes.WinDLL:
    kernel32 = ctypes.windll.kernel32
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    return kernel32


def _blob(data: bytes) -> tuple[_DataBlob, ctypes.Array]:
    buffer = ctypes.create_string_buffer(data, len(data))
    return _DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), buffer


def protect_bytes(data: bytes) -> bytes:
    if not sys.platform.startswith("win"):
        raise DpapiError("DPAPI 仅支持 Windows")
    crypt32 = ctypes.windll.crypt32
    in_blob, in_buffer = _blob(data)
    out_blob = _DataBlob()
    ok = crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "VoiceAssistant",
        None,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise DpapiError(f"DPAPI 加密失败（错误码 {ctypes.GetLastError()}）")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        _kernel32().LocalFree(out_blob.pbData)


def unprotect_bytes(data: bytes) -> bytes:
    if not sys.platform.startswith("win"):
        raise DpapiError("DPAPI 仅支持 Windows")
    crypt32 = ctypes.windll.crypt32
    in_blob, in_buffer = _blob(data)
    out_blob = _DataBlob()
    ok = crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise DpapiError(f"DPAPI 解密失败（错误码 {ctypes.GetLastError()}）")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        _kernel32().LocalFree(out_blob.pbData)


def protect_text(text: str) -> str:
    return base64.b64encode(protect_bytes(text.encode("utf-8"))).decode("ascii")


def unprotect_text(token: str) -> str:
    try:
        raw = base64.b64decode(token.encode("ascii"), validate=True)
    except Exception as exc:
        raise DpapiError("加密数据格式无效") from exc
    try:
        return unprotect_bytes(raw).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DpapiError("加密数据无法解码") from exc
