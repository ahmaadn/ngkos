#!/usr/bin/env python3
"""Build ngkos menjadi executable dengan Nuitka.

Letak file: <root-project>/tools/build.py  (sejajar dengan pyproject.toml)

Persiapan sekali saja:
    uv add --dev "nuitka[onefile]"        # extra onefile = kompresi zstandard, hasil lebih kecil
    uv add --dev patchelf                 # khusus Linux (alternatif: sudo apt install patchelf)

Pemakaian (dari root project):
    uv run tools/build.py                 # satu file executable -> dist/ngkos
    uv run tools/build.py --install       # build, lalu salin ke folder PATH
    uv run tools/build.py --standalone    # folder mandiri (start lebih cepat)
    uv run tools/build.py --fast          # tanpa LTO: build lebih cepat, hasil sedikit lebih besar
    uv run tools/build.py --clean         # hapus dist/ dulu sebelum build
    uv run tools/build.py --compiler msvc   # Windows: paksa Visual Studio Build Tools
    uv run tools/build.py --compiler mingw  # Windows: paksa winlibs-gcc (diunduh Nuitka)
    uv run tools/build.py --dry-run       # hanya tampilkan perintah Nuitka

Prasyarat compiler C:
    Windows : Visual Studio Build Tools (C++), atau biarkan Nuitka mengunduh MinGW
    Linux   : sudo apt install gcc
    macOS   : xcode-select --install
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path
from typing import Final, Literal

type Mode = Literal["onefile", "standalone"]
type Compiler = Literal["auto", "msvc", "mingw"]

ROOT: Final = Path(__file__).resolve().parent.parent
ENTRY: Final = ROOT / "src" / "ngkos_cli" / "__main__.py"
DIST: Final = ROOT / "dist"
PYPROJECT: Final = ROOT / "pyproject.toml"

APP_NAME: Final = "ngkos"
DESKRIPSI: Final = "Buku kas harian anak kos di terminal"
PAKET_DIBUNDEL: Final = ("textual", "rich", "click")
PAKET_METADATA: Final = ("textual",)
VERSI_DEFAULT: Final = "0.1.0"
EXIT_PRASYARAT: Final = 2
OPSI_COMPILER: Final[Mapping[Compiler, tuple[str, ...]]] = {
    "auto": (),
    "msvc": ("--msvc=latest",),
    "mingw": ("--mingw64",),
}


@dataclass(frozen=True, slots=True)
class KonfigurasiBuild:
    """Semua pilihan yang menentukan perintah Nuitka."""

    nama: str
    mode: Mode
    entry: Path
    output_dir: Path
    versi: str
    jobs: int
    cepat: bool
    windows: bool
    compiler: Compiler = "auto"


# ============================================================================
# Fungsi murni
# ============================================================================


def susun_perintah(cfg: KonfigurasiBuild) -> list[str]:
    """Susun perintah `python -m nuitka ...` dari konfigurasi."""
    perintah = [
        sys.executable,
        "-m",
        "nuitka",
        f"--{cfg.mode}",
        "--report=compilation-report.xml",
        "--assume-yes-for-downloads",
        "--remove-output",
        f"--output-dir={cfg.output_dir}",
        f"--output-filename={cfg.nama}",
        f"--jobs={cfg.jobs}",
    ]
    for paket in PAKET_DIBUNDEL:
        perintah += [f"--include-package={paket}", f"--include-package-data={paket}"]
    perintah += [f"--include-distribution-metadata={paket}" for paket in PAKET_METADATA]
    if cfg.cepat:
        perintah.append("--lto=no")
    if cfg.windows:
        perintah += OPSI_COMPILER[cfg.compiler]
        perintah += [
            f"--product-name={cfg.nama}",
            f"--product-version={cfg.versi}",
            f"--file-description={DESKRIPSI}",
        ]
    perintah.append(str(cfg.entry))
    return perintah


def lokasi_hasil(cfg: KonfigurasiBuild) -> Path:
    """Lokasi file executable hasil build."""
    nama_file = cfg.nama + (".exe" if cfg.windows else "")
    if cfg.mode == "onefile":
        return cfg.output_dir / nama_file
    return cfg.output_dir / f"{cfg.entry.stem}.dist" / nama_file


def path_tanpa_gcc(
    path_env: str,
    ada_gcc: Callable[[Path], bool],
    pemisah: str = os.pathsep,
) -> str:
    """PATH tanpa folder yang berisi gcc.exe.

    Nuitka di Windows mengabaikan gcc selain winlibs miliknya sendiri dan
    mengeluh. Dengan membuang folder itu dari PATH *proses build saja*,
    MSYS2 dkk. tetap utuh untuk keperluan lain.
    """
    sisa = [
        item for item in path_env.split(pemisah) if item and not ada_gcc(Path(item))
    ]
    return pemisah.join(sisa)


def env_tanpa_gcc(
    env: Mapping[str, str],
    ada_gcc: Callable[[Path], bool],
    pemisah: str = os.pathsep,
) -> dict[str, str]:
    """Salinan `env` dengan PATH sudah dibersihkan (nama variabel tak peka huruf besar/kecil)."""
    salinan = dict(env)
    kunci = next((nama for nama in salinan if nama.upper() == "PATH"), None)
    if kunci is not None:
        salinan[kunci] = path_tanpa_gcc(salinan[kunci], ada_gcc, pemisah)
    return salinan


def folder_pasang(windows: bool, lingkungan: dict[str, str] | None = None) -> Path:
    """Folder tujuan untuk `--install`."""
    env = os.environ if lingkungan is None else lingkungan
    if windows:
        dasar = Path(env.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
        return dasar / APP_NAME / "bin"
    return Path.home() / ".local" / "bin"


def ada_di_path(folder: Path, path_env: str) -> bool:
    """Cek apakah `folder` sudah ada di variabel PATH."""
    return str(folder) in path_env.split(os.pathsep)


def baca_versi(pyproject: Path) -> str:
    """Ambil versi dari pyproject.toml; pakai default jika gagal."""
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        return str(data["project"]["version"])
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return VERSI_DEFAULT


def _perintah_pasang(nama: str) -> str:
    if nama == "nuitka":
        return 'uv add --dev "nuitka[onefile]"'
    return f"uv add {nama}"


def cari_masalah(
    sistem: str, ada_modul: dict[str, bool], ada_alat: dict[str, bool]
) -> list[str]:
    """Daftar prasyarat yang belum terpenuhi (kosong = siap build)."""
    masalah = [
        f"Paket '{nama}' belum terpasang. Jalankan: {_perintah_pasang(nama)}"
        for nama, ada in ada_modul.items()
        if not ada
    ]
    if sistem == "Linux":
        if not (ada_alat.get("gcc") or ada_alat.get("cc")):
            masalah.append("Compiler C tidak ditemukan. Jalankan: sudo apt install gcc")
        if not ada_alat.get("patchelf"):
            masalah.append("patchelf tidak ditemukan. Jalankan: uv add --dev patchelf")
    if sistem == "Darwin" and not ada_alat.get("cc"):
        masalah.append("Compiler C tidak ditemukan. Jalankan: xcode-select --install")
    return masalah


# ============================================================================
# I/O
# ============================================================================


def periksa_prasyarat() -> list[str]:
    modul = {nama: find_spec(nama) is not None for nama in ("nuitka", *PAKET_DIBUNDEL)}
    alat = {nama: shutil.which(nama) is not None for nama in ("gcc", "cc", "patchelf")}
    return cari_masalah(platform.system(), modul, alat)


def ada_gcc_exe(folder: Path) -> bool:
    return (folder / "gcc.exe").is_file()


def jalankan_build(perintah: Sequence[str], env: Mapping[str, str]) -> int:
    try:
        return subprocess.run(perintah, cwd=ROOT, env=dict(env), check=False).returncode
    except KeyboardInterrupt:
        print("\nBuild dibatalkan.", file=sys.stderr)
        return 130


def pasang(hasil: Path, windows: bool) -> None:
    """Salin executable ke folder PATH pengguna dan beri petunjuk jika perlu."""
    tujuan = folder_pasang(windows)
    tujuan.mkdir(parents=True, exist_ok=True)
    salinan = tujuan / hasil.name
    shutil.copy2(hasil, salinan)
    salinan.chmod(0o755)
    print(f"✔ Terpasang di {salinan}")
    if ada_di_path(tujuan, os.environ.get("PATH", "")):
        print(f"  Jalankan dari mana saja: {APP_NAME}")
        return
    print(f"  Folder {tujuan} belum ada di PATH.")
    print(f"  {_petunjuk_path(tujuan, windows)}")


def _petunjuk_path(folder: Path, windows: bool) -> str:
    if windows:
        return (
            'PowerShell: [Environment]::SetEnvironmentVariable("Path", '
            f'$env:Path + ";{folder}", "User")  lalu buka ulang terminal.'
        )
    return f'Tambahkan ke ~/.bashrc atau ~/.zshrc:  export PATH="{folder}:$PATH"'


def ukuran_mb(path: Path) -> float:
    return path.stat().st_size / (1024 * 1024)


# ============================================================================
# CLI
# ============================================================================


def bangun_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build ngkos menjadi executable dengan Nuitka."
    )
    parser.add_argument(
        "--standalone", action="store_true", help="folder mandiri, bukan satu file"
    )
    parser.add_argument(
        "--fast", action="store_true", help="tanpa LTO: build lebih cepat"
    )
    parser.add_argument(
        "--clean", action="store_true", help="hapus dist/ sebelum build"
    )
    parser.add_argument(
        "--install", action="store_true", help="salin hasil ke folder PATH (onefile)"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="hanya tampilkan perintah"
    )
    parser.add_argument(
        "--compiler",
        choices=tuple(OPSI_COMPILER),
        default="auto",
        help="khusus Windows: auto (Nuitka memilih), msvc, atau mingw (winlibs)",
    )
    parser.add_argument(
        "--name", default=APP_NAME, help=f"nama executable (default {APP_NAME})"
    )
    parser.add_argument(
        "--jobs", type=int, default=os.cpu_count() or 2, help="jumlah proses compiler"
    )
    return parser


def konfigurasi_dari(args: argparse.Namespace) -> KonfigurasiBuild:
    mode: Mode = "standalone" if args.standalone else "onefile"
    return KonfigurasiBuild(
        nama=args.name,
        mode=mode,
        entry=ENTRY,
        output_dir=DIST,
        versi=baca_versi(PYPROJECT),
        jobs=max(1, args.jobs),
        cepat=args.fast,
        windows=platform.system() == "Windows",
        compiler=args.compiler,
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = bangun_parser().parse_args(argv)
    cfg = konfigurasi_dari(args)
    perintah = susun_perintah(cfg)
    if args.dry_run:
        print(" \\\n  ".join(perintah))
        return 0
    if not cfg.entry.is_file():
        print(f"✘ File utama tidak ditemukan: {cfg.entry}", file=sys.stderr)
        return EXIT_PRASYARAT
    if args.install and cfg.mode != "onefile":
        print(
            "✘ --install hanya untuk mode onefile (tanpa --standalone).",
            file=sys.stderr,
        )
        return EXIT_PRASYARAT
    if masalah := periksa_prasyarat():
        print("✘ Prasyarat belum lengkap:", file=sys.stderr)
        print("\n".join(f"  - {item}" for item in masalah), file=sys.stderr)
        return EXIT_PRASYARAT
    if cfg.compiler != "auto" and not cfg.windows:
        print("ℹ --compiler hanya berlaku di Windows; diabaikan.", file=sys.stderr)
    if args.clean and DIST.exists():
        shutil.rmtree(DIST)
    env = env_tanpa_gcc(os.environ, ada_gcc_exe) if cfg.windows else dict(os.environ)
    print(
        f"▶ Build {cfg.nama} {cfg.versi} ({cfg.mode}, compiler: {cfg.compiler}) — build pertama bisa 10–30 menit..."
    )
    mulai = time.monotonic()
    kode = jalankan_build(perintah, env)
    if kode != 0:
        print(f"✘ Build gagal (exit code {kode}).", file=sys.stderr)
        return kode
    hasil = lokasi_hasil(cfg)
    print(
        f"✔ Selesai dalam {time.monotonic() - mulai:.0f} detik: {hasil} ({ukuran_mb(hasil):.1f} MB)"
    )
    if args.install:
        pasang(hasil, cfg.windows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
