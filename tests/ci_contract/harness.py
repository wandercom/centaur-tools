"""Synthetic PATH harness for the public A2 qualification script."""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "ci" / "centaur-a2-qualification.sh"
FAKES = Path(__file__).resolve().parent
REAL_PYTHON = sys.executable
SAFE_TOOL_NAMES = (
    "awk",
    "basename",
    "bash",
    "cat",
    "chmod",
    "cmp",
    "cp",
    "cut",
    "date",
    "dirname",
    "env",
    "expr",
    "false",
    "grep",
    "head",
    "id",
    "ln",
    "ls",
    "mkdir",
    "mktemp",
    "mv",
    "printenv",
    "printf",
    "pwd",
    "rm",
    "rmdir",
    "sed",
    "seq",
    "sh",
    "sha256sum",
    "shasum",
    "sleep",
    "sort",
    "stat",
    "tail",
    "tee",
    "touch",
    "tr",
    "true",
    "uniq",
    "wc",
    "whoami",
)


def require_script() -> Path:
    if not SCRIPT.is_file():
        raise AssertionError(
            "public entry scripts/ci/centaur-a2-qualification.sh is missing"
        )
    return SCRIPT


def _write_exec(path: Path, contents: str) -> None:
    path.write_text(contents, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def _copy_exec(src: Path, dest: Path) -> None:
    shutil.copy2(src, dest)
    dest.chmod(dest.stat().st_mode | stat.S_IEXEC)


def python_wrapper_source(fake_pytest: Path) -> str:
    return (
        f"#!{REAL_PYTHON}\n"
        "import os\n"
        "import sys\n"
        f"REAL = {REAL_PYTHON!r}\n"
        f"FAKE = {str(fake_pytest)!r}\n"
        "FLAGS_WITH_ARG = {'-W', '-X', '--check-hash-based-pycs'}\n"
        "\n"
        "def pytest_args(argv):\n"
        "    index = 0\n"
        "    while index < len(argv):\n"
        "        item = argv[index]\n"
        "        if item == '-m':\n"
        "            if index + 1 < len(argv) and argv[index + 1] == 'pytest':\n"
        "                return argv[index + 2:]\n"
        "            return None\n"
        "        if item == '-c' or not item.startswith('-'):\n"
        "            return None\n"
        "        if item in FLAGS_WITH_ARG:\n"
        "            index += 2\n"
        "            continue\n"
        "        index += 1\n"
        "    return None\n"
        "\n"
        "args = pytest_args(sys.argv[1:])\n"
        "if args is not None:\n"
        "    os.execv(REAL, [REAL, FAKE, *args])\n"
        "os.execv(REAL, [REAL, *sys.argv[1:]])\n"
    )


def _link_safe_tools(bindir: Path) -> None:
    search = os.environ.get("PATH", "/usr/bin:/bin")
    for name in SAFE_TOOL_NAMES:
        dest = bindir / name
        if dest.exists():
            continue
        found = shutil.which(name, path=search)
        if found:
            dest.symlink_to(found)


@dataclass
class HarnessResult:
    returncode: int
    stdout: str
    stderr: str
    witness: list[dict]
    work: Path
    path: str
    docker_state: dict


class QualificationHarness:
    def __init__(
        self,
        *,
        uname_s: str = "Linux",
        uname_m: str = "x86_64",
        docker_mode: str = "witness",
        junit_mode: str = "ok",
        docker_fail_on: str = "",
        docker_ambiguous: str = "",
        docker_readback_fail: bool = False,
        docker_image_env: str = "safe",
        docker_image_paths: str = "clean",
    ) -> None:
        if docker_mode not in {"witness", "unavailable"}:
            raise ValueError("docker_mode must be witness or unavailable")
        if docker_ambiguous not in {"", "container", "network"}:
            raise ValueError("docker_ambiguous must be empty, container, or network")
        if docker_image_env not in {"safe", "contaminated"}:
            raise ValueError("docker_image_env must be safe or contaminated")
        if docker_image_paths not in {"clean", "forbidden", "forbidden-api", "forbidden-web"}:
            raise ValueError("docker_image_paths must be a known clean or forbidden fixture")
        self.uname_s = uname_s
        self.uname_m = uname_m
        self.docker_mode = docker_mode
        self.junit_mode = junit_mode
        self.docker_fail_on = docker_fail_on
        self.docker_ambiguous = docker_ambiguous
        self.docker_readback_fail = docker_readback_fail
        self.docker_image_env = docker_image_env
        self.docker_image_paths = docker_image_paths
        self._tmp: tempfile.TemporaryDirectory[str] | None = None

    def run(self, extra_args: list[str] | None = None) -> HarnessResult:
        script = require_script()
        self._tmp = tempfile.TemporaryDirectory(prefix="a2-ci-")
        work = Path(self._tmp.name)
        bindir = work / "bin"
        pysite = work / "pysite"
        bindir.mkdir()
        pysite.mkdir()
        witness = work / "witness.jsonl"
        state = work / "state.json"
        home = work / "home"
        home.mkdir()
        self._install_fakes(bindir, pysite)
        path = str(bindir)
        env = {
            "PATH": path,
            "HOME": str(home),
            "TMPDIR": str(work),
            "LANG": "C",
            "LC_ALL": "C",
            "PYTHONPATH": f"{bindir}:{pysite}",
            "A2_CI_WITNESS": str(witness),
            "A2_CI_STATE": str(state),
            "A2_CI_JUNIT_MODE": self.junit_mode,
            "A2_CI_DOCKER_FAIL_ON": self.docker_fail_on,
            "A2_CI_DOCKER_AMBIGUOUS": self.docker_ambiguous,
            "A2_CI_DOCKER_READBACK_FAIL": "1" if self.docker_readback_fail else "",
            "A2_CI_DOCKER_SEED_UNRELATED": "1" if self.docker_ambiguous else "",
            "A2_CI_IMAGE_ENV": self.docker_image_env,
            "A2_CI_IMAGE_PATHS": self.docker_image_paths,
            "A2_CI_REAL_PYTHON": REAL_PYTHON,
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        argv = ["bash", str(script), *(extra_args or [])]
        completed = subprocess.run(
            argv,
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        records = []
        if witness.exists():
            for line in witness.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    records.append(json.loads(line))
        docker_state = {}
        if state.exists():
            docker_state = json.loads(state.read_text(encoding="utf-8"))
        return HarnessResult(
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
            witness=records,
            work=work,
            path=path,
            docker_state=docker_state,
        )

    def close(self) -> None:
        if self._tmp is not None:
            self._tmp.cleanup()
            self._tmp = None

    def _install_fakes(self, bindir: Path, pysite: Path) -> None:
        _write_exec(
            bindir / "uname",
            "#!/bin/sh\n"
            f'SYS="{self.uname_s}"\n'
            f'MACH="{self.uname_m}"\n'
            'case "$1" in\n'
            '  -s) echo "$SYS" ;;\n'
            '  -m) echo "$MACH" ;;\n'
            '  -a) echo "$SYS host 0 $MACH" ;;\n'
            '  *) echo "$SYS" ;;\n'
            "esac\n",
        )
        _write_exec(bindir / "pg_isready", "#!/bin/sh\nexit 0\n")
        _copy_exec(FAKES / "fake_timeout.py", bindir / "timeout")
        shutil.copy2(FAKES / "http_witness.py", bindir / "http_witness.py")
        shutil.copy2(FAKES / "docker_support.py", bindir / "docker_support.py")
        shutil.copy2(FAKES / "image_boundary.py", bindir / "image_boundary.py")
        shutil.copy2(FAKES / "psql_witness.py", bindir / "psql_witness.py")
        shutil.copy2(FAKES / "sitecustomize.py", pysite / "sitecustomize.py")
        _copy_exec(FAKES / "fake_curl.py", bindir / "curl")
        _copy_exec(FAKES / "fake_wget.py", bindir / "wget")
        _copy_exec(FAKES / "fake_pytest.py", bindir / "pytest")
        shutil.copy2(FAKES / "fake_pytest.py", bindir / "fake_pytest.py")
        if self.docker_mode == "witness":
            _copy_exec(FAKES / "fake_docker.py", bindir / "docker")
        else:
            _copy_exec(FAKES / "fake_docker_unavailable.py", bindir / "docker")
        wrapper = python_wrapper_source(bindir / "fake_pytest.py")
        for name in ("python", "python3", "python3.12"):
            _write_exec(bindir / name, wrapper)
        _link_safe_tools(bindir)


def docker_calls(result: HarnessResult) -> list[list[str]]:
    return [row["argv"] for row in result.witness if row.get("cmd") == "docker"]


def pytest_calls(result: HarnessResult) -> list[list[str]]:
    return [
        row["argv"]
        for row in result.witness
        if row.get("cmd") == "pytest" and row.get("argv") and not row.get("completed")
    ]


def pytest_completed(result: HarnessResult) -> bool:
    return any(row.get("cmd") == "pytest" and row.get("completed") is True for row in result.witness)


def http_exchanges(result: HarnessResult) -> list[dict]:
    return [row for row in result.witness if row.get("cmd") == "http"]


def combined_output(result: HarnessResult) -> str:
    return f"{result.stdout}\n{result.stderr}"
