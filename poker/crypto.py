"""Pure-stdlib authenticated encryption and Provably Fair commit helpers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from typing import Any


def _derive_keys(secret: str) -> tuple[bytes, bytes]:
    if not secret:
        raise ValueError("POKER_SECRET must not be empty")
    secret_bytes = secret.encode("utf-8")
    enc_key = hmac.new(secret_bytes, b"enc", hashlib.sha256).digest()
    mac_key = hmac.new(secret_bytes, b"mac", hashlib.sha256).digest()
    return enc_key, mac_key


def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    blocks: list[bytes] = []
    counter = 0
    produced = 0
    while produced < length:
        block = hmac.new(
            enc_key,
            nonce + counter.to_bytes(4, "big"),
            hashlib.sha256,
        ).digest()
        blocks.append(block)
        produced += len(block)
        counter += 1
    return b"".join(blocks)[:length]


def encrypt_json(obj: dict[str, Any], secret: str) -> str:
    """Encrypt a JSON-serializable dict with HMAC-CTR + Encrypt-then-MAC."""
    enc_key, mac_key = _derive_keys(secret)
    plaintext = json.dumps(obj, separators=(",", ":"), sort_keys=True).encode("utf-8")
    nonce = os.urandom(16)
    stream = _keystream(enc_key, nonce, len(plaintext))
    ciphertext = bytes(p ^ k for p, k in zip(plaintext, stream))
    tag = hmac.new(mac_key, nonce + ciphertext, hashlib.sha256).digest()
    return base64.b64encode(nonce + tag + ciphertext).decode("ascii")


def decrypt_json(token: str, secret: str) -> dict[str, Any]:
    """Verify MAC tag and decrypt a token produced by encrypt_json."""
    enc_key, mac_key = _derive_keys(secret)
    try:
        raw = base64.b64decode(token.encode("ascii"), validate=True)
    except Exception as exc:
        raise ValueError("Invalid encrypted token encoding") from exc
    if len(raw) < 48:
        raise ValueError("Encrypted token too short")
    nonce = raw[:16]
    tag = raw[16:48]
    ciphertext = raw[48:]
    expected_tag = hmac.new(mac_key, nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Authentication failed: invalid key or tampered payload")
    stream = _keystream(enc_key, nonce, len(ciphertext))
    plaintext = bytes(c ^ k for c, k in zip(ciphertext, stream))
    return json.loads(plaintext.decode("utf-8"))


def make_fair_commit(dealer_cards: list[str], salt: str) -> str:
    """Return SHA-256 Provably Fair commitment for dealer hole cards."""
    payload = f"{','.join(dealer_cards)}|{salt}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
