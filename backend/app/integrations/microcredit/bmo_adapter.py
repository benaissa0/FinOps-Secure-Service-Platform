from __future__ import annotations

import json
import os
import resource
import subprocess
import sys
import tempfile
import threading
from ipaddress import ip_address
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

MAX_REPORT_BYTES = 10 * 1024 * 1024
_SCAN_LOCK = threading.Lock()


class ScanBusyError(RuntimeError):
    pass


def validate_scan_target(target: str) -> None:
    parsed = urlparse(target)
    if parsed.scheme not in {"http", "https"} or parsed.username or parsed.password or parsed.fragment:
        raise ValueError("target_must_be_http_without_credentials_or_fragment")
    if parsed.hostname in {"localhost", "127.0.0.1"}:
        return
    try:
        address = ip_address(parsed.hostname or "")
    except ValueError as exc:
        raise ValueError("target_must_use_literal_local_address") from exc
    if address.is_unspecified or address.is_multicast or address.is_reserved or not (address.is_private or address.is_loopback or address.is_link_local):
        raise ValueError("target_must_be_local_or_private")


def _limit_child_resources() -> None:
    resource.setrlimit(resource.RLIMIT_CPU, (130, 130))
    resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_REPORT_BYTES, MAX_REPORT_BYTES))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


def run_scan(*, target: str, api_type: str, bmo_root: Path) -> dict[str, Any]:
    """Run BMODetector as an isolated, authorized local subprocess."""
    validate_scan_target(target)
    if api_type not in {"custom", "ollama", "openai"}:
        raise ValueError("unsupported_api_type")
    bmo_root = bmo_root.resolve()
    script = bmo_root / "bmo_detector.py"
    if not bmo_root.is_dir() or not script.is_file():
        return {"status": "unavailable", "reason": "BMO_ROOT_not_found"}
    if not _SCAN_LOCK.acquire(blocking=False):
        raise ScanBusyError("bmodetector_scan_in_progress")
    try:
        with tempfile.TemporaryDirectory(prefix="microcredit-bmo-", dir="/tmp") as output_dir_name:
            output_dir = Path(output_dir_name)
            command = [sys.executable, str(script), "-t", target, "--api-type", api_type, "--no-llm", "--format", "json", "--output-dir", str(output_dir), "--i-have-authorization"]
            safe_env = {"PATH": os.getenv("PATH", "/usr/bin:/bin"), "HOME": str(output_dir), "LANG": "C.UTF-8", "PYTHONNOUSERSITE": "1"}
            try:
                completed = subprocess.run(command, cwd=bmo_root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=safe_env, timeout=120, check=False, close_fds=True, start_new_session=True, preexec_fn=_limit_child_resources)
            except (OSError, subprocess.TimeoutExpired) as exc:
                return {"status": "unavailable", "reason": type(exc).__name__}
            result_file = output_dir / "results.json"
            if not result_file.exists():
                return {"status": "error", "exit_code": completed.returncode, "detail": "scanner_did_not_write_results"}
            if result_file.stat().st_size > MAX_REPORT_BYTES:
                return {"status": "error", "exit_code": completed.returncode, "detail": "scanner_report_too_large"}
            try:
                report = json.loads(result_file.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                return {"status": "error", "exit_code": completed.returncode, "detail": "scanner_report_invalid"}
            return {"status": "completed", "exit_code": completed.returncode, "report": report}
    finally:
        _SCAN_LOCK.release()


def scanner_root() -> Path:
    configured = os.getenv("BMO_ROOT", "")
    return Path(configured) if configured else Path()
