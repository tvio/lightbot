# LightBot

Hra vytvořená pomocí Python Arcade frameworku.

📖 **Příručka hry:** Viz [PRIRUCKA.md](PRIRUCKA.md) pro kompletní popis hry, nepřátel, bonusů a strategie.

## Požadavky

- Python 3.12 nebo vyšší
- `uv` package manager
- Arcade 3.3.3 nebo vyšší
- PyYAML 6.0.3 nebo vyšší

## Instalace

### Windows

1. **Nainstaluj Python 3.12+**
   - Stáhni z [python.org](https://www.python.org/downloads/)
   - Při instalaci zaškrtni "Add Python to PATH"

2. **Nainstaluj uv**
   ```powershell
   # Pomocí PowerShell (spusť jako administrátor)
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   
   # Nebo pomocí pip
   pip install uv
   ```

3. **Naklonuj nebo stáhni projekt**
   ```powershell
   git clone <repository-url>
   cd lightbot
   ```

4. **Nainstaluj závislosti**
   ```powershell
   uv sync
   ```

5. **Spusť hru**
   ```powershell
   uv run python main.py
   ```

### Linux

1. **Nainstaluj Python 3.12+**
   ```bash
   # Ubuntu/Debian
   sudo apt update
   sudo apt install python3.12 python3.12-venv python3-pip
   
   # Fedora
   sudo dnf install python3.12 python3-pip
   
   # Arch Linux
   sudo pacman -S python python-pip
   ```

2. **Nainstaluj uv**
   ```bash
   # Pomocí curl
   curl -LsSf https://astral.sh/uv/install.sh | sh
   
   # Nebo pomocí pip
   pip install uv
   ```

3. **Naklonuj nebo stáhni projekt**
   ```bash
   git clone https://github.com/tvio/lightbot
   cd lightbot
   ```

4. **Nainstaluj závislosti**
   ```bash
   uv sync
   ```

5. **Spusť hru**
   ```bash
   uv run python main.py
   ```

### macOS

1. **Nainstaluj Python 3.12+**
   ```bash
   # Pomocí Homebrew (doporučeno)
   brew install python@3.12
   
   # Nebo stáhni z python.org
   ```

2. **Nainstaluj uv**
   ```bash
   # Pomocí curl
   curl -LsSf https://astral.sh/uv/install.sh | sh
   
   # Nebo pomocí pip
   pip install uv
   ```

3. **Naklonuj nebo stáhni projekt**
   ```bash
   git clone <repository-url>
   cd lightbot
   ```

4. **Nainstaluj závislosti**
   ```bash
   uv sync
   ```

5. **Spusť hru**
   ```bash
   uv run python main.py
   ```

## Sestavení instalačního balíčku

```bash
uv sync
uv run python build.py
```

Výsledek je ve složce `dist/` a vždy je pro systém, na kterém build běží (PyInstaller neumí build pro jiný systém):

| Systém | Soubor | Instalace |
|---|---|---|
| Linux (Ubuntu/Debian) | `lightbot_<verze>_amd64.deb` | `sudo apt install ./lightbot_<verze>_amd64.deb`, pak spustit z menu nebo příkazem `lightbot` |
| Windows | `LightBot-<verze>-windows-x64.zip` | rozbalit, spustit `LightBot.exe` |
| macOS | `LightBot-<verze>-macos-<arch>.dmg` | otevřít, přetáhnout LightBot do Aplikací |

- Verze se bere z `pyproject.toml`, nastavení buildu je v `packaging/lightbot.spec`.
- Do balíčku jde aktuální `game_config.yaml` a `online.yaml` (pokud existuje).
- Zabalená hra si high score ukládá do složky uživatele: Windows `%APPDATA%\LightBot`, macOS `~/Library/Application Support/LightBot`, Linux `~/.local/share/lightbot`.
- Na Linuxu hra potřebuje `ffmpeg` (přehrávání MP3); `.deb` si ho nainstaluje sám jako závislost.

## Automatický build (GitHub Actions)

Workflow `.github/workflows/build.yml` sestaví balíčky pro všechny tři systémy na strojích GitHubu
(Ubuntu 22.04, Windows, macOS Apple Silicon). U veřejného repozitáře je to zdarma.

**Jednorázové nastavení**
1. Pushni workflow do `main`: Actions se zapnou samy.
2. Online high score: na GitHubu *Settings → Secrets and variables → Actions → New repository secret*,
   název `ONLINE_YAML`, hodnota = celý obsah souboru `online.yaml`. Bez secretu bude high score jen lokální.
3. Kontrola: *Settings → Actions → General → Workflow permissions* musí povolit *Read and write*
   (potřeba pro vytvoření Release). Výchozí nastavení `permissions` ve workflow to obvykle stačí.

**Každý push do `main`** spustí build. Hotové balíčky jsou v záložce *Actions* → konkrétní běh → *Artifacts*
(stažení jen pro přihlášené, drží se 30 dní).

**Vydání verze** (trvalé odkazy ke stažení pro hráče):
```bash
# 1. zvyš version v pyproject.toml, např. 0.2.0, a commitni
git tag v0.2.0
git push origin v0.2.0
```
Workflow pak vytvoří *Release* `v0.2.0` se všemi třemi balíčky. Tag musí sedět s verzí v `pyproject.toml`.

Build lze spustit i ručně: *Actions → Build → Run workflow*.

**Upozornění pro hráče**: balíčky nejsou podepsané. Windows ukáže „Systém Windows ochránil váš počítač“
(*Další informace → Přesto spustit*), macOS „aplikaci nelze ověřit“
(*Nastavení systému → Soukromí a zabezpečení → Přesto otevřít*).

## Struktura projektu

- `main.py` - hlavní vstupní bod hry
- `player.py` - třídy hráče, min a bonusů
- `enemies/` - třídy nepřátel (BaseEnemy, Crab, Star, Torpedo, Prudic)
- `pict/` - sprite sheety a obrázky
- `music/` - hudební soubory
- `game_config.yaml` - konfigurace hry
- `infrastruktura.py` - sdílené utility funkce

## Ovládání

- **A+D** nebo **Šipky doleva doprava** - otáčení děla
- **Q** nebo **Enter** - použití vybraného předmětu (např. světelné bomby)
- **P** - pauza
- **Pravé tlačítko myši** - položení miny
- **Levé tlačítko myši** - výstřel laserem ve dne, v noci shockwave


