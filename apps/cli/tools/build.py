#!/usr/bin/env python3
"""Build ngkos into an executable with Nuitka.

Location: <project-root>/tools/build.py (alongside pyproject.toml)

One-time setup:
    uv add --dev "nuitka[onefile]"        # onefile extra = zstd compression, smaller binary
    uv add --dev patchelf                 # Linux only (or: sudo apt install patchelf)

Usage (from project root):
    uv run tools/build.py                 # single executable -> dist/ngkos
    uv run tools/build.py --install       # build and copy to a PATH directory
    uv run tools/build.py --standalone    # standalone folder (faster startup)
    uv run tools/build.py --fast          # skip LTO for faster builds, slightly larger output
    uv run tools/build.py --clean         # remove dist/ before building
    uv run tools/build.py --compiler msvc   # Windows: force Visual Studio Build Tools
    uv run tools/build.py --compiler mingw  # Windows: force winlibs-gcc (downloaded by Nuitka)
    uv run tools/build.py --dry-run       # print the Nuitka command without running it

C compiler prerequisites:
    Windows : Visual Studio Build Tools (C++), or let Nuitka download MinGW
    Linux   : sudo apt install gcc
    macOS   : xcode-select --install
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import time
import tomllib
from importlib.util import find_spec
from pathlib import Path

import click

ROOT = Path(__file__).resolve().parent.parent
ENTRY = ROOT / "src" / "ngkos_cli" / "__main__.py"
DIST = ROOT / "dist"
PYPROJECT = ROOT / "pyproject.toml"

APP_NAME = "ngkos"
APP_DESCRIPTION = "Daily cashbook in the terminal"
BUNDLED_PACKAGES = ("textual", "rich", "click")
METADATA_PACKAGES = ("textual",)
DEFAULT_VERSION = "0.1.0"
EXIT_PREREQ = 2
COMPILER_FLAGS = {
    "auto": (),
    "msvc": ("--msvc=latest",),
    "mingw": ("--mingw64",),
}


def read_version(pyproject: Path = PYPROJECT) -> str:
    """Read project version from pyproject.toml, falling back to DEFAULT_VERSION."""
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        return str(data["project"]["version"])
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return DEFAULT_VERSION


def build_command(
    *,
    mode: str,
    name: str,
    jobs: int,
    fast: bool,
    compiler: str,
    version: str,
    is_windows: bool,
) -> list[str]:
    """Assemble the `python -m nuitka ...` command."""
    cmd = [
        sys.executable,
        "-m",
        "nuitka",
        f"--{mode}",
        "--report=compilation-report.xml",
        "--assume-yes-for-downloads",
        "--remove-output",
        f"--output-dir={DIST}",
        f"--output-filename={name}",
        f"--jobs={jobs}",
    ]
    for pkg in BUNDLED_PACKAGES:
        cmd.extend((f"--include-package={pkg}", f"--include-package-data={pkg}"))
    cmd.extend(f"--include-distribution-metadata={pkg}" for pkg in METADATA_PACKAGES)
    if fast:
        cmd.append("--lto=no")
    if is_windows:
        cmd.extend(COMPILER_FLAGS[compiler])
        cmd.extend(
            (
                f"--product-name={name}",
                f"--product-version={version}",
                f"--file-description={APP_DESCRIPTION}",
            )
        )
    cmd.append(str(ENTRY))
    return cmd


def output_path(name: str, standalone: bool, is_windows: bool) -> Path:
    """Return the expected path to the built executable."""
    filename = name + (".exe" if is_windows else "")
    if standalone:
        return DIST / f"{ENTRY.stem}.dist" / filename
    return DIST / filename


def windows_build_env() -> dict[str, str]:
    """Return an env copy with non-winlibs gcc.exe directories removed from PATH."""
    env = dict(os.environ)
    for key in list(env):
        if key.upper() == "PATH":
            kept = [
                entry
                for entry in env[key].split(os.pathsep)
                if entry and not (Path(entry) / "gcc.exe").is_file()
            ]
            env[key] = os.pathsep.join(kept)
    return env


def check_prerequisites(system: str) -> list[str]:
    """Return a list of missing build prerequisites (empty means ready)."""
    issues: list[str] = []
    for pkg in ("nuitka", *BUNDLED_PACKAGES):
        if find_spec(pkg) is None:
            hint = 'uv add --dev "nuitka[onefile]"' if pkg == "nuitka" else f"uv add {pkg}"
            issues.append(f"Package '{pkg}' is not installed. Run: {hint}")
    if system == "Linux":
        if not (shutil.which("gcc") or shutil.which("cc")):
            issues.append("C compiler not found. Run: sudo apt install gcc")
        if not shutil.which("patchelf"):
            issues.append("patchelf not found. Run: uv add --dev patchelf")
    elif system == "Darwin" and not shutil.which("cc"):
        issues.append("C compiler not found. Run: xcode-select --install")
    return issues


def install_binary(binary: Path, is_windows: bool) -> None:
    """Copy the built executable into a user PATH directory and print setup hints if needed."""
    if is_windows:
        local_app_data = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        target_dir = local_app_data / APP_NAME / "bin"
    else:
        target_dir = Path.home() / ".local" / "bin"

    target_dir.mkdir(parents=True, exist_ok=True)
    dest = target_dir / binary.name
    shutil.copy2(binary, dest)
    dest.chmod(0o755)
    click.echo(f"✔ Installed to {dest}")

    if str(target_dir) in os.environ.get("PATH", "").split(os.pathsep):
        click.echo(f"  Run from anywhere: {APP_NAME}")
        return

    click.echo(f"  {target_dir} is not in PATH yet.")
    if is_windows:
        click.echo(
            '  PowerShell: [Environment]::SetEnvironmentVariable("Path", '
            f'$env:Path + ";{target_dir}", "User")  then restart your terminal.'
        )
    else:
        click.echo(f'  Add to ~/.bashrc or ~/.zshrc:  export PATH="{target_dir}:$PATH"')


@click.command(help="Build ngkos into an executable with Nuitka.")
@click.option("--standalone", is_flag=True, help="Build standalone folder instead of onefile.")
@click.option("--fast", is_flag=True, help="Disable LTO for faster builds.")
@click.option("--clean", is_flag=True, help="Remove dist/ before building.")
@click.option("--install", is_flag=True, help="Copy executable to user PATH (onefile only).")
@click.option("--dry-run", is_flag=True, help="Print the Nuitka command and exit.")
@click.option(
    "--compiler",
    type=click.Choice(tuple(COMPILER_FLAGS)),
    default="auto",
    show_default=True,
    help="Windows only: auto (Nuitka choice), msvc, or mingw (winlibs).",
)
@click.option("--name", default=APP_NAME, show_default=True, help="Executable name.")
@click.option(
    "--jobs",
    type=click.IntRange(min=1),
    default=os.cpu_count() or 2,
    show_default=True,
    help="Parallel compiler jobs.",
)
def main(
    standalone: bool,
    fast: bool,
    clean: bool,
    install: bool,
    dry_run: bool,
    compiler: str,
    name: str,
    jobs: int,
) -> None:
    system = platform.system()
    is_windows = system == "Windows"
    mode = "standalone" if standalone else "onefile"
    version = read_version()
    cmd = build_command(
        mode=mode,
        name=name,
        jobs=jobs,
        fast=fast,
        compiler=compiler,
        version=version,
        is_windows=is_windows,
    )

    if dry_run:
        click.echo(" \\\n  ".join(cmd))
        return
    if not ENTRY.is_file():
        click.echo(f"✘ Entry file not found: {ENTRY}", err=True)
        raise SystemExit(EXIT_PREREQ)
    if install and standalone:
        click.echo("✘ --install only supports onefile mode (omit --standalone).", err=True)
        raise SystemExit(EXIT_PREREQ)
    if issues := check_prerequisites(system):
        click.echo("✘ Missing prerequisites:", err=True)
        click.echo("\n".join(f"  - {issue}" for issue in issues), err=True)
        raise SystemExit(EXIT_PREREQ)
    if compiler != "auto" and not is_windows:
        click.echo("i --compiler only applies on Windows; ignoring.", err=True)
    if clean and DIST.exists():
        shutil.rmtree(DIST)

    env = windows_build_env() if is_windows else dict(os.environ)
    click.echo(
        f"▶ Building {name} {version} ({mode}, compiler: {compiler})"
        " — first build may take 10–30 minutes..."
    )

    started = time.monotonic()
    try:
        returncode = subprocess.run(cmd, cwd=ROOT, env=env, check=False).returncode
    except KeyboardInterrupt:
        click.echo("\nBuild cancelled.", err=True)
        raise SystemExit(130) from None

    if returncode != 0:
        click.echo(f"✘ Build failed (exit code {returncode}).", err=True)
        raise SystemExit(returncode)

    artifact = output_path(name, standalone, is_windows)
    size_mb = artifact.stat().st_size / (1024 * 1024)
    click.echo(f"✔ Done in {time.monotonic() - started:.0f}s: {artifact} ({size_mb:.1f} MB)")
    if install:
        install_binary(artifact, is_windows)


if __name__ == "__main__":
    main()
