"""
LightBot - jméno hráče a tabulka nejlepších výsledků

Lokální data (vždy) v lightbot_data.json vedle hry (zabalená hra: ve složce uživatele, viz _data_dir):
{
  "last_name": "PETR",
  "scores":  [{"name", "score", "time", "difficulty", "date"}, ...],  # top 20 z tohoto PC pro každou obtížnost
  "pending": [...]   # výsledky, které se zatím nepovedlo odeslat online
}

Online (volitelně) přes Google Apps Script - adresa a heslo v online.yaml:
    url: "https://script.google.com/macros/s/.../exec"
    secret: "heslo ze skriptu"
Bez online.yaml (nebo bez internetu) hra funguje jen lokálně.

Síťová komunikace běží ve vláknech na pozadí, aby se hra nezasekávala.
Výsledky si hlavní vlákno vyzvedne přes poll_online() (arcade objekty se
smí vytvářet jen v hlavním vlákně).
"""
import json
import os
import re
import sys
import threading
import urllib.request
from datetime import datetime
from typing import List, Optional

import yaml

BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def _data_dir() -> str:
    """Kam ukládat lightbot_data.json.

    Ze zdrojáků vedle hry. Zabalená hra do složky uživatele - složka programu
    bývá po instalaci jen pro čtení (/opt, Program Files, LightBot.app)."""
    if not getattr(sys, "frozen", False):
        return BASE_DIR
    if sys.platform == "win32":
        path = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "LightBot")
    elif sys.platform == "darwin":
        path = os.path.expanduser("~/Library/Application Support/LightBot")
    else:
        path = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"),
                            "lightbot")
    try:
        os.makedirs(path, exist_ok=True)
    except OSError as e:
        print(f"VAROVÁNÍ: Nelze vytvořit {path}: {e}")
    return path


DATA_FILE = os.path.join(_data_dir(), "lightbot_data.json")
ONLINE_CONFIG_FILE = os.path.join(BASE_DIR, "online.yaml")
MAX_SCORES = 20       # Kolik výsledků se lokálně drží - pro každou obtížnost zvlášť
NAME_MAX_LENGTH = 12  # Nejdelší povolené jméno
NETWORK_TIMEOUT = 15  # Sekundy

# Obtížnosti v tabulce (klíč = DIFFICULTY_SCALES v main.py)
DIFFICULTY_ADULT = "normal"
DIFFICULTY_KIDS = "pro děti"

_file_lock = threading.Lock()


# ============================================================================
# Lokální soubor
# ============================================================================

def _load() -> dict:
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            data.setdefault("last_name", "")
            data.setdefault("scores", [])
            data.setdefault("pending", [])
            return data
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"VAROVÁNÍ: Nelze načíst {DATA_FILE}: {e}")
    return {"last_name": "", "scores": [], "pending": []}


def _save(data: dict):
    try:
        tmp = DATA_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, DATA_FILE)  # Atomicky - při pádu nezůstane rozbitý soubor
    except Exception as e:
        print(f"VAROVÁNÍ: Nelze uložit {DATA_FILE}: {e}")


def load_last_name() -> str:
    """Jméno z posledního spuštění (pro předvyplnění)"""
    with _file_lock:
        return str(_load().get("last_name", ""))


def save_last_name(name: str):
    with _file_lock:
        data = _load()
        data["last_name"] = name
        _save(data)


