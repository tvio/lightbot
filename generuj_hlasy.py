"""Vygeneruje hlasové hlášky hry do složky sounds/ (offline, bez internetu).

Řeč syntetizuje systémová knihovna libespeak-ng (balík libespeak-ng1, je v Ubuntu
jako součást speech-dispatcher). Drsný robotický zvuk pak dodají ffmpeg filtry.
Všechny parametry (hlas, rychlost, zkreslení, texty hlášek) jsou v game_config.yaml
v sekci voice -> generator a voice -> lines, i s popisem.

Spuštění:
  uv run python generuj_hlasy.py              # vytvoří hlášky podle configu
  uv run python generuj_hlasy.py --hlasy      # vypíše dostupné varianty hlasu
  uv run python generuj_hlasy.py --vzorky     # jedna věta v KAŽDÉ variantě hlasu
                                              #   -> sounds/vzorky/<varianta>.wav
  uv run python generuj_hlasy.py --vzorky "Bonus acquired"   # vlastní věta pro vzorky
  uv run python generuj_hlasy.py --vzorky --ciste            # vzorky bez efektů z configu
                                              #   (čistý hlas, normální výška)
"""

import ctypes
import ctypes.util
import os
import subprocess
import sys
import tempfile
import wave

import yaml

CONFIG_PATH = "game_config.yaml"
OUT_DIR = "sounds"
SAMPLES_DIR = os.path.join(OUT_DIR, "vzorky")
VARIANTS_DIR = "/usr/lib/x86_64-linux-gnu/espeak-ng-data/voices/!v"

# Výchozí hodnoty, když v configu něco chybí
DEFAULTS = {
    "voice": "en-us+Demonic",
    "rate": 180,
    "pitch": 25,
    "pitch_range": 20,
    "pitch_shift": 0.85,
    "distortion": 0.35,
    "metallic": 0.6,
    "echo": 0.35,
    "ring": 0,
    "loudness": -9,
}

# --- libespeak-ng přes ctypes ---------------------------------------------
AUDIO_OUTPUT_SYNCHRONOUS = 2
POS_CHARACTER = 1
ESPEAK_CHARS_AUTO = 0
ESPEAK_RATE, ESPEAK_PITCH, ESPEAK_RANGE = 1, 3, 4

SynthCallback = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short),
                                 ctypes.c_int, ctypes.c_void_p)


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        voice_cfg = (yaml.safe_load(f) or {}).get("voice", {}) or {}
    params = dict(DEFAULTS)
    params.update(voice_cfg.get("generator", {}) or {})
    lines = voice_cfg.get("lines", {}) or {}
    return params, lines


def load_espeak():
    name = ctypes.util.find_library("espeak-ng") or "libespeak-ng.so.1"
    try:
        lib = ctypes.CDLL(name)
    except OSError:
        print("VAROVÁNÍ: Knihovna libespeak-ng nenalezena (sudo apt install libespeak-ng1)")
        sys.exit(1)
    lib.espeak_Synth.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint, ctypes.c_int,
                                 ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
    lib.espeak_SetVoiceByName.argtypes = [ctypes.c_char_p]
    lib.espeak_Initialize.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
    sample_rate = lib.espeak_Initialize(AUDIO_OUTPUT_SYNCHRONOUS, 0, None, 0)
    if sample_rate <= 0:
        print("VAROVÁNÍ: espeak_Initialize selhal")
        sys.exit(1)
    return lib, sample_rate


def set_voice(lib, params, voice=None):
    voice = voice or params["voice"]
    if lib.espeak_SetVoiceByName(voice.encode()) != 0:
        print(f"VAROVÁNÍ: Hlas '{voice}' nenalezen, používám en-us")
        lib.espeak_SetVoiceByName(b"en-us")
    # Parametry se po změně hlasu resetují - nastav je znovu
    lib.espeak_SetParameter(ESPEAK_RATE, int(params["rate"]), 0)
    lib.espeak_SetParameter(ESPEAK_PITCH, int(params["pitch"]), 0)
    lib.espeak_SetParameter(ESPEAK_RANGE, int(params["pitch_range"]), 0)


def synthesize(lib, text, sample_rate, path):
    """Text -> 16bit mono WAV (surová řeč z espeaku)"""
    samples = bytearray()

    def callback(wav, numsamples, _events):
        if numsamples > 0:
            samples.extend(ctypes.string_at(wav, numsamples * 2))
        return 0

    cb = SynthCallback(callback)  # Drž referenci, ať ji GC neuklidí během syntézy
    lib.espeak_SetSynthCallback(cb)
    data = text.encode("utf-8")
    lib.espeak_Synth(data, len(data) + 1, 0, POS_CHARACTER, 0, ESPEAK_CHARS_AUTO, None, None)
    lib.espeak_Synchronize()

    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sample_rate)
        f.writeframes(bytes(samples))


