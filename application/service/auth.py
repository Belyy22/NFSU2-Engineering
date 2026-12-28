"""Per-installation extension pairing and Windows-protected token storage."""
from __future__ import annotations

import base64
import ctypes
import hashlib
import hmac
import json
import os
import re
import secrets
import tempfile
import threading
import time
from pathlib import Path

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}\Z")
PAIRING_TTL_SECONDS = 300
PAIRING_MAX_ATTEMPTS = 5
_DPAPI_ENTROPY = b"NFSU2Engineering/bridge-token/v1"


def _dpapi(data: bytes, *, protect: bool) -> bytes:
    if os.name != "nt":
        raise OSError("Windows DPAPI is required to protect the local bridge token")

    from ctypes import wintypes

    class DataBlob(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
        ]

    def blob_for(value: bytes) -> tuple[DataBlob, object]:
        buffer = ctypes.create_string_buffer(value, len(value))
        return DataBlob(len(value), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte))), buffer

    crypt32 = ctypes.WinDLL("crypt32.dll", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)
    input_blob, input_buffer = blob_for(data)
    entropy_blob, entropy_buffer = blob_for(_DPAPI_ENTROPY)
    output_blob = DataBlob()
    description = ctypes.c_wchar_p()
    flags = 0x1  # CRYPTPROTECT_UI_FORBIDDEN; default scope is the current user.

    if protect:
        transform = crypt32.CryptProtectData
        transform.argtypes = [
            ctypes.POINTER(DataBlob), wintypes.LPCWSTR, ctypes.POINTER(DataBlob),
            ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(DataBlob),
        ]
        transform.restype = wintypes.BOOL
        succeeded = transform(
            ctypes.byref(input_blob), "NFSU2 Engineering bridge token",
            ctypes.byref(entropy_blob), None, None, flags, ctypes.byref(output_blob),
        )
    else:
        transform = crypt32.CryptUnprotectData
        transform.argtypes = [
            ctypes.POINTER(DataBlob), ctypes.POINTER(ctypes.c_wchar_p),
            ctypes.POINTER(DataBlob), ctypes.c_void_p, ctypes.c_void_p,
            wintypes.DWORD, ctypes.POINTER(DataBlob),
        ]
        transform.restype = wintypes.BOOL
        succeeded = transform(
            ctypes.byref(input_blob), ctypes.byref(description),
            ctypes.byref(entropy_blob), None, None, flags, ctypes.byref(output_blob),
        )

    try:
        if not succeeded:
            raise ctypes.WinError(ctypes.get_last_error())
        return ctypes.string_at(output_blob.pbData, output_blob.cbData)
    finally:
        if output_blob.pbData:
            kernel32.LocalFree.argtypes = [ctypes.c_void_p]
            kernel32.LocalFree.restype = ctypes.c_void_p
            kernel32.LocalFree(ctypes.cast(output_blob.pbData, ctypes.c_void_p))
        if description:
            kernel32.LocalFree(ctypes.cast(description, ctypes.c_void_p))
        del input_buffer, entropy_buffer


class ProtectedTokenStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._token = self._load()

    def _load(self) -> str | None:
        if not self.path.exists():
            return None
        token = _dpapi(self.path.read_bytes(), protect=False).decode("ascii")
        if not TOKEN_PATTERN.fullmatch(token):
            raise ValueError(f"Invalid protected bridge token file: {self.path}")
        return token

    @property
    def paired(self) -> bool:
        with self._lock:
            return self._token is not None

    def save(self, token: str) -> None:
        if not TOKEN_PATTERN.fullmatch(token):
            raise ValueError("Bridge token has an invalid format")
        protected = _dpapi(token.encode("ascii"), protect=True)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=".bridge-token-", dir=self.path.parent
        )
        temporary_path = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "wb") as output:
                output.write(protected)
                output.flush()
                os.fsync(output.fileno())
            if os.name != "nt":
                os.chmod(temporary_path, 0o600)
            os.replace(temporary_path, self.path)
        except Exception:
            temporary_path.unlink(missing_ok=True)
            raise
        with self._lock:
            self._token = token

    def accepts(self, candidate: str | None) -> bool:
        if not isinstance(candidate, str) or not TOKEN_PATTERN.fullmatch(candidate):
            return False
        with self._lock:
            token = self._token
        return token is not None and hmac.compare_digest(token, candidate)


class AuthManager:
    def __init__(self, token_path: Path, ttl_seconds: int = PAIRING_TTL_SECONDS):
        self.tokens = ProtectedTokenStore(token_path)
        self.ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._pairing_code: str | None = None
        self._pairing_expires_at = 0.0
        self._pairing_attempts = 0
        self.regenerate_code()

    def _regenerate_locked(self) -> str:
        self._pairing_code = secrets.token_urlsafe(32)
        self._pairing_expires_at = time.monotonic() + self.ttl_seconds
        self._pairing_attempts = 0
        return self._pairing_code

    def regenerate_code(self) -> str:
        with self._lock:
            return self._regenerate_locked()

    def current_code(self) -> str:
        with self._lock:
            if (
                self._pairing_code is None
                or time.monotonic() >= self._pairing_expires_at
            ):
                return self._regenerate_locked()
            return self._pairing_code

    @property
    def expires_in(self) -> int:
        with self._lock:
            return max(0, int(self._pairing_expires_at - time.monotonic()))

    def pair(self, candidate: str | None) -> str | None:
        with self._lock:
            if self._pairing_code is None or time.monotonic() >= self._pairing_expires_at:
                return None
            if (
                not isinstance(candidate, str)
                or not candidate.isascii()
                or not hmac.compare_digest(self._pairing_code, candidate)
            ):
                self._pairing_attempts += 1
                if self._pairing_attempts >= PAIRING_MAX_ATTEMPTS:
                    self._pairing_code = None
                    self._pairing_expires_at = 0.0
                return None
            token = secrets.token_urlsafe(32)
            self.tokens.save(token)
            self._pairing_code = None
            self._pairing_expires_at = 0.0
            return token


def extension_origin(manifest_path: Path) -> str:
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    public_key = manifest.get("key")
    if not isinstance(public_key, str):
        raise ValueError("Extension manifest must include its public identity key")
    der_key = base64.b64decode(public_key, validate=True)
    extension_id = "".join(
        chr(ord("a") + nibble)
        for byte in hashlib.sha256(der_key).digest()[:16]
        for nibble in (byte >> 4, byte & 0x0F)
    )
    return f"chrome-extension://{extension_id}"