def add_score(name: str, score: int, game_time: float, difficulty: str):
    """Zapiš výsledek hry lokálně a odešli ho online. Nulové skóre se neukládá."""
    if score <= 0:
        return
    entry = {
        "name": name,
        "score": int(score),
        "time": round(float(game_time), 1),
        "difficulty": difficulty,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    with _file_lock:
        data = _load()
        data["scores"] = top_scores(data["scores"] + [entry])
        if online_enabled():
            data["pending"].append(entry)
        _save(data)
    if online_enabled():
        _online.add_local(entry)
        _start_thread(_send_pending)


def sorted_scores(scores: List[dict]) -> List[dict]:
    """Nejvyšší skóre první; při shodě vyhrává kratší čas"""
    return sorted(scores, key=lambda s: (-s.get("score", 0), s.get("time", 0)))


def top_scores(scores: List[dict]) -> List[dict]:
    """Nejlepších MAX_SCORES výsledků pro každou obtížnost (ostatní se zahodí)"""
    kept = []
    for difficulty in {s.get("difficulty") or DIFFICULTY_ADULT for s in scores}:
        kept += scores_for(scores, difficulty, MAX_SCORES)
    return sorted_scores(kept)


def scores_for(scores: List[dict], difficulty: str, count: int = 10) -> List[dict]:
    """Výsledky jedné obtížnosti. Starší záznamy bez obtížnosti patří k dospělým."""
    selected = [s for s in scores if (s.get("difficulty") or DIFFICULTY_ADULT) == difficulty]
    return sorted_scores(selected)[:count]


def all_scores() -> List[dict]:
    """Výsledky pro tabulku: online (pokud se už načetly), jinak lokální"""
    online = _online.get_scores()
    if online is not None:
        return online
    with _file_lock:
        return list(_load()["scores"])


_MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def normalize_date(value) -> str:
    """Datum z Google tabulky -> 'YYYY-MM-DD HH:MM'.

    Sheets si text '2026-12-09 16:40' převede na datum a Apps Script ho pak může
    vrátit jako 'Wed Dec 09 2026 16:40:00 GMT+0100 (...)' nebo ISO '2026-12-09T15:40:00.000Z'.
    """
    text = str(value or "").strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})", text)
    if m and "T" not in text[:11]:
        return f"{m[1]}-{m[2]}-{m[3]} {m[4]}:{m[5]}"
    m = re.match(r"^\w{3} (\w{3}) (\d{1,2}) (\d{4}) (\d{2}):(\d{2})", text)
    if m and m[1] in _MONTHS:
        return f"{m[3]}-{_MONTHS[m[1]]:02d}-{int(m[2]):02d} {m[4]}:{m[5]}"
    if m is None and re.match(r"^\d{4}-\d{2}-\d{2}T", text):
        # ISO v UTC -> místní čas
        try:
            d = datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone()
            return d.strftime("%Y-%m-%d %H:%M")
        except ValueError:
            pass
    return text


def _same_result(a: dict, b: dict) -> bool:
    """Je to stejný výsledek? (pro vyřazení duplicit při odesílání)"""
    return (str(a.get("name")) == str(b.get("name"))
            and int(a.get("score", 0)) == int(b.get("score", 0))
            and abs(float(a.get("time", 0)) - float(b.get("time", 0))) < 0.05
            and normalize_date(a.get("date")) == normalize_date(b.get("date")))


def format_date(date: str) -> str:
    """'2026-12-09 18:30' -> '9.12.2026 18:30' (starší záznamy bez data -> '')"""
    try:
        d = datetime.strptime(normalize_date(date), "%Y-%m-%d %H:%M")
        return f"{d.day}.{d.month}.{d.year} {d:%H:%M}"
    except (TypeError, ValueError):
        return ""


def format_time(seconds: float) -> str:
    """123.4 -> '2:03'"""
    seconds = int(seconds)
    return f"{seconds // 60}:{seconds % 60:02d}"


# ============================================================================
# Online (Google Apps Script)
# ============================================================================

def _load_online_config() -> dict:
    try:
        with open(ONLINE_CONFIG_FILE, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        if cfg.get("url") and cfg.get("secret"):
            return cfg
        print(f"VAROVÁNÍ: {ONLINE_CONFIG_FILE} nemá url a secret - high score jen lokálně")
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"VAROVÁNÍ: Nelze načíst {ONLINE_CONFIG_FILE}: {e}")
    return {}


_online_config = _load_online_config()


def online_enabled() -> bool:
    return bool(_online_config)


