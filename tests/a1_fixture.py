"""Isolated A1 black-box fixture helpers.

Oracle: factory-brief/task.txt public A1 contract and FACTORY_ANSWER Q-0001 and the npm start frontend amendment.
Authority: normative. No Coder source is imported.
"""

from __future__ import annotations

import fcntl
import http.client
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
BACKEND_MODULE = BACKEND_DIR / "api" / "main.py"
FRONTEND_ENTRY = REPO_ROOT / "dist" / "server" / "entry.mjs"
BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = 8000
FRONTEND_HOST = "127.0.0.1"
SYNTHETIC_API_URL = "http://127.0.0.1:8000"
LOCAL_FRONTEND_ORIGIN = "http://127.0.0.1:8080"
FIXTURE_DB_PASSWORD = "a1-fixture-db-password-not-real"
UNAVAILABLE_DB_URL = (
    "postgresql+asyncpg://a1_fixture:"
    + FIXTURE_DB_PASSWORD
    + "@127.0.0.1:1/a1_fixture"
)
JWT_SECRET_32 = "0123456789abcdef0123456789abcdef"
JWT_SECRET_31 = "0123456789abcdef0123456789abcde"
JWT_SECRET_23 = "0123456789abcdef0123456"
LOCK_PATH = Path(tempfile.gettempdir()) / "centaur-a1-loopback-ports.lock"
START_TIMEOUT_S = 8.0
POLL_S = 0.05
SANDBOX_EXEC = Path("/usr/bin/sandbox-exec")
SANDBOX_PROFILE = """(version 1)
(allow default)
(deny network-outbound)
(allow network-outbound (remote ip "localhost:*"))
(allow network-inbound (local ip "localhost:*"))
(allow network-bind (local ip "localhost:*"))
"""
GENAI_MARKER_ENV = "A1_GENAI_ENTRY_MARKER"
FABRICATED_GEMINI_KEY = "a1-fabricated-gemini-key-not-real"


class PortLock:
    def __init__(self) -> None:
        self._fh = open(LOCK_PATH, "a+", encoding="utf-8")

    def __enter__(self) -> "PortLock":
        fcntl.flock(self._fh.fileno(), fcntl.LOCK_EX)
        return self

    def __exit__(self, *args: object) -> None:
        fcntl.flock(self._fh.fileno(), fcntl.LOCK_UN)
        self._fh.close()


def backend_python() -> str:
    for candidate in (
        BACKEND_DIR / ".venv" / "bin" / "python",
        REPO_ROOT / ".venv" / "bin" / "python",
    ):
        if candidate.is_file():
            return str(candidate)
    found = shutil.which("python3.12")
    if found:
        return found
    return sys.executable


def containment_available() -> bool:
    return SANDBOX_EXEC.is_file()


def contained_argv(argv: List[str]) -> List[str]:
    if not containment_available():
        raise RuntimeError("outbound containment is unavailable; refusing uncontained candidate launch")
    return [str(SANDBOX_EXEC), "-p", SANDBOX_PROFILE, *argv]


def containment_denied(output: str) -> bool:
    lowered = output.lower()
    return "sandbox-exec" in lowered or "operation not permitted" in lowered


def isolated_env(home: str, extra: Mapping[str, str]) -> Dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": home,
        "LANG": "C",
        "LC_ALL": "C",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUNBUFFERED": "1",
        "NO_PROXY": "127.0.0.1,localhost",
        "no_proxy": "127.0.0.1,localhost",
    }
    env.update(extra)
    return env


def valid_synthetic_backend_env() -> Dict[str, str]:
    return {
        "CENTAUR_DEPLOYMENT_MODE": "synthetic",
        "CENTAUR_DATABASE_URL": UNAVAILABLE_DB_URL,
        "CENTAUR_JWT_SECRET": JWT_SECRET_32,
        "CENTAUR_FRONTEND_URL": LOCAL_FRONTEND_ORIGIN,
        "CENTAUR_OAUTH_ENABLED": "false",
        "CENTAUR_EMBEDDINGS_ENABLED": "false",
    }


