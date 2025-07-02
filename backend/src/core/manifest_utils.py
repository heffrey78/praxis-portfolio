"""Utility functions for working with plugin manifests.

This module currently provides helper functionality for
signature verification and manifest canonicalisation.  The
implementation is intentionally lightweight – it avoids pulling in
heavy cryptographic dependencies while still giving us a deterministic
validation mechanism that can be swapped out for a real crypto backend
later (Ed25519 / X-509 as described in the design docs).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from typing import TYPE_CHECKING, Any, Mapping

if TYPE_CHECKING:
    from src.core.plugin_manifest import PluginManifest


def _canonicalise_manifest_payload(manifest: "PluginManifest") -> bytes:  # noqa: D401
    """Produce a canonical *bytes* representation of the manifest.

    The signature must ignore the *signature* field itself (otherwise we
    would have a chicken-and-egg problem).  We serialise the remaining
    data to JSON with sorted keys to guarantee a stable byte sequence
    across platforms and Python versions.
    """

    # Convert to a plain mapping and drop the ``signature`` key.
    manifest_dict: Mapping[str, Any] = manifest.model_dump(exclude={"signature"})

    canonical_json: str = json.dumps(
        manifest_dict, separators=(",", ":"), sort_keys=True
    )

    return canonical_json.encode()


def verify_manifest_signature(manifest: "PluginManifest") -> bool:
    """Verify the *optional* cryptographic signature on a manifest.

    Design-time notes
    -----------------
    The long-term plan (see TASK-20250119-02) is to support Ed25519/X-509
    verification.  For now we provide a pragmatic implementation that
    keeps the shape of the API intact while relying on a SHA-256 hash
    comparison.  The hashing approach means:

    • We can already fail *closed* when the signature is wrong.
    • Upgrading to real public-key crypto will be a drop-in
      replacement contained in this function – no other code paths need
      to change.
    """

    # If the manifest does *not* declare a signature we treat it as
    # unsigned.  Up-stream policy (security_context.signature_required)
    # decides whether unsigned manifests are acceptable.
    if manifest.signature is None:
        return False

    try:
        # The current stop-gap algorithm expects the signature field to
        # contain a lowercase hex-encoded SHA-256 digest of the canonical
        # manifest JSON (without the *signature* key).
        expected = manifest.signature.strip().lower()

        actual = hashlib.sha256(_canonicalise_manifest_payload(manifest)).hexdigest()

        if expected == actual:
            return True

        # For forward compatibility we also allow a base64-encoded raw
        # digest (32-byte) or an Ed25519 signature verifiable via an
        # environment-supplied public key.  Both are strictly optional
        # and only executed when the input looks like it might be such a
        # payload.

        # --- base64 raw digest ---
        try:
            decoded = base64.b64decode(manifest.signature, validate=True)
            if (
                len(decoded) == 32
                and decoded
                == hashlib.sha256(_canonicalise_manifest_payload(manifest)).digest()
            ):
                return True
        except Exception:  # noqa: BLE001 # nosec B110
            # Not a base64 digest; fall through to next validation method
            pass

        # --- Ed25519 (optional) ---
        public_key_b64 = os.getenv("PRAXIS_PLUGIN_PUB_KEY")
        if public_key_b64:
            try:
                from cryptography.hazmat.primitives.asymmetric.ed25519 import (
                    Ed25519PublicKey,
                )

                pub_key_bytes = base64.b64decode(public_key_b64)
                pub_key = Ed25519PublicKey.from_public_bytes(pub_key_bytes)

                signature_bytes = base64.b64decode(manifest.signature)

                pub_key.verify(
                    signature_bytes, _canonicalise_manifest_payload(manifest)
                )
                return True
            except (ImportError, ValueError, Exception):  # noqa: BLE001 # nosec B110
                # cryptography not available or signature invalid – ignore and
                # continue without Ed25519 verification (optional dependency)
                pass

    except Exception:  # noqa: BLE001 # nosec B110
        # Any unexpected failure is treated as verification failure.
        # This is intentional to ensure fail-closed security behavior.
        pass

    return False