class _OnlineState:
    """Sdílený stav mezi vlákny: poslední online tabulka a stav spojení"""

    def __init__(self):
        self._lock = threading.Lock()
        self._scores: Optional[List[dict]] = None  # None = ještě nenačteno
        self._changed = False
        self.status = "offline" if not online_enabled() else "načítám"

    def set_scores(self, scores: List[dict]):
        with self._lock:
            self._scores = scores
            self.status = "online"
            self._changed = True

    def add_local(self, entry: dict):
        """Vlastní výsledek ukaž hned, i když se ještě odesílá"""
        with self._lock:
            if self._scores is not None:
                self._scores = self._scores + [entry]
                self._changed = True

    def set_error(self):
        with self._lock:
            self.status = "offline"
            self._changed = True

    def get_scores(self) -> Optional[List[dict]]:
        with self._lock:
            return None if self._scores is None else list(self._scores)

    def pop_changed(self) -> bool:
        with self._lock:
            changed, self._changed = self._changed, False
            return changed


_online = _OnlineState()
_busy_lock = threading.Lock()  # Jen jedno síťové vlákno naráz


def online_status() -> str:
    """'online', 'offline' nebo 'načítám'"""
    return _online.status


def poll_online() -> bool:
    """Volá hlavní vlákno: True, pokud se od minula změnila online data/stav"""
    return _online.pop_changed()


def refresh_online():
    """Načti online tabulku na pozadí (a předtím odešli neodeslané výsledky)"""
    if online_enabled():
        _start_thread(_send_pending)


def _start_thread(target):
    threading.Thread(target=target, daemon=True).start()


def _request(payload: Optional[dict] = None):
    """GET (payload None) nebo POST s JSON. Apps Script odpovídá přesměrováním,
    urllib ho sleduje (POST -> GET na adresu s výsledkem)."""
    url = _online_config["url"]
    if payload is None:
        req = urllib.request.Request(url)
    else:
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
    with urllib.request.urlopen(req, timeout=NETWORK_TIMEOUT) as resp:
        body = resp.read().decode("utf-8")
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        # Apps Script při chybě skriptu vrací HTML stránku
        raise RuntimeError(f"Neočekávaná odpověď serveru (není JSON): {body[:200]}")


def _fetch_scores() -> List[dict]:
    """Stáhni online tabulku (data sjednocená na formát hry)"""
    scores = _request()
    if not isinstance(scores, list):
        raise RuntimeError(f"Server vrátil neočekávaná data: {scores}")
    for s in scores:
        s["date"] = normalize_date(s.get("date"))
    return scores


def _drop_already_online(online: List[dict]) -> List[dict]:
    """Vyřaď z fronty výsledky, které už online jsou (např. když se hra zavřela
    dřív, než vlákno stihlo frontu odškrtnout). Vrátí zbývající frontu."""
    with _file_lock:
        data = _load()
        remaining = [p for p in data["pending"]
                     if not any(_same_result(p, o) for o in online)]
        if len(remaining) != len(data["pending"]):
            data["pending"] = remaining
            _save(data)
        return list(remaining)


def _send_pending():
    """Stáhni tabulku, odešli chybějící výsledky z fronty a ukaž aktuální stav"""
    if not _busy_lock.acquire(blocking=False):
        return  # Už běží jiné vlákno, to vše vyřídí
    try:
        rejected = False
        while True:
            online = _fetch_scores()
            pending = _drop_already_online(online)
            if not pending or rejected:
                _online.set_scores(online)
                break

            # Odešli frontu; odmítnuté výsledky zůstanou ve frontě na příště
            for entry in pending:
                result = _request({"secret": _online_config["secret"], **entry})
                if not (isinstance(result, dict) and result.get("ok")):
                    print(f"VAROVÁNÍ: Server výsledek odmítl (zkontroluj secret v online.yaml): {result}")
                    rejected = True
                    break
                with _file_lock:
                    data = _load()
                    if entry in data["pending"]:
                        data["pending"].remove(entry)
                    _save(data)
            # Další kolo: znovu stáhni tabulku (potvrzení + případné nové výsledky)
    except Exception as e:
        print(f"VAROVÁNÍ: Online high score nedostupné: {e}")
        _online.set_error()
    finally:
        _busy_lock.release()
