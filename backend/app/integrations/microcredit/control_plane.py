from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import stat
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

QUARANTINE_TTL_SECONDS = 120


@dataclass
class QuarantinedRequest:
    quarantine_id: str
    traffic_id: str
    source: str
    target_id: str | None
    method: str
    path: str
    body: str
    headers: dict[str, str]
    findings: list[dict[str, Any]]
    created_at: float
    deadline_at: float
    status: str = "INTERCEPTED"
    parties: list[str] | None = None
    breach_ts: float = 0.0
    footprint: dict[str, Any] | None = None
    damage_assessment: dict[str, Any] | None = None


class EncryptedAuditWriter:
    """Append-only encrypted audit storage for the local control plane."""

    def __init__(self, directory: Path | None = None) -> None:
        self.directory = directory or Path(os.getenv("AUDIT_DIR", str(Path.home() / ".microcredit" / "audit")))
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(self.directory, 0o700)
        self.private_path = self.directory / "admin_rsa_private.pem"
        self.public_path = self.directory / "admin_rsa_public.pem"
        self.log_path = self.directory / "audit.jsonl.enc"
        self._ensure_keys()

    def _ensure_keys(self) -> None:
        if not self.private_path.exists():
            private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            self.private_path.write_bytes(private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
            os.chmod(self.private_path, stat.S_IRUSR | stat.S_IWUSR)
            self.public_path.write_bytes(private.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
            os.chmod(self.public_path, stat.S_IRUSR | stat.S_IWUSR)
        else:
            os.chmod(self.private_path, stat.S_IRUSR | stat.S_IWUSR)

    def _public_key(self):
        return serialization.load_pem_public_key(self.public_path.read_bytes())

    def _private_key(self):
        return serialization.load_pem_private_key(self.private_path.read_bytes(), password=None)

    def append(self, action: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        record = {"audit_id": "audit_" + secrets.token_hex(8), "ts": time.time(), "action": action, "actor": actor, "payload": payload}
        symmetric_key = AESGCM.generate_key(bit_length=256)
        nonce = os.urandom(12)
        ciphertext = AESGCM(symmetric_key).encrypt(nonce, json.dumps(record, sort_keys=True, separators=(",", ":")).encode(), None)
        wrapped_key = self._public_key().encrypt(
            symmetric_key,
            padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None),
        )
        encrypted = json.dumps({"key": base64.b64encode(wrapped_key).decode(), "nonce": base64.b64encode(nonce).decode(), "data": base64.b64encode(ciphertext).decode()}, separators=(",", ":")).encode()
        with self.log_path.open("ab") as stream:
            stream.write(base64.b64encode(encrypted) + b"\n")
        os.chmod(self.log_path, stat.S_IRUSR | stat.S_IWUSR)
        return record

    def read_for_admin(self) -> list[dict[str, Any]]:
        if not self.log_path.exists():
            return []
        private = self._private_key()
        records = []
        for line in self.log_path.read_bytes().splitlines():
            if line:
                envelope = json.loads(base64.b64decode(line))
                symmetric_key = private.decrypt(base64.b64decode(envelope["key"]), padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
                plaintext = AESGCM(symmetric_key).decrypt(base64.b64decode(envelope["nonce"]), base64.b64decode(envelope["data"]), None)
                records.append(json.loads(plaintext))
        return records


class QuarantineController:
    """Intercepts suspicious traffic and makes timeout fail closed."""

    def __init__(self, audit: EncryptedAuditWriter | None = None) -> None:
        self.audit = audit or EncryptedAuditWriter()
        self.entries: dict[str, QuarantinedRequest] = {}
        self.frozen_sources: set[str] = set()
        self.frozen_parties: set[str] = set()
        self.revoked_capabilities: dict[str, set[str]] = {}

    def intercept(self, *, traffic_id: str, source: str, target_id: str | None, method: str, path: str, body: str, headers: dict[str, str], findings: list[dict[str, Any]], parties: list[str] | None = None) -> QuarantinedRequest:
        breach_ts = time.time()
        involved_parties = parties or []
        footprint = {
            "captured_at": breach_ts,
            "source": source,
            "target_id": target_id,
            "method": method,
            "path": path,
            "header_names": sorted(headers),
            "body_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        }
        damage_assessment = self._assess_damage(body, findings)
        entry = QuarantinedRequest("quarantine_" + secrets.token_hex(8), traffic_id, source, target_id, method, path, body, headers, findings, breach_ts, breach_ts + QUARANTINE_TTL_SECONDS, parties=involved_parties, breach_ts=breach_ts, footprint=footprint, damage_assessment=damage_assessment)
        self.entries[entry.quarantine_id] = entry
        self.revoke(source, involved_parties, reason="breach_intercepted")
        self.audit.append("traffic.intercepted", "control_plane", asdict(entry))
        self.audit.append("capabilities.revoked", "control_plane", {"quarantine_id": entry.quarantine_id, "source": source, "parties": involved_parties, "revoked_at": breach_ts})
        return entry

    @staticmethod
    def _assess_damage(body: str, findings: list[dict[str, Any]]) -> dict[str, Any]:
        severity = "HIGH" if any(item.get("severity") == "HIGH" for item in findings) else "MED"
        return {"assessed_at": time.time(), "severity": severity, "request_bytes": len(body.encode("utf-8")), "finding_count": len(findings), "confirmed_impact": False, "assessment": "Potential unauthorized operation intercepted; downstream impact requires administrator review."}

    def revoke(self, source: str, parties: list[str], reason: str) -> None:
        self.revoked_capabilities.setdefault("source:" + source, set()).add(reason)
        for party in parties:
            self.revoked_capabilities.setdefault("party:" + party, set()).add(reason)

    def is_revoked(self, source: str, parties: list[str] | None = None) -> bool:
        return "source:" + source in self.revoked_capabilities or any("party:" + party in self.revoked_capabilities for party in parties or [])

    def expire(self) -> list[QuarantinedRequest]:
        expired = []
        for entry in list(self.entries.values()):
            if entry.status == "INTERCEPTED" and entry.deadline_at <= time.time():
                expired.append(self.deny(entry.quarantine_id, actor="timeout", reason="Administrator response timeout"))
        return expired

    def approve(self, quarantine_id: str, actor: str, replay: Callable[[QuarantinedRequest], Any] | None = None) -> QuarantinedRequest:
        entry = self._pending(quarantine_id)
        entry.status = "APPROVED_REPLAYED"
        self.audit.append("traffic.replayed", actor, {"quarantine_id": quarantine_id, "target_id": entry.target_id})
        if replay:
            replay(entry)
        del self.entries[quarantine_id]
        return entry

    def deny(self, quarantine_id: str, actor: str, reason: str) -> QuarantinedRequest:
        entry = self._pending(quarantine_id)
        entry.status = "FROZEN_TERMINATED"
        self.frozen_sources.add(entry.source)
        self.frozen_parties.update(entry.parties or [])
        self.revoke(entry.source, entry.parties or [], reason="breach_denied")
        self.audit.append("traffic.frozen", actor, {"quarantine_id": quarantine_id, "source": entry.source, "parties": entry.parties or [], "reason": reason, "findings": entry.findings, "breach_ts": entry.breach_ts, "footprint": entry.footprint, "damage_assessment": entry.damage_assessment})
        del self.entries[quarantine_id]
        return entry

    def _pending(self, quarantine_id: str) -> QuarantinedRequest:
        entry = self.entries.get(quarantine_id)
        if not entry or entry.status != "INTERCEPTED":
            raise KeyError("quarantine_not_pending")
        return entry

    def snapshot(self) -> dict[str, Any]:
        self.expire()
        return {"pending": [asdict(entry) for entry in self.entries.values()], "frozen_sources": sorted(self.frozen_sources), "frozen_parties": sorted(self.frozen_parties), "revoked_capabilities": {key: sorted(value) for key, value in self.revoked_capabilities.items()}, "ttl_seconds": QUARANTINE_TTL_SECONDS}
