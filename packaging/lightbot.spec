# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec pro LightBot. Nespouštěj přímo, použij: uv run python build.py"""
import os
import sys
import tomllib
from pathlib import Path

ROOT = Path(SPECPATH).parent
APP_NAME = "LightBot"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
ICON = str(ROOT / "packaging" / "lightbot.png")  # PyInstaller si ho převede na .ico / .icns

# Data hry se zachovanou strukturou složek (hra je načítá relativně, viz os.chdir v main.py)
datas = [
    (str(ROOT / "game_config.yaml"), "."),
    (str(ROOT / "pict"), "pict"),
    (str(ROOT / "music"), "music"),
    (str(ROOT / "packaging" / "lightbot-night.png"), "packaging"),  # Ikona okna (WINDOW_ICON v main.py)
]
# Jen hotové hlášky - sounds/vzorky/ jsou pracovní soubory generuj_hlasy.py
datas += [(str(p), "sounds") for p in sorted((ROOT / "sounds").glob("*.wav"))]
# Online high score (URL + heslo) - v gitu není, do balíčku jen když existuje
if (ROOT / "online.yaml").exists():
    datas.append((str(ROOT / "online.yaml"), "."))

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    datas=datas,
    excludes=["tkinter"],
)
# Hook Arcade 3.3 ukládá soubor VERSION jako složku (arcade/VERSION/VERSION) a hra pak
# při startu hlásí ERROR "Unable to load version number" -> vrať ho na správné místo
_bad_version = os.path.join("arcade", "VERSION", "VERSION")
a.datas = [(os.path.join("arcade", "VERSION") if dest == _bad_version else dest, src, kind)
           for dest, src, kind in a.datas]

if sys.platform.startswith("linux"):
    # Knihovny, které se na Linuxu nesmí přibalit - hra musí použít ty ze systému hráče:
    # - libstdc++/libgcc_s: ovladač grafiky (Mesa) se načítá do procesu hry a potřebuje
    #   verzi ze systému. Starší přibalená (build na Ubuntu 22.04) -> ovladač se nenačte
    #   a hra spadne s "Unable to create an OpenGL 3.3+ context".
    # - gdiplus.dll a vše, co táhne (X11, cairo, glib...): pyglet na ni odkazuje jen ve
    #   Windows kódu, ale runner GitHubu má Mono a PyInstaller ji najde i na Linuxu.
    #   Přibalené X11 knihovny by kolidovaly s grafikou systému.
    # Knihovny s hashem v názvu (libXau-154567c4.so...) patří Pillow a zůstávají.
    import re
    _system_only = re.compile(
        r"^(libstdc\+\+\.so|libgcc_s\.so|gdiplus\.dll"
        r"|libX\w*\.so|libxcb-(render|shm)\.so|libGL|libEGL|libdrm|libgbm"
        r"|libcairo|libpixman|libfontconfig|libfreetype\.so|libglib-2|libpcre|libexif|libgif|libjbig"
        r"|libtiff\.so|libjpeg\.so|libpng16\.so|libwebp\.so|libdeflate|libzstd|liblzma\.so"
        r"|libbrotli(common|dec)\.so|libbsd|libmd\.so|libuuid|libexpat)")
    _removed = [dest for dest, _, _ in a.binaries if _system_only.match(os.path.basename(dest))]
    a.binaries = [b for b in a.binaries if not _system_only.match(os.path.basename(b[0]))]
    print(f"LightBot: vynechané systémové knihovny ({len(_removed)}): {', '.join(sorted(_removed))}")

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    console=False,  # Bez okna terminálu na Windows / macOS
    icon=ICON,
)
coll = COLLECT(exe, a.binaries, a.datas, name=APP_NAME)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name=f"{APP_NAME}.app",
        icon=ICON,
        bundle_identifier="io.github.tvio.lightbot",
        version=VERSION,
        info_plist={"NSHighResolutionCapable": True},
    )