def allocate_loopback_port() -> int:
    sock = socket.socket()
    sock.bind((FRONTEND_HOST, 0))
    port = int(sock.getsockname()[1])
    sock.close()
    return port


def loopback_origin(port: int) -> str:
    return "http://127.0.0.1:" + str(port)


def valid_synthetic_frontend_env(port: int) -> Dict[str, str]:
    return {
        "CENTAUR_DEPLOYMENT_MODE": "synthetic",
        "CENTAUR_API_URL": SYNTHETIC_API_URL,
        "CENTAUR_FRONTEND_URL": loopback_origin(port),
        "HOST": FRONTEND_HOST,
        "PORT": str(port),
    }


def port_open(host: str, port: int) -> bool:
    sock = socket.socket()
    sock.settimeout(0.2)
    try:
        return sock.connect_ex((host, port)) == 0
    finally:
        sock.close()


def wait_until(predicate: Callable[[], bool], timeout_s: float = START_TIMEOUT_S) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(POLL_S)
    return predicate()


def http_request(
    host: str,
    port: int,
    method: str,
    path: str,
    headers: Optional[Mapping[str, str]] = None,
    body: Optional[bytes] = None,
) -> Tuple[int, Dict[str, str], bytes]:
    conn = http.client.HTTPConnection(host, port, timeout=3)
    try:
        conn.request(method, path, body=body, headers=dict(headers or {}))
        response = conn.getresponse()
        payload = response.read()
        header_map = {key.lower(): value for key, value in response.getheaders()}
        return response.status, header_map, payload
    finally:
        conn.close()


class ProcessFixture:
    def __init__(self, argv: List[str], cwd: Path, env: Mapping[str, str]) -> None:
        self.argv = argv
        self.cwd = cwd
        self.env = dict(env)
        self.proc: Optional[subprocess.Popen[bytes]] = None
        self.log_path: Optional[Path] = None
        self._log_fh = None

    def start(self) -> None:
        log = tempfile.NamedTemporaryFile(prefix="a1-proc-", suffix=".log", delete=False)
        self.log_path = Path(log.name)
        self._log_fh = log
        self.proc = subprocess.Popen(
            contained_argv(self.argv),
            cwd=str(self.cwd),
            env=self.env,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    def poll(self) -> Optional[int]:
        if self.proc is None:
            return None
        return self.proc.poll()

    def logs(self) -> str:
        if self._log_fh is not None:
            self._log_fh.flush()
        if self.log_path is None or not self.log_path.exists():
            return ""
        return self.log_path.read_text(encoding="utf-8", errors="replace")

    def stop(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            if not wait_until(lambda: self.proc is not None and self.proc.poll() is not None, 3.0):
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                wait_until(lambda: self.proc is not None and self.proc.poll() is not None, 2.0)
        if self._log_fh is not None:
            self._log_fh.close()
            self._log_fh = None
        if self.log_path is not None and self.log_path.exists():
            self.log_path.unlink()


def start_backend(extra_env: Mapping[str, str], home: str) -> ProcessFixture:
    fixture = ProcessFixture(
        [
            backend_python(),
            "-m",
            "uvicorn",
            "api.main:app",
            "--host",
            BACKEND_HOST,
            "--port",
            str(BACKEND_PORT),
        ],
        BACKEND_DIR,
        isolated_env(home, extra_env),
    )
    fixture.start()
    return fixture


def frontend_npm() -> Optional[str]:
    return shutil.which("npm")


def start_frontend(extra_env: Mapping[str, str], home: str) -> ProcessFixture:
    npm = frontend_npm()
    if npm is None:
        raise RuntimeError("npm is unavailable for canonical frontend start")
    fixture = ProcessFixture(
        [npm, "start"],
        REPO_ROOT,
        isolated_env(home, extra_env),
    )
    fixture.start()
    return fixture


def wait_listening(proc: ProcessFixture, host: str, port: int) -> bool:
    def ready() -> bool:
        if proc.poll() is not None:
            return False
        return port_open(host, port)

    return wait_until(ready)


def wait_exited(proc: ProcessFixture) -> bool:
    return wait_until(lambda: proc.poll() is not None)