def build_filter(params, sample_rate):
    """Řetěz ffmpeg filtrů podle parametrů z configu (0 = daný efekt vypnutý)"""
    filters = [f"asetrate={sample_rate}*{float(params['pitch_shift'])}", "aresample=44100"]
    distortion = float(params["distortion"])
    if distortion > 0:
        filters.append(f"acrusher=bits=8:mix={min(distortion, 1.0)}:mode=log:aa=1")
    metallic = float(params["metallic"])
    if metallic > 0:
        regen = int(min(metallic, 1.0) * 90)  # Zpětná vazba flangeru = jak moc "plechově"
        filters.append(f"flanger=delay=3:depth=2:speed=0.3:regen={regen}")
    ring = float(params.get("ring", 0) or 0)
    if ring > 0:
        # Ringová modulace = klasický "plechový" robot (násobení sinusovkou ring Hz)
        filters.append(f"aeval='val(0)*(0.35+0.65*sin(2*PI*{ring}*t))':c=same")
    echo = float(params["echo"])
    if echo > 0:
        echo = min(echo, 0.9)
        filters.append(f"aecho=0.8:0.6:40|80:{echo}|{echo * 0.6:.2f}")
    filters.append("lowpass=f=6000")
    # Kompresor srovná hlasité a tiché slabiky -> hláška je slyšet celá
    filters.append("acompressor=threshold=-24dB:ratio=4:attack=5:release=80:makeup=2")
    filters.append("apad=pad_dur=0.4")  # Ticho na konci, ať se ozvěna nesekne
    return ",".join(filters)


def measure_loudness(path):
    """Integrovaná hlasitost souboru v LUFS (ebur128)"""
    result = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128", "-f", "null", "-"],
                            capture_output=True, text=True)
    summary = result.stderr.split("Integrated loudness:")[-1]
    for line in summary.splitlines():
        line = line.strip()
        if line.startswith("I:"):
            return float(line.split()[1])
    return None


def render(lib, sample_rate, params, text, out_path, tmp):
    """Syntéza -> efekty -> přesné dorovnání hlasitosti na 'loudness'.

    loudnorm u krátkých hlášek (pod 3 s) cílovou hlasitost nedorovná a robotické
    efekty dělají ostré špičky, které limiter po zesílení zase srazí. Proto se
    hlasitost několikrát změří a zisk se doladí (zesílit -> limiter -> změřit).
    Výstup je stereo (stejný signál v obou kanálech): mono zvuk by OpenAL ve hře
    rozložil do obou kanálů o 3 dB tišeji.
    """
    raw = os.path.join(tmp, "raw.wav")
    fx = os.path.join(tmp, "fx.wav")
    synthesize(lib, text, sample_rate, raw)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw,
                    "-af", build_filter(params, sample_rate), "-ac", "1", fx], check=True)
    target = float(params["loudness"])
    measured = measure_loudness(fx)
    gain = target - measured if measured is not None else 0.0
    for _ in range(6):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", fx, "-af",
                        f"volume={gain:.2f}dB,alimiter=limit=0.94:attack=2:release=30:level=disabled,"
                        "pan=stereo|c0=c0|c1=c0",
                        out_path], check=True)
        measured = measure_loudness(out_path)
        if measured is None or abs(target - measured) < 0.5:
            break
        gain += target - measured
        if gain > 40:  # Pojistka - dál už by to byl jen šum
            break
    return measured


def list_variants():
    try:
        return sorted(os.listdir(VARIANTS_DIR), key=str.lower)
    except OSError:
        print(f"VAROVÁNÍ: Složka variant {VARIANTS_DIR} nenalezena")
        return []


def main():
    params, lines = load_config()
    args = sys.argv[1:]

    if args and args[0] == "--hlasy":
        print("Varianty (do configu jako voice: en-us+<varianta>):")
        print("  " + ", ".join(list_variants()))
        return

    lib, sample_rate = load_espeak()

    with tempfile.TemporaryDirectory() as tmp:
        if args and args[0] == "--vzorky":
            clean = "--ciste" in args
            rest = [a for a in args[1:] if a != "--ciste"]
            text = rest[0] if rest else "Light bomb ready. Emitting light bomb!"
            if clean:
                # Bez efektů a s normální výškou - slyšíš, jak varianta zní sama o sobě
                params = dict(params, pitch=50, pitch_range=50, pitch_shift=1.0,
                              distortion=0, metallic=0, echo=0, ring=0)
            os.makedirs(SAMPLES_DIR, exist_ok=True)
            language = params["voice"].split("+")[0]
            # Nejdřív čistý hlas bez varianty, pak všechny varianty
            for variant in [None] + list_variants():
                voice = language if variant is None else f"{language}+{variant}"
                set_voice(lib, params, voice)
                name = "_zakladni" if variant is None else variant.replace(" ", "_")
                render(lib, sample_rate, params, text, os.path.join(SAMPLES_DIR, f"{name}.wav"), tmp)
            how = "bez efektů" if clean else "s efekty z configu (bez nich: --ciste)"
            print(f"Vzorky jsou v {SAMPLES_DIR}/ ({how})")
            return

        if not lines:
            print("VAROVÁNÍ: V game_config.yaml chybí voice -> lines")
            return
        os.makedirs(OUT_DIR, exist_ok=True)
        for name, line in lines.items():
            # Hláška je buď jen text, nebo slovník {text: ..., a parametry navíc}
            # (např. jiný voice nebo pitch_shift jen pro tuhle hlášku)
            line_params = dict(params)
            if isinstance(line, dict):
                text = line.get("text", "")
                line_params.update({k: v for k, v in line.items() if k != "text"})
            else:
                text = line
            set_voice(lib, line_params)
            out = os.path.join(OUT_DIR, f"{name}.wav")
            loudness = render(lib, sample_rate, line_params, text, out, tmp)
            extra = "" if line_params == params else f" (vlastní: {line_params['voice']}, pitch_shift {line_params['pitch_shift']})"
            print(f"Vytvořeno {out}: \"{text}\" ({loudness:.1f} LUFS){extra}")


if __name__ == "__main__":
    main()
