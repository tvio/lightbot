"""Sestaví instalační balíček hry pro systém, na kterém běží.

    uv run python build.py

Výstup v dist/:
    Linux:   lightbot_<verze>_<arch>.deb          (Ubuntu / Debian)
    Windows: LightBot-<verze>-windows-<arch>.zip  (rozbalit, spustit LightBot.exe)
    macOS:   LightBot-<verze>-macos-<arch>.dmg    (přetáhnout do Aplikací)

PyInstaller neumí build pro jiný systém - Windows verze vzniká na Windows,
macOS verze na Macu (nebo na GitHub Actions runnerech).
Verze se bere z pyproject.toml. Pokud existuje online.yaml, přibalí se.
"""
import os
import platform
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
SPEC = ROOT / "packaging" / "lightbot.spec"
DEBIAN_ICON = ROOT / "packaging" / "lightbot-night.png"

APP_NAME = "LightBot"
PKG_NAME = "lightbot"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
HOMEPAGE = "https://github.com/tvio/lightbot"
MAINTAINER = "tvio <tvio@users.noreply.github.com>"
SUMMARY = "Arkádová hra: světelný robot proti příšerám"
SUMMARY_EN = "Arcade game: a light robot against monsters"


def run_pyinstaller():
    """Zabalí hru do dist/LightBot/ (na macOS i dist/LightBot.app)"""
    shutil.rmtree(BUILD, ignore_errors=True)
    shutil.rmtree(DIST, ignore_errors=True)
    if not (ROOT / "online.yaml").exists():
        print("VAROVÁNÍ: online.yaml chybí - zabalená hra bude mít high score jen lokálně")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                    "--distpath", str(DIST), "--workpath", str(BUILD), str(SPEC)], check=True)


def build_deb() -> Path:
    """Linux: .deb s hrou v /opt/lightbot, příkazem lightbot a položkou v menu aplikací"""
    arch = subprocess.run(["dpkg", "--print-architecture"], capture_output=True, text=True,
                          check=True).stdout.strip()
    root = BUILD / "deb"
    shutil.rmtree(root, ignore_errors=True)

    shutil.copytree(DIST / APP_NAME, root / "opt" / PKG_NAME, symlinks=True)

    bin_dir = root / "usr" / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / PKG_NAME).symlink_to(f"/opt/{PKG_NAME}/{APP_NAME}")

    icon_dir = root / "usr" / "share" / "icons" / "hicolor" / "512x512" / "apps"
    icon_dir.mkdir(parents=True)
    shutil.copy(DEBIAN_ICON, icon_dir / f"{PKG_NAME}.png")

    apps_dir = root / "usr" / "share" / "applications"
    apps_dir.mkdir(parents=True)
    (apps_dir / f"{PKG_NAME}.desktop").write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        f"Comment={SUMMARY_EN}\n"
        f"Comment[cs]={SUMMARY}\n"
        f"Exec={PKG_NAME}\n"
        f"Icon={PKG_NAME}\n"
        "Terminal=false\n"
        # Spáruje běžící okno s touto položkou (ikona v panelu) - viz set_wm_class v main.py
        f"StartupWMClass={PKG_NAME}\n"
        "Categories=Game;ArcadeGame;\n",
        encoding="utf-8")

    installed_kb = sum(f.stat().st_size for f in root.rglob("*")
                       if f.is_file() and not f.is_symlink()) // 1024
    debian_dir = root / "DEBIAN"
    debian_dir.mkdir()
    # ffmpeg: pyglet jím na Linuxu dekóduje MP3 hudbu (bez něj hra spadne při startu hudby)
    (debian_dir / "control").write_text(
        f"Package: {PKG_NAME}\n"
        f"Version: {VERSION}\n"
        "Section: games\n"
        "Priority: optional\n"
        f"Architecture: {arch}\n"
        "Depends: ffmpeg, libgl1, libpulse0, libstdc++6\n"
        f"Installed-Size: {installed_kb}\n"
        f"Maintainer: {MAINTAINER}\n"
        f"Homepage: {HOMEPAGE}\n"
        f"Description: {SUMMARY_EN}\n"
        " LightBot, a game made with Python Arcade.\n"
        " Start it from the application menu or with the command: lightbot\n",
        encoding="utf-8")

    # Práva jako u běžných balíčků: složky 755, spustitelné soubory 755, ostatní 644
    root.chmod(0o755)
    for p in root.rglob("*"):
        if p.is_symlink():
            continue
        if p.is_dir():
            p.chmod(0o755)
        else:
            p.chmod(0o755 if os.access(p, os.X_OK) else 0o644)

    out = DIST / f"{PKG_NAME}_{VERSION}_{arch}.deb"
    subprocess.run(["dpkg-deb", "--build", "--root-owner-group", str(root), str(out)], check=True)
    return out


def build_zip() -> Path:
    """Windows: zip se složkou LightBot (LightBot.exe + _internal)"""
    machine = platform.machine().lower()
    arch = {"amd64": "x64", "x86_64": "x64"}.get(machine, machine)
    base = DIST / f"{APP_NAME}-{VERSION}-windows-{arch}"
    return Path(shutil.make_archive(str(base), "zip", root_dir=DIST, base_dir=APP_NAME))


def build_dmg() -> Path:
    """macOS: .dmg s LightBot.app a zástupcem složky Aplikace (instalace přetažením)"""
    stage = BUILD / "dmg"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    shutil.copytree(DIST / f"{APP_NAME}.app", stage / f"{APP_NAME}.app", symlinks=True)
    (stage / "Applications").symlink_to("/Applications")

    out = DIST / f"{APP_NAME}-{VERSION}-macos-{platform.machine()}.dmg"
    subprocess.run(["hdiutil", "create", "-volname", APP_NAME, "-srcfolder", str(stage),
                    "-ov", "-format", "UDZO", str(out)], check=True)
    return out


def main():
    # Windows konzole / CI log nemusí být v UTF-8 - ať čeština neshodí build
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(f"Build {APP_NAME} {VERSION} pro {sys.platform} ({platform.machine()})", flush=True)
    run_pyinstaller()
    if sys.platform.startswith("linux"):
        out = build_deb()
    elif sys.platform == "win32":
        out = build_zip()
    elif sys.platform == "darwin":
        out = build_dmg()
    else:
        sys.exit(f"Nepodporovaný systém: {sys.platform}")
    print(f"\nHotovo: {out} ({out.stat().st_size / 1024 / 1024:.0f} MB)")


if __name__ == "__main__":
    main()
