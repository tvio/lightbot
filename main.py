"""
LightBot - Fáze 2
Koule následující myš + rotující dělo (WSAD)

Refaktorované verze s modulární strukturou a YAML konfigurací
"""
import os
import sys

# Cesty k obrázkům, zvukům a configu jsou relativní -> pracuj ze složky s daty hry.
# Zabalená hra (PyInstaller) má data v sys._MEIPASS, ze zdrojáků je to složka main.py.
# Díky tomu jde hru spustit i ze zástupce v menu nebo z jiného adresáře.
os.chdir(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))))

import arcade
import pyglet
import math
import yaml
import random
import glob
import time
from typing import Tuple, Optional

# Import modulů
from player import (Player, Mine, GuidedMine, BonusBomba, BonusMiny, BonusShockwave, BonusExtraZivot,
                    BonusKanon, BonusNavadeneMiny, BonusNavnada, BonusCasovaBrzda, BonusPruraznyLaser,
                    BonusExtraBaterie, BonusBuddy, Decoy)
from buddy import Buddy
from menu import GameMenu, InfoPage, NameEntry, HighScorePage
import highscore
from napoveda import GAME_PRINCIPLE_HELP, ENEMY_HELP, BONUS_HELP, CONTROLS_HELP
from infrastruktura import (find_laser_hits, calculate_laser_end, HudText, radial_glow_texture,
                            sprite_touches_circle, sprite_touches_segment)
from enemies.base_enemy import BaseEnemy
from enemies import Crab, Star, Torpedo, Prudic, Ufo, Snake, Pancernik, Beran

# ============================================================================
# KONFIGURAČNÍ KONSTANTY (z game_config.yaml)
# ============================================================================

def load_config():
    """Načti konfiguraci z game_config.yaml"""
    try:
        with open('game_config.yaml', 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config
    except Exception as e:
        print(f"Chyba při načítání config: {e}")
        return None

CONFIG = load_config()

# Pokud se config nenačetl, použij výchozí hodnoty
if CONFIG is None:
    CONFIG = {
        'screen': {'width': 1600, 'height': 1000, 'title': 'LightBot'},
        'player': {'radius': 20, 'perimeter_radius': 25},
        'cannon': {'length': 15, 'rotation_speed': 3},
        'laser': {'duration': 0.1, 'recharge_time': 3.0},
        'day_night': {'day_length': 30.0, 'night_length': 30.0},
        'mines': {'max_count': 15},
        'difficulty': {'normal': 1.0, 'pro_deti': 0.5},
    }

# Extrahuj hodnoty z configu
SCREEN_WIDTH = CONFIG['screen']['width']
SCREEN_HEIGHT = CONFIG['screen']['height']
SCREEN_TITLE = CONFIG['screen']['title']
WINDOW_ICON = "packaging/lightbot-night.png"  # Ikona okna (v balíčku přibalená přes lightbot.spec)

ROBOT_RADIUS = CONFIG['player']['radius']
PERIMETER_RADIUS = CONFIG['player']['perimeter_radius']
DAY_ROBOT_COLOR = tuple(CONFIG['player']['color_day'])
NIGHT_ROBOT_COLOR = tuple(CONFIG['player']['color_night'])

CANNON_LENGTH = CONFIG['cannon']['length']
ROTATION_SPEED = CONFIG['cannon']['rotation_speed']

LASER_DURATION = CONFIG['laser']['duration']
LASER_RECHARGE_TIME = CONFIG['laser']['recharge_time']

SHOCKWAVE_MAX_CHARGES = CONFIG['shockwave']['max_charges']
SHOCKWAVE_RADIUS = CONFIG['shockwave']['radius']
SHOCKWAVE_ANIMATION_DURATION = CONFIG['shockwave']['animation_duration']
SHOCKWAVE_COLOR = tuple(CONFIG['shockwave']['wave_color'])

LIGHT_BOMB_STARTING = CONFIG['light_bomb']['starting']  # True/False - má hráč na začátku bombu?
LIGHT_BOMB_ANIMATION_DURATION = CONFIG['light_bomb']['animation_duration']
LIGHT_BOMB_COLOR = tuple(CONFIG['light_bomb']['wave_color'])
LIGHT_BOMB_RECHARGE_TIME = float(CONFIG['light_bomb'].get('recharge_time', 60.0))  # Sekundy na nabití
LIGHT_BOMB_MAX_COUNT = int(CONFIG['light_bomb'].get('max_count', 1))  # Kolik bomb lze mít nabitých
VOICE_CONFIG = CONFIG.get('voice', {}) or {}
VOICE_VOLUME = float(VOICE_CONFIG.get('volume', 1.0))  # 0 = hlas vypnutý
MUSIC_VOLUME = float(VOICE_CONFIG.get('music_volume', 0.5))
MUSIC_DUCK_VOLUME = float(VOICE_CONFIG.get('music_duck_volume', 0.15))  # Hudba, když robot mluví

ITEMS_CONFIG = CONFIG.get('items', {})
# float() hned při načtení: překlep v configu shodí hru při startu, ne až při použití předmětu
TIME_BRAKE_DURATION = float(ITEMS_CONFIG.get('casova_brzda', {}).get('duration', 5.0))
TIME_BRAKE_FACTOR = float(ITEMS_CONFIG.get('casova_brzda', {}).get('slow_factor', 0.5))
TIME_BRAKE_COLOR = (64, 224, 208)  # Tyrkysová (jako ikona)
DECOY_DURATION = float(ITEMS_CONFIG.get('navnada', {}).get('duration', 4.0))
PIERCE_MAX_TARGETS = (ITEMS_CONFIG.get('prurazny_laser') or {}).get('max_targets', 3)
BUDDY_CONFIG = ITEMS_CONFIG.get('buddy') or {}
BUDDY_DURATION = float(BUDDY_CONFIG.get('duration', 7.0))

# TEST: předměty v zásobě od startu (prázdná / chybějící sekce = normální hra)
TEST_START_ITEMS = CONFIG.get('test') or {}

# Předměty, které se vybírají kolečkem myši (pořadí v rotaci)
ITEM_ORDER = ["navnada", "buddy", "casova_brzda", "bomba"]
ITEM_NAMES = {
    "navnada": "Světelná návnada",
    "buddy": "Buddy",
    "casova_brzda": "Časová brzda",
    "bomba": "Světelná bomba",
}
ITEM_IMAGES = {
    "navnada": "pict/bonus_navnada.png",
    "buddy": "pict/bonus_buddy_v2.png",
    "casova_brzda": "pict/bonus_casova_brzda.png",
    "bomba": "pict/bonus_bomba.png",
}

DAY_LENGTH = CONFIG['day_night']['day_length']
NIGHT_LENGTH = CONFIG['day_night']['night_length']
START_WITH_DAY = CONFIG['day_night']['start_with_day']
DAY_BACKGROUND_COLOR = tuple(CONFIG['day_night']['day_background_color'])
NIGHT_BACKGROUND_COLOR = tuple(CONFIG['day_night']['night_background_color'])
DAY_NIGHT_TRANSITION = CONFIG['day_night'].get('transition_time', 1.2)
NIGHT_GLOW_COLOR = tuple(CONFIG['day_night'].get('night_glow_color', [100, 173, 255]))
NIGHT_GLOW_RADIUS = CONFIG['day_night'].get('night_glow_radius', 150)
NIGHT_GLOW_ALPHA = CONFIG['day_night'].get('night_glow_alpha', 70)
ROBOT_COLOR_STEPS = 16  # Kolik mezistupňů barvy robota při přechodu (každý = jedna textura v cache)


def lerp_color(day_color, night_color, t: float) -> tuple:
    """Barva mezi dnem (t=0) a nocí (t=1)"""
    return tuple(round(d + (n - d) * t) for d, n in zip(day_color, night_color))

MINE_RADIUS = CONFIG['mines']['radius']
MINE_CORE_RADIUS = CONFIG['mines']['core_radius']
BLINK_SPEED = CONFIG['mines']['blink_speed']
MAX_MINES = CONFIG['mines']['max_count']

ENEMY_SPAWN_TIME = CONFIG['enemies']['spawn_time']
MAX_SPAWN_MARGIN = CONFIG['enemies']['spawn_margin']

# Enemy konfigurace
ENEMY_TYPES = {
    'crab': Crab,
    'star': Star,
    'torpedo': Torpedo,
    'prudic': Prudic,
    'ufo': Ufo,
    'snake': Snake,
    'pancernik': Pancernik,
    'beran': Beran,
}
ENEMY_CONFIG = CONFIG['enemies_config']

# Wave konfigurace
WAVES_CONFIG = CONFIG.get('waves', [])
WAVE_RULES = CONFIG.get('wave_rules') or {}
# Kolikrát nepřítel z formace (hvězda) přeletí obrazovku, než odletí. 0 = obíhá navždy.
WAVE_FORMATION_PASSES = WAVE_RULES.get('formation_passes', 1)
FORMATION_PATTERNS = ("circle", "left", "right", "top", "bottom")
# Jen přímý pohyb (hvězdy). Krabi chodí tam a zpět s náhodným otáčením - průlet u nich nedává smysl.
FORMATION_MOVEMENT_TYPES = ("direct",)

# Debug HUD obtížnosti (počty nepřátel, volné směry kolem robota)
DEBUG_HUD = CONFIG.get('debug_hud', False)
PRESSURE_RADIUS = WAVE_RULES.get('pressure_radius', 250)  # Okruh kolem robota pro měření tlaku (px)
PRESSURE_SECTORS = 8  # Počet směrů kolem robota
# Pozdržení velkých vln (hold: true) při vysokém tlaku kolem robota
WAVE_HOLD_PRESSURE = WAVE_RULES.get('hold_pressure', 6)
WAVE_HOLD_BIG_WEIGHT = WAVE_RULES.get('hold_big_weight', 2)
WAVE_HOLD_MAX = WAVE_RULES.get('hold_max', 10)
WAVE_HOLD_RELEASE_GAP = WAVE_RULES.get('hold_release_gap', 3)

# Škály obtížnosti (načteno z configu)
DIFFICULTY_CONFIG = CONFIG.get('difficulty', {})
DIFFICULTY_SCALES = {
    "normal": DIFFICULTY_CONFIG.get('normal', 1.0),
    "pro děti": DIFFICULTY_CONFIG.get('pro_deti', 0.5),
}
# Citlivost myši podle obtížnosti. Jiná než 1.0 = hra myš zamkne a robota posouvá
# o pohyb myši × citlivost (místo skoku přesně pod kurzor)
MOUSE_SENSITIVITY_CONFIG = CONFIG.get('mouse_sensitivity') or {}
MOUSE_SENSITIVITY = {
    "normal": float(MOUSE_SENSITIVITY_CONFIG.get('normal', 1.0)),
    "pro děti": float(MOUSE_SENSITIVITY_CONFIG.get('pro_deti', 1.0)),
}

# Nastav screen dimensions pro BaseEnemy (pro wraparound)
BaseEnemy.SCREEN_WIDTH = SCREEN_WIDTH
BaseEnemy.SCREEN_HEIGHT = SCREEN_HEIGHT

# Buddy (AI parťák) - stejné dělo, laser a vlna jako hráč, chování z items -> buddy
_wave_interval = BUDDY_CONFIG.get('wave_interval', [0.8, 1.4])
Buddy.configure(
    duration=BUDDY_DURATION,
    move_radius=float(BUDDY_CONFIG.get('move_radius', 150)),
    speed=float(BUDDY_CONFIG.get('speed', 200)),
    safe_distance=float(BUDDY_CONFIG.get('safe_distance', 110)),
    wave_interval=(float(_wave_interval[0]), float(_wave_interval[1])),
    battery=int(BUDDY_CONFIG.get('battery', 4)),
    robot_radius=ROBOT_RADIUS,
    perimeter_radius=PERIMETER_RADIUS,
    cannon_length=CANNON_LENGTH,
    rotation_speed=ROTATION_SPEED * 60,  # Hráč: stupně za snímek -> stupně za sekundu
    laser_recharge=LASER_RECHARGE_TIME,
    laser_duration=LASER_DURATION,
    wave_radius=SHOCKWAVE_RADIUS,
    wave_duration=SHOCKWAVE_ANIMATION_DURATION,
    wave_color=SHOCKWAVE_COLOR,
    screen_width=SCREEN_WIDTH,
    screen_height=SCREEN_HEIGHT,
)

# Aplikuj konfiguraci na enemy třídy
for enemy_type_name, EnemyClass in ENEMY_TYPES.items():
    if enemy_type_name in ENEMY_CONFIG:
        enemy_cfg = ENEMY_CONFIG[enemy_type_name]
        # Společné parametry: config má přednost před výchozími hodnotami ve třídě
        for cfg_key, attr in (('radius', 'RADIUS'),
                              ('speed', 'SPEED'),
                              ('scale_multiplier', 'SCALE_MULTIPLIER'),
                              ('animation_frame_duration', 'ANIMATION_FRAME_DURATION'),
                              ('movement_direction_change_time', 'DIRECTION_CHANGE_TIME_RANGE'),
                              ('max_health', 'MAX_HEALTH')):
            if cfg_key in enemy_cfg:
                setattr(EnemyClass, attr, enemy_cfg[cfg_key])
        # Nastav animation_path z configu (pro GIF nebo PNG)
        if 'animation_path' in enemy_cfg:
            animation_path = enemy_cfg['animation_path']
            # Pokud má třída GIF_PATH, použij ho
            if hasattr(EnemyClass, 'GIF_PATH'):
                EnemyClass.GIF_PATH = animation_path
            # Pokud má třída SPRITE_IMAGE_PATH (Prudic), použij ho
            if hasattr(EnemyClass, 'SPRITE_IMAGE_PATH'):
                EnemyClass.SPRITE_IMAGE_PATH = animation_path
        else:
            # Varování, pokud není animation_path v configu
            print(f"VAROVANI: {enemy_type_name} nema animation_path v game_config.yaml")

# Had má vlastní sadu parametrů (velikosti, články, vlnění)
if 'snake' in ENEMY_CONFIG:
    Snake.apply_config(ENEMY_CONFIG['snake'])

# Pancerník má vlastní parametry (dva obrázky, rychlost a pancíř po naštvání)
if 'pancernik' in ENEMY_CONFIG:
    Pancernik.apply_config(ENEMY_CONFIG['pancernik'])

# Beran: časy bloudění/míření, rychlost a volba směru výpadu
if 'beran' in ENEMY_CONFIG:
    Beran.apply_config(ENEMY_CONFIG['beran'])

# ============================================================================
# HUDEBNÍ SYSTÉM
# ============================================================================

def load_music_files():
    """Načti všechny MP3 soubory z music adresáře"""
    music_dir = "music"
    if not os.path.exists(music_dir):
        print(f"Adresář {music_dir} neexistuje!")
        return []
    
    mp3_files = glob.glob(os.path.join(music_dir, "*.mp3"))
    mp3_files.sort()  # Seřaď abecedně
    
    if not mp3_files:
        print(f"Žádné MP3 soubory v {music_dir}!")
        return []
    
    print(f"Nalezeno {len(mp3_files)} hudebních souborů:")
    for file in mp3_files:
        print(f"  - {os.path.basename(file)}")
    
    return mp3_files

MUSIC_FILES = load_music_files()


class Game(arcade.Window):
    def __init__(self):
        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE)
        # Identita okna pro panel (X11 WM_CLASS) - musí sedět se StartupWMClass v lightbot.desktop.
        # Pyglet ji jinak odvodí z titulku a kvůli diakritice z něj udělá "pyglet" -> šedá ikona.
        if hasattr(self, "set_wm_class"):
            self.set_wm_class("lightbot")
        try:
            self.set_icon(pyglet.image.load(WINDOW_ICON))
        except Exception as e:
            print(f"VAROVÁNÍ: Nelze načíst ikonu okna {WINDOW_ICON}: {e}")
        arcade.set_background_color(arcade.color.BLACK)
        
        # Povol sledování výkonu pro FPS
        arcade.enable_timings()
        
        # Zapni VSync
        self.set_vsync(True)
        
        # Schovej kurzor myši
        self.set_mouse_visible(False)
        self.mouse_exclusive = False  # Myš zamčená v okně (relativní pohyb, dětská citlivost)
        self.window_active = True
        
        # Obtížnost (škála: 1.0 = normal, 0.5 = pro děti)
        self.difficulty_name = "normal"
        self.difficulty_scale = DIFFICULTY_SCALES[self.difficulty_name]
        
        # Skóre
        self.score = 0
        
        # Hráč sprite
        self.player = Player(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2, ROBOT_RADIUS, SHOCKWAVE_MAX_CHARGES)
        self.player_list = arcade.SpriteList(use_spatial_hash=False)
        self.player_list.append(self.player)
        
        # Úhel děla
        self.cannon_angle = 0
        
        # Animace zmizení děla v noci
        self.cannon_fade_time = 2.0
        self.cannon_fade_timer = 0.0 if START_WITH_DAY else self.cannon_fade_time
        
        # Klávesy pro rotaci
        self.rotate_left = False
        self.rotate_right = False
        
        # Laser
        self.laser_active = False
        self.laser_timer = 0
        self.laser_start_x = 0
        self.laser_start_y = 0
        self.laser_end_x = 0
        self.laser_end_y = 0
        # Druhý laser (pro druhé dělo)
        self.laser_start_x_2 = 0
        self.laser_start_y_2 = 0
        self.laser_end_x_2 = 0
        self.laser_end_y_2 = 0
        self.debug_shot_count = 0
        
        # Den/Noc
        self.is_day = START_WITH_DAY
        # Vizuální přechod: 0 = den, 1 = noc. Hra se přepne okamžitě (laser/shockwave),
        # barvy a záře doběhnou plynule za DAY_NIGHT_TRANSITION sekund (soumrak/svítání).
        self.night_amount = 0.0 if START_WITH_DAY else 1.0
        self.night_glow = arcade.Sprite(radial_glow_texture(NIGHT_GLOW_RADIUS, NIGHT_GLOW_COLOR,
                                                            NIGHT_GLOW_ALPHA))
        self.night_glow_list = arcade.SpriteList()
        self.night_glow_list.append(self.night_glow)
        
        # Systém dobití
        self.laser_charge_time = LASER_RECHARGE_TIME if START_WITH_DAY else 0
        if self.is_day:
            self.day_night_timer = DAY_LENGTH
        else:
            self.day_night_timer = NIGHT_LENGTH
        
        # Nastav barvu hráče
        self.player.update_color(self.is_day, DAY_ROBOT_COLOR, NIGHT_ROBOT_COLOR)
        
        # Miny
        # Bez spatial hash: min je jen pár a naváděné se hýbou. Dotaz do hashe počítal pro
        # každého nepřítele každý snímek 4× jeho kolizní obrys - dražší než prosté porovnání.
        self.mine_list = arcade.SpriteList(use_spatial_hash=False)
        
        # Časovač pro blikání min
        self.blink_timer = 0
        
        # Shockwave animace
        self.shockwave_active = False
        self.shockwave_timer = 0
        self.shockwave_radius_current = 0
        self.shockwave_hit_enemies = set()  # Nepřátelé zasažení touto vlnou (aby každý dostal damage jen jednou)
        
        # Světelná atomová bomba
        self.light_bomb_count = 1 if LIGHT_BOMB_STARTING else 0
        self.light_bomb_active = False
        self.light_bomb_timer = 0
        self.light_bomb_radius_current = 0
        self.light_bomb_charge = 0.0  # Sekundy nabíjení další bomby
        self.light_bomb_ready_flash = 0.0  # Záblesk HUD po nabití
        # Hlasové hlášky (vyrobí generuj_hlasy.py; chybí-li soubor, hra je tichá)
        self.voices = {name: self._load_voice(f"sounds/{name}.wav")
                       for name in ("lightbomb_ready", "lightbomb_emit",
                                    "bonus_acquired", "bonus_activated",
                                    "buddy_deployed", "buddy_down")}
        self.voice_duck_timer = 0.0  # Jak dlouho ještě je hudba ztlumená kvůli hlasu

        # Respawn bomba (menší světelná bomba při použití extra života)
        self.respawn_bomb_active = False
        self.respawn_bomb_timer = 0
        self.respawn_bomb_radius_current = 0
        self.respawn_bomb_max_radius = min(SCREEN_WIDTH, SCREEN_HEIGHT) // 2  # Půlka obrazovky
        
        # Nepřátelé
        self.enemy_list = arcade.SpriteList(use_spatial_hash=False)
        
        # Bonusy (padají z UFO)
        self.bonus_list = arcade.SpriteList(use_spatial_hash=False)
        self.collected_bonus_types = set()  # Typy bonusů, které hráč už sebral (nemohou znovu padnout)
        if LIGHT_BOMB_STARTING:
            self.collected_bonus_types.add("bomba")  # Má bombu od začátku
        self.current_max_mines = MAX_MINES  # Aktuální max počet min (může se zvýšit bonusem)
        self.current_shockwave_radius = SHOCKWAVE_RADIUS  # Aktuální poloměr shockwave (může se zvýšit bonusem)
        self.extra_lives = 0  # Extra životy (bonus)
        self.has_second_cannon = False  # Druhé dělo (bonus)
        self.has_guided_mines = False  # Naváděné miny (bonus)

        # Předměty z UFO
        self.decoy_count = 0  # Světelné návnady v zásobě
        self.time_brake_count = 0  # Časové brzdy v zásobě
        self.has_pierce_laser = False  # Průrazný laser (trvalý bonus)
        self.laser_pierce = False  # Je aktuální výstřel průrazný?
        self.time_brake_timer = 0.0  # >0 = brzda běží
        self.decoy_list = arcade.SpriteList()  # Aktivní hologram (max 1)
        self.buddy_count = 0  # Buddy v zásobě
        self.buddy_list = arcade.SpriteList()  # Aktivní buddy (max 1)

        # Výběr předmětu (kolečko myši) a jeho animace
        self.selected_item = None
        self.paused = False  # Pauza (klávesa P)
        self.item_scroll_dir = 0  # -1 = nahoru, +1 = dolů (která šipka se zvětší)
        self.item_scroll_timer = 0.0
        self.item_use_key = None  # Který předmět se právě použil (pro zvětšení ikony)
        self.item_use_timer = 0.0
        self.item_textures = {}
        for key, path in ITEM_IMAGES.items():
            try:
                self.item_textures[key] = arcade.load_texture(path)
            except Exception as e:
                print(f"VAROVÁNÍ: Nelze načíst ikonu předmětu {path}: {e}")
        self.apply_test_items()
        self.ensure_item_selection()

        # Spawn timery pro každého nepřítele samostatně
        self.enemy_spawn_timers = {}
        for enemy_type in ENEMY_TYPES.keys():
            # Timer vždy začíná na 0 - první spawn nastane hned jakmile game_time >= start_time
            self.enemy_spawn_timers[enemy_type] = 0
        
        # Celkový čas hry (pro start_time)
        self.game_time = 0
        
        # Wave systém
        self.waves = []
        self.last_held_release = -999.0  # Kdy byla naposled puštěna pozdržená vlna
        self.init_waves()
        
        # FPS tracking (hodnota se obnovuje 2× za sekundu, ať se text nepřesází každý snímek)
        self.fps_display = 0
        self.fps_timer = 0

        # Měření tlaku - debug HUD a pozdržení velkých vln
        self.pressure_timer = 0.0
        self.pressure = {"free": PRESSURE_SECTORS, "near": 0, "near_big": 0}
        self._reset_debug_stats()

        # Texty HUD (cache arcade.Text místo pomalého arcade.draw_text)
        self.hud = HudText()
        # Boční panel výběru předmětu - tvar je neměnný, sestaví se jednou
        self.item_panel_shapes = self._build_item_panel_shapes()

        # Menu systém
        self.menu = GameMenu(SCREEN_WIDTH, SCREEN_HEIGHT)
        self._build_help_pages()

        # Jméno hráče - při startu se zeptáme (předvyplní se jméno z minula)
        self.player_name = ""
        self._ask_player_name()
        self._build_highscore_page()
        # Online high score: odešli neodeslané výsledky a načti tabulku (na pozadí)
        highscore.refresh_online()
        
        # Hudba
        self.music_files = MUSIC_FILES
        # Vyber náhodnou píseň pro start, pak pokračuj v abecedním pořadí
        self.current_music_index = random.randint(0, len(self.music_files) - 1) if self.music_files else 0
        self.current_song_name = ""
        self.song_name_display_timer = 0  # Timer pro zobrazení názvu (3 sekundy)
        self.song_name_display_duration = 3.0  # 3 sekundy
        self.current_music_player = None  # Aktuální přehrávač hudby
        
        # Ovládání hudby - detekce dvojitého stisku E
        self.last_e_press_time = 0
        self.double_press_threshold = 0.4  # 400ms pro dvojité stisknutí
        
        # Spusť první píseň (náhodně vybranou)
        if self.music_files:
            self.play_song_at_index(self.current_music_index)
    
    def _build_help_pages(self):
        """Stránky menu "Popis nepřátel" a "Popis bonusů" (texty v napoveda.py)"""
        values = {
            "prudic_health": ENEMY_CONFIG.get('prudic', {}).get('max_health', 5),
            "ufo_start": f"{ENEMY_CONFIG.get('ufo', {}).get('start_time', 30):g}",
            "snake_segments": ENEMY_CONFIG.get('snake', {}).get('segment_count', 4),
            "pancernik_health": Pancernik.MAX_HEALTH,
            "pancernik_angry_health": Pancernik.ANGRY_HEALTH,
            "beran_aim_time": f"{Beran.AIM_TIME:g}",
            "beran_health": Beran.MAX_HEALTH,
            "decoy_duration": f"{DECOY_DURATION:g}",
            "buddy_duration": f"{BUDDY_DURATION:g}",
            "bomb_recharge": f"{LIGHT_BOMB_RECHARGE_TIME:g}",
            "mines_max": MAX_MINES,
            "mines_double": MAX_MINES * 2,
            "brake_duration": f"{TIME_BRAKE_DURATION:g}",
            "brake_percent": round(TIME_BRAKE_FACTOR * 100),
            "pierce_targets": PIERCE_MAX_TARGETS,
            "battery_base": SHOCKWAVE_MAX_CHARGES,
            "battery_double": SHOCKWAVE_MAX_CHARGES * 2,
            "kids_enemy_percent": round(DIFFICULTY_SCALES["pro děti"] * 100),
            "kids_mouse_percent": round(MOUSE_SENSITIVITY["pro děti"] * 100),
        }

        enemy_entries = []
        for info in ENEMY_HELP:
            EnemyClass = ENEMY_TYPES.get(info["key"])
            if EnemyClass is None:
                continue
            textures = EnemyClass._load_cached_animations()
            enemy_entries.append({
                "name": info["name"],
                "texture": textures[0] if textures else None,
                "text": info["text"].format(**values),
            })

        bonus_entries = []
        for info in BONUS_HELP:
            try:
                texture = arcade.load_texture(info["image"])
            except Exception as e:
                print(f"VAROVÁNÍ: Nelze načíst obrázek bonusu {info['image']}: {e}")
                texture = None
            bonus_entries.append({
                "name": info["name"],
                "texture": texture,
                "tag": info.get("tag") or ("PŘEDMĚT - vyber kolečkem myši" if info["item"]
                                           else "TRVALÝ BONUS"),
                "tag_color": (150, 200, 255) if info["item"] else (100, 255, 100),
                "text": info["text"].format(**values),
            })

        self.menu.set_page("Popis nepřátel",
                           InfoPage("NEPŘÁTELÉ", enemy_entries, SCREEN_WIDTH, SCREEN_HEIGHT,
                                    text_size=16, max_icon=140))
        self.menu.set_page("Popis bonusů",
                           InfoPage("BONUSY", bonus_entries, SCREEN_WIDTH, SCREEN_HEIGHT))

        # Princip hry - jeden sloupec bez obrázků
        principle_entries = [{
            "name": info["name"],
            "tag": info.get("tag"),
            "tag_color": info.get("tag_color", (255, 215, 0)),
            "text": info["text"].format(**values),
            "texture": None,
        } for info in GAME_PRINCIPLE_HELP]
        self.menu.set_page("Princip hry",
                           InfoPage("PRINCIP HRY", principle_entries, SCREEN_WIDTH, SCREEN_HEIGHT,
                                    columns=1, text_size=16, max_icon=0))

        # Ovládání - bez obrázků (max_icon=0), text se zarovná od levého okraje
        controls_entries = [{
            "name": info["name"],
            "tag": info.get("tag"),
            "text": info["text"],
            "texture": None,
        } for info in CONTROLS_HELP]
        self.menu.set_page("Ovládání",
                           InfoPage("OVLÁDÁNÍ", controls_entries, SCREEN_WIDTH, SCREEN_HEIGHT,
                                    text_size=16, max_icon=0))

    def night_visual(self) -> float:
        """Vyhlazený průběh přechodu den -> noc (smoothstep), 0 = den, 1 = noc"""
        t = self.night_amount
        return t * t * (3 - 2 * t)

    def robot_color(self) -> tuple:
        """Barva robota, obrysu a děla podle přechodu (zaokrouhleno na pár stupňů)"""
        t = round(self.night_visual() * ROBOT_COLOR_STEPS) / ROBOT_COLOR_STEPS
        return lerp_color(DAY_ROBOT_COLOR, NIGHT_ROBOT_COLOR, t)

    def current_cannon_length(self):
        """Viditelná délka děla - v noci postupně zmizí (pro vykreslení i srážky)"""
        if self.is_day:
            return CANNON_LENGTH
        fade_progress = self.cannon_fade_timer / self.cannon_fade_time
        return CANNON_LENGTH * (1 - fade_progress)

    def _build_highscore_page(self):
        """(Znovu) sestav stránku High score z uložených výsledků"""
        scores = highscore.all_scores()
        tables = [
            ("DOSPĚLÍ", highscore.scores_for(scores, highscore.DIFFICULTY_ADULT)),
            ("DĚTI", highscore.scores_for(scores, highscore.DIFFICULTY_KIDS)),
        ]
        self.menu.set_page("High score", HighScorePage(
            tables, SCREEN_WIDTH, SCREEN_HEIGHT,
            current_name=self.player_name, time_formatter=highscore.format_time,
            date_formatter=highscore.format_date, status=highscore.online_status()))

    def _reset_debug_stats(self):
        self.debug_stats = {"max_enemies": 0, "max_enemies_time": 0.0,
                            "trapped_time": 0.0, "min_free": PRESSURE_SECTORS}

    def measure_pressure(self) -> dict:
        """Kolik směrů kolem robota je ještě volných.

        Kruh kolem robota se rozdělí na PRESSURE_SECTORS výsečí. Výseč je zavřená, když
        v ní do vzdálenosti PRESSURE_RADIUS leží nepřítel tak, že by robot tím směrem
        neprošel (počítá se s velikostí nepřítele i robota). Robot se hýbe okamžitě
        za myší, takže pro přežití rozhoduje hlavně to, jestli zbývá nějaká mezera.
        """
        px, py = self.player.center_x, self.player.center_y
        sector = 2 * math.pi / PRESSURE_SECTORS
        blocked = [False] * PRESSURE_SECTORS
        near = near_big = 0
        for enemy in self.enemy_list:
            if enemy.exploding:
                continue
            radius = enemy.RADIUS * getattr(enemy, 'SCALE_MULTIPLIER', 1)
            dx, dy = enemy.center_x - px, enemy.center_y - py
            dist = math.hypot(dx, dy)
            if dist - radius > PRESSURE_RADIUS:
                continue
            near += 1
            if enemy.ENEMY_TYPE_NAME not in ("star", "crab"):
                near_big += 1
            if dist <= radius + ROBOT_RADIUS:
                blocked = [True] * PRESSURE_SECTORS
                continue
            angle = math.atan2(dy, dx)
            half_width = math.asin(min(1.0, (radius + ROBOT_RADIUS) / dist))
            for i in range(PRESSURE_SECTORS):
                diff = abs((angle - i * sector + math.pi) % (2 * math.pi) - math.pi)
                if diff <= half_width + sector / 2:
                    blocked[i] = True
        return {"free": blocked.count(False), "near": near, "near_big": near_big}

    def draw_debug_hud(self):
        """Debug HUD obtížnosti (game_config.yaml: debug_hud: true)"""
        stars = sum(1 for e in self.enemy_list if e.ENEMY_TYPE_NAME == "star")
        p = self.pressure
        free_color = (255, 80, 80) if p["free"] <= 1 else (255, 200, 80) if p["free"] <= 3 else (120, 200, 120)
        lines = [
            ("debug_enemies", f"Nepřátelé: {len(self.enemy_list)} (hvězdy {stars})", (150, 150, 150)),
            ("debug_near", f"Blízko: {p['near']} (velcí {p['near_big']})", (150, 150, 150)),
            ("debug_free", f"Volné směry: {p['free']}/{PRESSURE_SECTORS}", free_color),
            ("debug_pressure", f"Tlak: {self.wave_pressure()} (vlny čekají od {WAVE_HOLD_PRESSURE})", free_color),
        ]
        for i, (key, text, color) in enumerate(lines):
            self.hud.draw(key, text, SCREEN_WIDTH - 200, SCREEN_HEIGHT - 115 - i * 22,
                          color, 14, anchor_x="left", anchor_y="center")
        # Pozdržené vlny - jména jsou dlouhá, proto zarovnané k pravému okraji
        held = [w for w in self.waves if w['held_since'] is not None]
        for i, wave in enumerate(held):
            self.hud.draw(f"debug_held_{i}", f"Čeká: {wave['name']} {self.game_time - wave['held_since']:.0f}s",
                          SCREEN_WIDTH - 10, SCREEN_HEIGHT - 115 - (len(lines) + i) * 22,
                          (255, 200, 80), 14, anchor_x="right", anchor_y="center")

    def _record_score(self):
        """Zapiš výsledek právě skončené hry do high score"""
        s = self.debug_stats
        print(f"DEBUG: Konec hry v {self.game_time:.0f}s - max nepřátel {s['max_enemies']} "
              f"(v {s['max_enemies_time']:.0f}s), nejméně volných směrů {s['min_free']}/{PRESSURE_SECTORS}, "
              f"v pasti (≤1 volný směr) celkem {s['trapped_time']:.1f}s, "
              f"při smrti volných {self.pressure['free']}, blízko {self.pressure['near']} "
              f"(velcí {self.pressure['near_big']})")
        highscore.add_score(self.player_name, self.score, self.game_time, self.difficulty_name)
        self._build_highscore_page()

    def _ask_player_name(self):
        """Otevři okno pro zadání jména. Jméno znovu načte ze souboru, takže se
        projeví i změna provedená mimo běžící hru."""
        self.player_name = highscore.load_last_name() or self.player_name
        self.name_entry = NameEntry(SCREEN_WIDTH, SCREEN_HEIGHT, self.player_name,
                                    highscore.NAME_MAX_LENGTH)

    def _confirm_player_name(self):
        """Enter v okně jména - ulož jméno a pusť hru"""
        name = self.name_entry.confirm()
        if name is None:
            return
        self.player_name = name
        highscore.save_last_name(name)
        self._build_highscore_page()

    def on_text(self, text):
        """Psaní textu (jen pro zadání jména)"""
        if self.name_entry.active:
            self.name_entry.add_text(text)

    def on_draw(self):
        """Vykreslení na obrazovku"""
        # Barva pozadí - plynule mezi dnem a nocí
        night = self.night_visual()
        self.background_color = lerp_color(DAY_BACKGROUND_COLOR, NIGHT_BACKGROUND_COLOR, night)
        
        self.clear()

        # Noční záře pod robotem - pod všemi sprity, ať nepřátelé a miny drží barvy a obrysy
        if night > 0:
            self.night_glow.position = self.player.position
            self.night_glow.alpha = round(255 * night)
            self.night_glow_list.draw()
        
        # Vykresli miny
        self.mine_list.draw()
        
        # Vykresli bonusy
        self.bonus_list.draw()
        
        # Vykresli blikající červené středy min
        blink_on = (self.blink_timer % 1.0) < 0.5
        for mine in self.mine_list:
            mine.draw_core(blink_on)
        
        # Dráhy výpadů (Beran) - pod nepřáteli
        for enemy in self.enemy_list:
            if enemy.HAS_OVERLAY:
                enemy.draw_overlay()

        # Vykresli nepřátele
        self.enemy_list.draw()

        # Vykresli hologram (Světelná návnada)
        self.decoy_list.draw()
        for decoy in self.decoy_list:
            decoy.draw_extras()

        # Vykresli buddyho (AI parťák)
        buddy_cannon = self.current_cannon_length()
        for buddy in self.buddy_list:
            buddy.set_body_color(buddy.body_color(night))
        self.buddy_list.draw()
        for buddy in self.buddy_list:
            buddy.draw_extras(night, buddy_cannon)

        # Vykresli hráče
        self.player_list.draw()
        
        # Vykresli vnější kruh (perimetr)
        if not self.player.game_over:
            outline_color = self.robot_color()
            arcade.draw_circle_outline(
                self.player.center_x,
                self.player.center_y,
                PERIMETER_RADIUS,
                outline_color,
                2
            )
            
            # Vykresli dělo
            angle_rad = math.radians(self.cannon_angle)
            
            cannon_start_x = self.player.center_x + PERIMETER_RADIUS * math.cos(angle_rad)
            cannon_start_y = self.player.center_y + PERIMETER_RADIUS * math.sin(angle_rad)
            
            # Vypočítej délku děla
            current_cannon_length = self.current_cannon_length()
            
            cannon_end_x = self.player.center_x + (PERIMETER_RADIUS + current_cannon_length) * math.cos(angle_rad)
            cannon_end_y = self.player.center_y + (PERIMETER_RADIUS + current_cannon_length) * math.sin(angle_rad)
            
            if current_cannon_length > 0:
                cannon_color = outline_color
                arcade.draw_line(
                    cannon_start_x, cannon_start_y,
                    cannon_end_x, cannon_end_y,
                    cannon_color,
                    5
                )
                
                # Vykresli druhé dělo (opačný směr) pokud má bonus
                if self.has_second_cannon:
                    angle_rad_2 = math.radians(self.cannon_angle + 180)
                    cannon_start_x_2 = self.player.center_x + PERIMETER_RADIUS * math.cos(angle_rad_2)
                    cannon_start_y_2 = self.player.center_y + PERIMETER_RADIUS * math.sin(angle_rad_2)
                    cannon_end_x_2 = self.player.center_x + (PERIMETER_RADIUS + current_cannon_length) * math.cos(angle_rad_2)
                    cannon_end_y_2 = self.player.center_y + (PERIMETER_RADIUS + current_cannon_length) * math.sin(angle_rad_2)
                    arcade.draw_line(
                        cannon_start_x_2, cannon_start_y_2,
                        cannon_end_x_2, cannon_end_y_2,
                        cannon_color,
                        5
                    )
        
        # Vykresli laser
        if self.laser_active and not self.player.game_over:
            if self.is_day:
                laser_color = DAY_ROBOT_COLOR
            else:
                laser_color = NIGHT_ROBOT_COLOR
            arcade.draw_line(
                self.laser_start_x, self.laser_start_y,
                self.laser_end_x, self.laser_end_y,
                laser_color,
                3
            )
            # Druhý laser (pokud má druhé dělo)
            if self.has_second_cannon:
                arcade.draw_line(
                    self.laser_start_x_2, self.laser_start_y_2,
                    self.laser_end_x_2, self.laser_end_y_2,
                    laser_color,
                    3
                )
        
        # Vykresli shockwave animaci
        if self.shockwave_active and not self.player.game_over:
            arcade.draw_circle_outline(
                self.player.center_x,
                self.player.center_y,
                self.shockwave_radius_current,
                SHOCKWAVE_COLOR,
                5  # Tloušťka kruhu (mírně zvětšeno)
            )
        
        # Vykresli light bomb animaci (velká vlna ze středu)
        if self.light_bomb_active and not self.player.game_over:
            arcade.draw_circle_outline(
                self.player.center_x,
                self.player.center_y,
                self.light_bomb_radius_current,
                LIGHT_BOMB_COLOR,
                20  # Tloušťka kruhu - více hrozivé
            )
        
        # Vykresli respawn bomb animaci (menší vlna při použití extra života)
        if self.respawn_bomb_active and not self.player.game_over:
            arcade.draw_circle_outline(
                self.player.center_x,
                self.player.center_y,
                self.respawn_bomb_radius_current,
                (100, 255, 100),  # Zelená barva pro respawn
                15  # Tloušťka kruhu
            )
        
        # Vykresli banner podle dne/noci
        if self.is_day:
            self.draw_cannon_bar()
        else:
            self.draw_battery_bar()
        
        # Vykresli název písně
        self.draw_song_name()
        
        # Vykresli skóre
        self.vykresli_skore()
        
        # Vykresli nabíjení světelné bomby (nahoře uprostřed nad dělem)
        self.draw_light_bomb_count()
        
        # Vykresli stav bonusů (nahoře vlevo)
        self.draw_bonus_status()

        # Časová brzda - tyrkysový rámeček kolem obrazovky
        self.draw_time_brake_overlay()

        # Výběr předmětu (pravý okraj obrazovky)
        self.draw_item_selector()

        # Zobraz "F1 menu" vlevo nahoře
        self.hud.draw(
            "f1_menu",
            "F1 menu",
            10,
            SCREEN_HEIGHT - 30,
            (150, 150, 150),
            16,
            anchor_x="left",
            anchor_y="center"
        )

        # Zobraz FPS vpravo pod časem (hodnota se obnovuje v on_update 2× za sekundu)
        fps_text_x = SCREEN_WIDTH - 200
        fps_text_y = SCREEN_HEIGHT - 90  # Pod časem (čas je na -65)
        self.hud.draw(
            "fps",
            f"FPS: {self.fps_display:.1f}",
            fps_text_x,
            fps_text_y,
            (100, 100, 100),
            14,
            anchor_x="left",
            anchor_y="center"
        )
        
        # Pauza - ztmavení a nápis přes hru (menu se kreslí až přes ni)
        self.draw_pause_overlay()

        if DEBUG_HUD:
            self.draw_debug_hud()

        # Vykresli menu (pokud je viditelné)
        self.menu.draw()

        # Okno pro zadání jména (při startu hry)
        self.name_entry.draw()
    
    def draw_cannon_bar(self):
        """Vykreslí progress bar pro dobití děla (den)"""
        bar_x = SCREEN_WIDTH // 2
        bar_y = SCREEN_HEIGHT - 56  # Pod nabíjením světelné bomby
        bar_width = 300
        bar_height = 20
        
        charge_percentage = min(1.0, self.laser_charge_time / LASER_RECHARGE_TIME)
        
        text_color = arcade.color.WHITE
        bar_outline_color = arcade.color.WHITE
        bar_fill_color = arcade.color.WHITE
        
        text_label = "Světelné dělo:"
        text_x = bar_x - bar_width // 2 - 150
        text_y = bar_y
        
        self.hud.draw(
            "cannon_bar",
            text_label,
            text_x, text_y,
            text_color,
            16,
            anchor_x="left",
            anchor_y="center"
        )
        
        bar_left = bar_x - bar_width // 2
        bar_bottom = bar_y - bar_height // 2
        bar_top = bar_y + bar_height // 2
        
        border_width = 2
        arcade.draw_lbwh_rectangle_outline(
            bar_left,
            bar_bottom,
            bar_width,
            bar_height,
            bar_outline_color,
            border_width
        )
        
        if charge_percentage > 0:
            filled_width = bar_width * charge_percentage
            filled_right = bar_left + filled_width
            
            arcade.draw_lrbt_rectangle_filled(
                bar_left,
                filled_right,
                bar_bottom,
                bar_top,
                bar_fill_color
            )
    
    def draw_battery_bar(self):
        """Vykreslí banner baterie pro shockwave (noc)"""
        bar_x = SCREEN_WIDTH // 2  
        bar_y = SCREEN_HEIGHT - 56  # Pod nabíjením světelné bomby
        bar_width = 300
        bar_height = 20
        
        charge_percentage = self.player.shockwave_charges / self.player.max_shockwave_charges
        
        text_color = arcade.color.WHITE
        bar_outline_color = arcade.color.WHITE
        bar_fill_color = arcade.color.WHITE
        
        text_label = "Baterie (vln):"
        text_x = bar_x - bar_width // 2 - 150
        text_y = bar_y
        
        self.hud.draw(
            "battery_bar",
            text_label,
            text_x, text_y,
            text_color,
            16,
            anchor_x="left",
            anchor_y="center"
        )
        
        bar_left = bar_x - bar_width // 2
        bar_bottom = bar_y - bar_height // 2
        bar_top = bar_y + bar_height // 2
        
        border_width = 2 
        arcade.draw_lbwh_rectangle_outline(
            bar_left,
            bar_bottom,
            bar_width,
            bar_height,
            bar_outline_color,
            border_width
        )
        
        if charge_percentage > 0:
            filled_width = bar_width * charge_percentage
            filled_right = bar_left + filled_width
            
            arcade.draw_lrbt_rectangle_filled(
                bar_left,
                filled_right,
                bar_bottom,
                bar_top,
                bar_fill_color
            )
    
    def draw_song_name(self):
        """Vykreslí název aktuální písně (pokud je timer aktivní)"""
        if self.song_name_display_timer > 0:
            # Umístění mezi dělo a skóre (více napravo)
            text_x = SCREEN_WIDTH - 450
            text_y = SCREEN_HEIGHT - 56  # V řádku s lištou děla / baterie
            text_color = arcade.color.CYAN
            
            # Přidej symbol hudby
            song_text = f"♪ {self.current_song_name} ♪"
            
            self.hud.draw(
                "song_name",
                song_text,
                text_x, text_y,
                text_color,
                16,
                anchor_x="center",
                anchor_y="center",
                bold=True
            )
    
    def vykresli_skore(self):
        """Vykreslí skóre a herní čas"""
        text_x = SCREEN_WIDTH - 200
        text_y = SCREEN_HEIGHT - 40
        
        score_text = f"Skóre: {self.score}"
        text_color = NIGHT_ROBOT_COLOR
        
        self.hud.draw(
            "score",
            score_text,
            text_x, text_y,
            text_color,
            16,
            anchor_x="left",
            anchor_y="center"
        )
        
        # Herní čas (sekundy,milisekundy)
        seconds = int(self.game_time)
        milliseconds = int((self.game_time - seconds) * 1000)
        time_text = f"Čas: {seconds},{milliseconds:03d}s"
        
        self.hud.draw(
            "game_time",
            time_text,
            text_x, text_y - 25,
            text_color,
            16,
            anchor_x="left",
            anchor_y="center"
        )
    
    def draw_light_bomb_count(self):
        """Nabíjení světelné bomby nahoře uprostřed, nad lištou děla / baterie.

        Stejné zarovnání jako lišta děla: popisek vlevo, lišta 300 px, za ní
        odpočet sekund (nabíjí se); nabitá = plná zlatá pulzující lišta.
        """
        bar_width, bar_height = 300, 20  # Stejná výška jako lišta děla
        bar_left = SCREEN_WIDTH // 2 - bar_width // 2
        bar_y = SCREEN_HEIGHT - 24
        bar_bottom = bar_y - bar_height // 2
        text_x = bar_left - 8  # Popisek zarovnaný doprava k liště (je delší než u děla)
        after_bar_x = bar_left + bar_width + 12

        if self.light_bomb_count > 0:
            # Nabitá - celá lišta zlatě pulzuje, po nabití krátce zazáří
            pulse = (math.sin(self.game_time * 4) + 1) / 2
            flash = self.light_bomb_ready_flash / 1.5
            mix = min(1.0, 0.5 + 0.5 * pulse + flash)
            color = tuple(int(c * (0.6 + 0.4 * mix)) for c in LIGHT_BOMB_COLOR)
            self.hud.draw("light_bomb", "Světelná bomba:", text_x, bar_y, color, 16,
                          anchor_x="right", anchor_y="center")
            arcade.draw_lbwh_rectangle_filled(bar_left, bar_bottom, bar_width, bar_height, color)
            if self.light_bomb_count > 1:
                self.hud.draw("light_bomb_ready", f"×{self.light_bomb_count}", after_bar_x, bar_y,
                              color, 14, anchor_x="left", anchor_y="center", bold=True)
            if self.light_bomb_ready_flash > 0:
                # Záblesk kolem lišty jako potvrzení nabití
                grow = (1 - flash) * 8
                arcade.draw_lbwh_rectangle_outline(bar_left - grow, bar_bottom - grow,
                                                   bar_width + 2 * grow, bar_height + 2 * grow,
                                                   (*LIGHT_BOMB_COLOR, int(255 * flash)), 2)
            return

        # Nabíjí se - lišta se plní (a postupně zezlátne) + odpočet sekund
        progress = min(1.0, self.light_bomb_charge / LIGHT_BOMB_RECHARGE_TIME)
        remaining = max(0, math.ceil(LIGHT_BOMB_RECHARGE_TIME - self.light_bomb_charge))
        self.hud.draw("light_bomb", "Světelná bomba:", text_x, bar_y, (150, 150, 150), 16,
                      anchor_x="right", anchor_y="center")
        arcade.draw_lbwh_rectangle_filled(bar_left, bar_bottom, bar_width, bar_height, (40, 40, 50))
        if progress > 0:
            fill_color = tuple(int(80 + (c - 80) * progress) for c in LIGHT_BOMB_COLOR)
            arcade.draw_lbwh_rectangle_filled(bar_left, bar_bottom, bar_width * progress, bar_height,
                                              fill_color)
        arcade.draw_lbwh_rectangle_outline(bar_left, bar_bottom, bar_width, bar_height,
                                           (120, 120, 130), 1)
        self.hud.draw("light_bomb_countdown", f"{remaining} s", after_bar_x, bar_y,
                      (180, 180, 180), 14, anchor_x="left", anchor_y="center")

    def draw_bonus_status(self):
        """Vykreslí stav všech bonusů nahoře vlevo"""
        text_x = 10
        base_y = SCREEN_HEIGHT - 70  # Pod časem / F1 menu
        line_height = 25
        
        # Barvy
        color_active = (100, 255, 100)  # Zelená pro aktivní (ano)
        color_inactive = (100, 100, 100)  # Šedá pro neaktivní (ne)
        
        # 1. Extra život (ano/ne)
        has_extra_life = "extra_zivot" in self.collected_bonus_types
        lives_status = "ano" if has_extra_life else "ne"
        lives_color = color_active if has_extra_life else color_inactive
        self.hud.draw(
            "bonus_extra_zivot",
            f"Extra život: {lives_status}",
            text_x, base_y,
            lives_color,
            16,
            anchor_x="left",
            anchor_y="center"
        )
        
        # 2. Extra miny (zdvojnásobení max počtu)
        has_miny_bonus = "miny" in self.collected_bonus_types
        miny_status = "ano" if has_miny_bonus else "ne"
        miny_color = color_active if has_miny_bonus else color_inactive
        self.hud.draw(
            "bonus_miny",
            f"Extra miny: {miny_status}",
            text_x, base_y - line_height,
            miny_color,
            16,
            anchor_x="left",
            anchor_y="center"
        )
        
        # 3. Shockwave bonus radius
        has_shockwave_bonus = "shockwave" in self.collected_bonus_types
        shockwave_status = "ano" if has_shockwave_bonus else "ne"
        shockwave_color = color_active if has_shockwave_bonus else color_inactive
        self.hud.draw(
            "bonus_shockwave",
            f"Shockwave bonus: {shockwave_status}",
            text_x, base_y - line_height * 2,
            shockwave_color,
            16,
            anchor_x="left",
            anchor_y="center"
        )
        
        # 4. Druhé dělo
        has_cannon_bonus = "kanon" in self.collected_bonus_types
        cannon_status = "ano" if has_cannon_bonus else "ne"
        cannon_color = color_active if has_cannon_bonus else color_inactive
        self.hud.draw(
            "bonus_kanon",
            f"Druhé dělo: {cannon_status}",
            text_x, base_y - line_height * 3,
            cannon_color,
            16,
            anchor_x="left",
            anchor_y="center"
        )
        
        # 5. Naváděné miny
        has_guided_mines = "navadene_miny" in self.collected_bonus_types
        guided_status = "ano" if has_guided_mines else "ne"
        guided_color = color_active if has_guided_mines else color_inactive
        self.hud.draw(
            "bonus_navadene_miny",
            f"Naváděné miny: {guided_status}",
            text_x, base_y - line_height * 4,
            guided_color,
            16,
            anchor_x="left",
            anchor_y="center"
        )

        # 6. Průrazný laser (zbývající výstřely)
        pierce_status = "ano" if self.has_pierce_laser else "ne"
        pierce_color = color_active if self.has_pierce_laser else color_inactive
        self.hud.draw(
            "bonus_prurazny_laser",
            f"Průrazný laser: {pierce_status}",
            text_x, base_y - line_height * 5,
            pierce_color,
            16,
            anchor_x="left",
            anchor_y="center"
        )

        # 7. Extra baterie (2x víc vln v noci)
        has_battery = "extra_baterie" in self.collected_bonus_types
        self.hud.draw(
            "bonus_extra_baterie",
            f"Extra baterie: {'ano' if has_battery else 'ne'}",
            text_x, base_y - line_height * 6,
            color_active if has_battery else color_inactive,
            16,
            anchor_x="left",
            anchor_y="center"
        )

    def draw_pause_overlay(self):
        """Ztmavená obrazovka s nápisem PAUZA"""
        if not self.paused or self.menu.visible:
            return
        arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (0, 0, 0, 150))
        self.hud.draw("pause_title", "PAUZA", SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 180,
                      arcade.color.WHITE, 64, anchor_x="center", anchor_y="center", bold=True)
        self.hud.draw("pause_hint", "P = pokračovat     F1 = menu", SCREEN_WIDTH // 2,
                      SCREEN_HEIGHT // 2 + 120, (180, 180, 180), 18,
                      anchor_x="center", anchor_y="center")

    def toggle_pause(self):
        """Pauza na P: hra stojí, kurzor je volný. Po návratu vrátí kurzor na robota,
        aby robot neskočil tam, kam mezitím uhnula myš."""
        self.paused = not self.paused
        self.stop_cannon_rotation()
        if self.paused:
            self.set_mouse_visible(True)
            print("DEBUG: Pauza")
        else:
            self.set_mouse_visible(False)
            self.update_mouse_mode()
            if not self.mouse_exclusive:
                self.set_mouse_position(int(self.player.center_x), int(self.player.center_y))
            print("DEBUG: Pokračuje se")

    def draw_time_brake_overlay(self):
        """Tyrkysový rámeček a odpočet, když běží Časová brzda"""
        if self.time_brake_timer <= 0:
            return
        alpha = 90 + int(60 * (math.sin(self.game_time * 6) + 1) / 2)
        arcade.draw_lbwh_rectangle_outline(4, 4, SCREEN_WIDTH - 8, SCREEN_HEIGHT - 8,
                                           (*TIME_BRAKE_COLOR, alpha), 8)
        self.hud.draw(
            "time_brake",
            f"Časová brzda {self.time_brake_timer:.1f}s",
            SCREEN_WIDTH // 2, 30,
            TIME_BRAKE_COLOR, 16,
            anchor_x="center", anchor_y="center", bold=True
        )

    def _item_panel_geometry(self):
        """Rozměry bočního panelu předmětů: (cx, cy, panel_top, panel_bottom)"""
        panel_width = 120
        cx = SCREEN_WIDTH - panel_width // 2 - 4
        cy = SCREEN_HEIGHT // 2
        return cx, cy, cy + 115, cy - 125

    def _build_item_panel_shapes(self):
        """Sestav tvar bočního panelu jednou (draw_polygon_filled by ho každý snímek
        znovu rozkládal na trojúhelníky)."""
        _, _, panel_top, panel_bottom = self._item_panel_geometry()
        panel_left = SCREEN_WIDTH - 120 - 8
        # Zaoblené jsou jen levé rohy (do hrací plochy), pravá strana je přilepená k okraji
        corner_r = 14
        outline = [(SCREEN_WIDTH + 4, panel_top)]
        for corner_x, corner_y, start_deg in ((panel_left + corner_r, panel_top - corner_r, 90),
                                              (panel_left + corner_r, panel_bottom + corner_r, 180)):
            for step in range(9):
                a = math.radians(start_deg + step * 90 / 8)
                outline.append((corner_x + corner_r * math.cos(a), corner_y + corner_r * math.sin(a)))
        outline.append((SCREEN_WIDTH + 4, panel_bottom))

        shapes = arcade.shape_list.ShapeElementList()
        shapes.append(arcade.shape_list.create_polygon(outline, (25, 25, 35, 220)))
        shapes.append(arcade.shape_list.create_line_strip(outline, (130, 130, 150), 2))
        shapes.append(arcade.shape_list.create_line(panel_left + 8, panel_top - 26,
                                                    SCREEN_WIDTH - 10, panel_top - 26,
                                                    (80, 80, 95), 1))
        return shapes

    def draw_item_selector(self):
        """Předmět vybraný kolečkem myši - pravý okraj obrazovky.

        Žádný předmět = nic. Jeden = jen ikona. Víc = ikona + šipky nahoru/dolů.
        Otočení kolečkem zvětší šipku a ikona přijede z její strany.
        Použití (stisk kolečka) ikonu krátce zvětší.
        """
        available = self.available_items()
        # Během animace použití ukazuj použitý předmět, i když už došel
        key = self.item_use_key if self.item_use_timer > 0 else self.selected_item
        if key is None or (key not in available and self.item_use_timer <= 0):
            return

        cx, cy, panel_top, panel_bottom = self._item_panel_geometry()
        icon_size = 72

        # Boční panel (HUD) - tvar je předpočítaný v _build_item_panel_shapes
        self.item_panel_shapes.draw()
        self.hud.draw("item_title", "PŘEDMĚT", cx, panel_top - 13, (150, 150, 165), 10,
                         anchor_x="center", anchor_y="center", bold=True)

        # Animace použití: ikona naroste a vrátí se (0 -> 1 -> 0)
        use_anim = 0.0
        if self.item_use_timer > 0:
            progress = 1 - self.item_use_timer / 0.4
            use_anim = math.sin(progress * math.pi)
        size = icon_size * (1 + 0.4 * use_anim)

        # Animace přepnutí: ikona přijede od šipky, kterou se točilo
        slide = 0.0
        if self.item_scroll_timer > 0:
            slide = -self.item_scroll_dir * 30 * (self.item_scroll_timer / 0.2)

        texture = self.item_textures.get(key)
        if texture:
            arcade.draw_texture_rect(texture, arcade.XYWH(cx, cy + slide, size, size))

        # Počet kusů
        count = self.item_count(key)
        if count > 1:
            self.hud.draw("item_count", f"×{count}", cx + icon_size // 2, cy - icon_size // 2,
                             arcade.color.WHITE, 14, anchor_x="right", anchor_y="center", bold=True)

        # Název
        self.hud.draw("item_name", ITEM_NAMES[key], cx, panel_bottom + 14,
                         (190, 190, 190), 10, anchor_x="center", anchor_y="center")

        # Šipky jen když je z čeho vybírat
        if len(available) > 1:
            for direction in (-1, 1):  # -1 = horní šipka, +1 = dolní
                arrow = 10
                if self.item_scroll_timer > 0 and self.item_scroll_dir == direction:
                    arrow = 10 + 8 * (self.item_scroll_timer / 0.2)
                tip_y = cy - direction * (icon_size // 2 + 18 + arrow)
                base_y = tip_y + direction * arrow
                arcade.draw_triangle_filled(
                    cx, tip_y,
                    cx - arrow, base_y,
                    cx + arrow, base_y,
                    (220, 220, 220)
                )
    
    def update_laser_position(self, do_damage=True):
        """Vypočítá pozice laseru a kolize
        
        Args:
            do_damage: Pokud True, udělí damage nepřátelům při kolizi
        """
        angle_rad = math.radians(self.cannon_angle)
        cannon_end_x = self.player.center_x + (PERIMETER_RADIUS + CANNON_LENGTH) * math.cos(angle_rad)
        cannon_end_y = self.player.center_y + (PERIMETER_RADIUS + CANNON_LENGTH) * math.sin(angle_rad)
        
        self.laser_start_x = cannon_end_x
        self.laser_start_y = cannon_end_y
        
        # Najdi konec laseru (a uděl zásahy)
        self.laser_end_x, self.laser_end_y = self._trace_laser(
            self.laser_start_x, self.laser_start_y, angle_rad, do_damage
        )

        # Druhý laser (pokud má druhé dělo)
        if self.has_second_cannon:
            angle_rad_2 = math.radians(self.cannon_angle + 180)
            self.laser_start_x_2 = self.player.center_x + (PERIMETER_RADIUS + CANNON_LENGTH) * math.cos(angle_rad_2)
            self.laser_start_y_2 = self.player.center_y + (PERIMETER_RADIUS + CANNON_LENGTH) * math.sin(angle_rad_2)
            self.laser_end_x_2, self.laser_end_y_2 = self._trace_laser(
                self.laser_start_x_2, self.laser_start_y_2, angle_rad_2, do_damage
            )

    def _trace_laser(self, start_x, start_y, angle_rad, do_damage):
        """Spočítej dráhu jednoho paprsku, uděl zásahy a vrať jeho konec.

        Běžný výstřel zasáhne prvního nepřítele a skončí na něm.
        Průrazný výstřel (self.laser_pierce) projde až PIERCE_MAX_TARGETS nepřáteli;
        skončí na posledním z nich, nebo letí až k okraji, pokud jich v řadě je méně.
        """
        screen_end_x, screen_end_y = calculate_laser_end(
            start_x, start_y, angle_rad, SCREEN_WIDTH, SCREEN_HEIGHT
        )
        max_hits = PIERCE_MAX_TARGETS if self.laser_pierce else 1
        hits = find_laser_hits(start_x, start_y, screen_end_x, screen_end_y,
                               self.enemy_list, max_hits)

        if do_damage:
            for _, _, enemy in hits:
                # Pokud nepřítel zemře, přidej skóre a bonus
                if enemy.take_damage(1):
                    self.score += 1
                    self.spawn_bonus_from_enemy(enemy)

        if hits and len(hits) >= max_hits:
            return hits[-1][0], hits[-1][1]
        return screen_end_x, screen_end_y
    
    def mouse_sensitivity(self) -> float:
        return MOUSE_SENSITIVITY.get(self.difficulty_name, 1.0)

    def update_mouse_mode(self):
        """Zamkni myš, když se hraje se sníženou citlivostí. V menu, při zadávání
        jména a mimo fokus okna musí být myš volná."""
        want = (self.mouse_sensitivity() != 1.0 and self.window_active
                and not self.menu.visible and not self.name_entry.active and not self.paused)
        if want != self.mouse_exclusive:
            self.set_exclusive_mouse(want)
            self.mouse_exclusive = want
            print(f"DEBUG: Myš {'zamčena, citlivost ' + str(self.mouse_sensitivity()) if want else 'uvolněna'}")

    def on_update(self, delta_time):
        """Update logiky hry"""
        self.update_mouse_mode()

        # Hodnota FPS pro HUD - obnovuj jen 2× za sekundu
        self.fps_timer += delta_time
        if self.fps_timer >= 0.5:
            self.fps_timer = 0
            self.fps_display = arcade.get_fps()

        # Online high score dorazil z vlákna na pozadí - přestav stránku (v hlavním vlákně)
        if highscore.poll_online():
            self._build_highscore_page()

        # Zadávání jména - hra stojí, hraje jen hudba
        if self.name_entry.active:
            self.update_music(delta_time)
            return

        # Pokud je menu otevřené nebo je pauza, zastavíme game loop
        if self.menu.visible or self.paused:
            # Pouze aktualizuj hudbu (aby hrála i v menu)
            self.update_music(delta_time)
            return
        
        # Update hráče
        if self.player.game_over:
            self.player.explode_timer -= delta_time
            self.player.update_game_over()
            if self.player.explode_timer <= 0:
                self.restart_game()
                return
        
        if self.player.game_over:
            return
        
        # Rotace děla
        if self.rotate_left:
            self.cannon_angle += ROTATION_SPEED
        if self.rotate_right:
            self.cannon_angle -= ROTATION_SPEED
        
        self.cannon_angle = self.cannon_angle % 360
        
        # Aktualizuj den/noc
        previous_day_state = self.is_day
        self.day_night_timer -= delta_time
        if self.day_night_timer <= 0:
            self.is_day = not self.is_day
            if self.is_day:
                self.day_night_timer = DAY_LENGTH
            else:
                self.day_night_timer = NIGHT_LENGTH
                self.laser_charge_time = 0
                # Dobij baterii na začátku noci (s bonusem Extra baterie na dvojnásobek)
                self.player.shockwave_charges = self.player.max_shockwave_charges
        
        # Plynulý vizuální přechod (soumrak / svítání)
        target = 0.0 if self.is_day else 1.0
        step = delta_time / DAY_NIGHT_TRANSITION if DAY_NIGHT_TRANSITION > 0 else 1.0
        if self.night_amount < target:
            self.night_amount = min(target, self.night_amount + step)
        elif self.night_amount > target:
            self.night_amount = max(target, self.night_amount - step)
        self.player.set_body_color(self.robot_color())

        if previous_day_state != self.is_day and not self.is_day:
            self.cannon_fade_timer = 0.0
        
        # Aktualizuj animaci zmizení děla
        if not self.is_day and self.cannon_fade_timer < self.cannon_fade_time:
            self.cannon_fade_timer += delta_time
            if self.cannon_fade_timer > self.cannon_fade_time:
                self.cannon_fade_timer = self.cannon_fade_time
        
        # Aktualizuj dobití
        if self.is_day:
            if self.laser_charge_time < LASER_RECHARGE_TIME:
                self.laser_charge_time += delta_time
                if self.laser_charge_time > LASER_RECHARGE_TIME:
                    self.laser_charge_time = LASER_RECHARGE_TIME
        else:
            self.laser_charge_time = 0
        
        # Odpočítávej laser
        if self.laser_active:
            self.laser_timer -= delta_time
            if self.laser_timer <= 0:
                self.laser_active = False
            else:
                # Přepočítej celý laser (start i konec) - sleduje aktuální úhel děla
                # do_damage=False - damage se uděluje pouze při výstřelu, ne každý frame
                self.update_laser_position(do_damage=False)
        
        # Aktualizuj naváděné miny (pokud existují)
        for mine in self.mine_list:
            if isinstance(mine, GuidedMine):
                mine.update(delta_time)
        
        # Aktualizuj blikání min
        self.blink_timer += delta_time * BLINK_SPEED
        
        # Aktualizuj shockwave animaci
        if self.shockwave_active:
            self.shockwave_timer += delta_time
            # Expanze vlny (používá current_shockwave_radius, který může být zvětšen bonusem)
            progress = self.shockwave_timer / SHOCKWAVE_ANIMATION_DURATION
            self.shockwave_radius_current = self.current_shockwave_radius * progress
            
            # Kontrola kolize s nepřáteli
            for enemy in self.enemy_list:
                if enemy.exploding:
                    continue
                
                # Přeskoč nepřátele, kteří už byli zasaženi touto vlnou
                if id(enemy) in self.shockwave_hit_enemies:
                    continue
                
                # Vzdálenost od hráče (mezi středy)
                dx = enemy.center_x - self.player.center_x
                dy = enemy.center_y - self.player.center_y
                distance = math.sqrt(dx * dx + dy * dy)
                
                # Použij VIZUÁLNÍ poloměr nepřítele (RADIUS * SCALE_MULTIPLIER)
                visual_radius = enemy.RADIUS * getattr(enemy, 'SCALE_MULTIPLIER', 1)
                
                # Pokud okraj vlny dosáhne okraje nepřítele, zničit ho
                # distance = vzdálenost mezi středy
                # Pro kolizi: okraj vlny >= okraj nepřítele
                if distance <= self.shockwave_radius_current + visual_radius:
                    # Označ nepřítele jako zasaženého touto vlnou
                    self.shockwave_hit_enemies.add(id(enemy))
                    # Udeř nepřítele (pokud zemře, přidej skóre a bonus)
                    if enemy.take_damage(1):
                        self.score += 1
                        self.spawn_bonus_from_enemy(enemy)
            
            # Konec animace
            if self.shockwave_timer >= SHOCKWAVE_ANIMATION_DURATION:
                self.shockwave_active = False
                self.shockwave_timer = 0
                self.shockwave_hit_enemies.clear()  # Reset pro další vlnu
        
        # Aktualizuj light bomb animaci (světelná atomová bomba)
        if self.light_bomb_active:
            self.light_bomb_timer += delta_time
            # Expanze vlny přes celou obrazovku
            progress = self.light_bomb_timer / LIGHT_BOMB_ANIMATION_DURATION
            # Maximální poloměr = diagonála obrazovky (aby dosáhla do všech rohů)
            max_radius = math.sqrt(SCREEN_WIDTH ** 2 + SCREEN_HEIGHT ** 2)
            self.light_bomb_radius_current = max_radius * progress
            
            # Zniči všechny nepřátele, které vlna zasáhne
            for enemy in self.enemy_list:
                if enemy.exploding:
                    continue
                
                # Vzdálenost od hráče (mezi středy)
                dx = enemy.center_x - self.player.center_x
                dy = enemy.center_y - self.player.center_y
                distance = math.sqrt(dx * dx + dy * dy)
                
                # Použij VIZUÁLNÍ poloměr nepřítele (RADIUS * SCALE_MULTIPLIER)
                visual_radius = enemy.RADIUS * getattr(enemy, 'SCALE_MULTIPLIER', 1)
                
                # Pokud okraj vlny dosáhne okraje nepřítele, zničit ho
                if distance <= self.light_bomb_radius_current + visual_radius:
                    # Odolný nepřítel (Pancerník) přežije a naštve se
                    if getattr(enemy, 'BOMB_RESISTANT', False):
                        enemy.on_light_bomb()
                        continue
                    # Instakill - udělí damage = max_health
                    damage = getattr(enemy, 'MAX_HEALTH', 1)
                    if enemy.take_damage(damage):
                        self.score += 1
                        self.spawn_bonus_from_enemy(enemy)
            
            # Konec animace
            if self.light_bomb_timer >= LIGHT_BOMB_ANIMATION_DURATION:
                self.light_bomb_active = False
                self.light_bomb_timer = 0
        
        # Aktualizuj respawn bomb animaci (menší bomba při použití extra života)
        if self.respawn_bomb_active:
            self.respawn_bomb_timer += delta_time
            # Expanze vlny (půlka obrazovky)
            progress = self.respawn_bomb_timer / LIGHT_BOMB_ANIMATION_DURATION
            self.respawn_bomb_radius_current = self.respawn_bomb_max_radius * progress
            
            # Zniči nepřátele v dosahu
            for enemy in self.enemy_list:
                if enemy.exploding:
                    continue
                
                # Vzdálenost od hráče (mezi středy)
                dx = enemy.center_x - self.player.center_x
                dy = enemy.center_y - self.player.center_y
                distance = math.sqrt(dx * dx + dy * dy)
                
                # Použij VIZUÁLNÍ poloměr nepřítele
                visual_radius = enemy.RADIUS * getattr(enemy, 'SCALE_MULTIPLIER', 1)
                
                # Pokud okraj vlny dosáhne okraje nepřítele, zničit ho
                if distance <= self.respawn_bomb_radius_current + visual_radius:
                    if getattr(enemy, 'BOMB_RESISTANT', False):
                        enemy.on_light_bomb()
                        continue
                    damage = getattr(enemy, 'MAX_HEALTH', 1)
                    if enemy.take_damage(damage):
                        self.score += 1
            
            # Konec animace
            if self.respawn_bomb_timer >= LIGHT_BOMB_ANIMATION_DURATION:
                self.respawn_bomb_active = False
                self.respawn_bomb_timer = 0
        
        # Aktualizuj celkový čas hry
        self.game_time += delta_time

        # Nabíjení světelné bomby (jednou za LIGHT_BOMB_RECHARGE_TIME sekund)
        self.update_light_bomb_charge(delta_time)
        
        # Spawn nepřátel - každý typ samostatně
        for enemy_type in ENEMY_TYPES.keys():
            enemy_config = ENEMY_CONFIG[enemy_type]
            
            # Kontrola, zda už můžeme spawnovat tento typ (start_time)
            if self.game_time < enemy_config['start_time']:
                continue
            
            # UFO neletí pokud má hráč všechny bonusy
            if enemy_type == "ufo" and self.has_all_bonuses():
                continue
            
            # Kontrola maximálního počtu (upraveno podle obtížnosti)
            current_count = sum(1 for enemy in self.enemy_list 
                              if enemy.ENEMY_TYPE_NAME == enemy_type)
            # Škálování max_count podle obtížnosti, zaokrouhleno nahoru (min 1)
            scaled_max_count = max(1, math.ceil(enemy_config['max_count'] * self.difficulty_scale))
            if current_count >= scaled_max_count:
                continue
            
            # Aktualizuj spawn timer
            self.enemy_spawn_timers[enemy_type] -= delta_time
            if self.enemy_spawn_timers[enemy_type] <= 0:
                self.enemy_spawn_timers[enemy_type] = enemy_config['spawn_time']
                self.spawn_enemy(enemy_type)
        
        # Časová brzda (odpočet v reálném čase)
        if self.time_brake_timer > 0:
            self.time_brake_timer = max(0.0, self.time_brake_timer - delta_time)
        BaseEnemy.TIME_SCALE = TIME_BRAKE_FACTOR if self.time_brake_timer > 0 else 1.0

        # Světelná návnada (hologram)
        self.decoy_list.update(delta_time)

        # Buddy (AI parťák) - bojuje, pronásledovatelé jdou po něm (má přednost před návnadou,
        # ale obojí naráz stejně použít nejde)
        for buddy in list(self.buddy_list):
            buddy.update_ai(delta_time, self)
        active_buddy = self.active_buddy()
        if active_buddy is not None:
            BaseEnemy.DECOY = active_buddy
        else:
            BaseEnemy.DECOY = self.decoy_list[0] if len(self.decoy_list) > 0 else None

        # Animace výběru / použití předmětu
        self.item_scroll_timer = max(0.0, self.item_scroll_timer - delta_time)
        self.item_use_timer = max(0.0, self.item_use_timer - delta_time)

        # Update nepřátel (během brzdy běží jejich čas pomaleji)
        self.enemy_list.update(delta_time * BaseEnemy.TIME_SCALE)
        
        # Update bonusů
        self.bonus_list.update(delta_time)
        
        # Kolize hráče s bonusy
        if not self.player.game_over:
            collected_bonuses = arcade.check_for_collision_with_list(self.player, self.bonus_list)
            for bonus in collected_bonuses:
                bonus_type = getattr(bonus, 'BONUS_TYPE', 'unknown')
                
                if bonus_type == "bomba":
                    # Přidej náboj do světelné bomby
                    self.light_bomb_count += 1
                    self.collected_bonus_types.add("bomba")  # Označ jako sebraný
                    print(f"💣 Bonus sebrán! Světelná bomba aktivována!")
                
                elif bonus_type == "miny":
                    # Zdvojnásob maximální počet min
                    self.current_max_mines *= 2
                    self.collected_bonus_types.add("miny")  # Označ jako sebraný
                    print(f"💣 Bonus sebrán! Max min: {self.current_max_mines}")
                
                elif bonus_type == "shockwave":
                    # Zdvojnásob poloměr shockwave
                    self.current_shockwave_radius *= 2
                    self.collected_bonus_types.add("shockwave")  # Označ jako sebraný
                    print(f"💣 Bonus sebrán! Shockwave radius: {self.current_shockwave_radius}")
                
                elif bonus_type == "extra_zivot":
                    # Přidej extra život
                    self.extra_lives += 1
                    self.collected_bonus_types.add("extra_zivot")  # Označ jako sebraný
                    print(f"💚 Bonus sebrán! Extra život aktivován!")
                
                elif bonus_type == "kanon":
                    # Aktivuj druhé dělo
                    self.has_second_cannon = True
                    self.collected_bonus_types.add("kanon")  # Označ jako sebraný
                    print(f"🔫 Bonus sebrán! Druhé dělo aktivováno!")
                
                elif bonus_type == "navadene_miny":
                    # Aktivuj naváděné miny
                    self.has_guided_mines = True
                    self.collected_bonus_types.add("navadene_miny")  # Označ jako sebraný
                    print(f"🎯 Bonus sebrán! Naváděné miny aktivovány!")

                elif bonus_type == "buddy":
                    self.buddy_count += 1
                    print(f"🤖 Bonus sebrán! Buddy (zásoba: {self.buddy_count})")

                elif bonus_type == "navnada":
                    self.decoy_count += 1
                    print(f"🟣 Bonus sebrán! Světelná návnada (zásoba: {self.decoy_count})")

                elif bonus_type == "casova_brzda":
                    self.time_brake_count += 1
                    print(f"⏳ Bonus sebrán! Časová brzda (zásoba: {self.time_brake_count})")

                elif bonus_type == "prurazny_laser":
                    self.has_pierce_laser = True
                    self.collected_bonus_types.add("prurazny_laser")  # Označ jako sebraný
                    print(f"🔺 Bonus sebrán! Průrazný laser aktivován!")

                elif bonus_type == "extra_baterie":
                    # Dvojnásobná baterie - sebraná v noci přidá vlny hned
                    self.player.max_shockwave_charges = SHOCKWAVE_MAX_CHARGES * 2
                    if not self.is_day:
                        self.player.shockwave_charges += SHOCKWAVE_MAX_CHARGES
                    self.collected_bonus_types.add("extra_baterie")  # Označ jako sebraný
                    print(f"🔋 Bonus sebrán! Baterie: {self.player.max_shockwave_charges} vln")

                bonus.remove_from_sprite_lists()

            if collected_bonuses:
                self.ensure_item_selection()
                self.play_voice("bonus_acquired")
        
        # Kolize nepřátel s minami
        enemies_to_remove = []
        mines_to_remove = []
        
        for enemy in self.enemy_list:
            if enemy.exploding:
                continue
            
            hit_mines = arcade.check_for_collision_with_list(enemy, self.mine_list)
            
            # Každá mina = jeden zásah (stejně jako laser): ubere 1 život a zmizí.
            # Chráněné články hada zásah pohltí (take_damage vrátí False) - mina se i tak spotřebuje.
            for mine in hit_mines:
                if mine in mines_to_remove:
                    continue  # Tuhle minu už v tomto snímku spotřeboval jiný nepřítel
                if enemy.exploding:
                    break  # Předchozí mina ho zabila - zbylé miny zůstanou ležet
                mines_to_remove.append(mine)
                if enemy.take_damage(1):
                    enemies_to_remove.append(enemy)
                    self.score += 1
                    self.spawn_bonus_from_enemy(enemy)
        
        for mine in mines_to_remove:
            mine.remove_from_sprite_lists()
        
        # Kolize nepřátel s hráčem
        if not self.player.game_over:
            # Vybuchující nepřítel je už mimo hru - nesmí zabít hráče.
            # Kolize podle viditelných pixelů nepřítele a kruhu robota (ne podle hit boxů,
            # ty pokrývají i prázdná místa obrázku a hráč umíral bez viditelného dotyku).
            hit_enemies, hit_by_cannon = self.robot_hits(
                self.player.center_x, self.player.center_y, self.cannon_angle, self.has_second_cannon)

            # Během respawn bomby je hráč chráněn
            if hit_enemies and not self.respawn_bomb_active:
                for enemy in hit_enemies:
                    part = "dělo" if enemy in hit_by_cannon else "tělo robota"
                    print(f"DEBUG: Zásah hráče - {enemy.ENEMY_TYPE_NAME} ({part}), "
                          f"vzdálenost středů {math.hypot(enemy.center_x - self.player.center_x, enemy.center_y - self.player.center_y):.0f} px")
                if self.extra_lives > 0:
                    # Spotřebuj extra život a respawnuj
                    self.use_extra_life()
                else:
                    self._record_score()
                    self.player.start_game_over()
        
        # Kolize nepřátel s buddym - umírá stejně jako hráč (tělo i dělo)
        for buddy in self.buddy_list:
            if not buddy.fighting:
                continue
            hit_enemies, _ = self.robot_hits(buddy.center_x, buddy.center_y, buddy.cannon_angle, False)
            if hit_enemies:
                print(f"DEBUG: Buddy zničen - {hit_enemies[0].ENEMY_TYPE_NAME}")
                buddy.die()
                self.play_voice("buddy_down")

        # Aktualizuj hudbu
        self.update_music(delta_time)
        
        # Aktualizuj wave systém
        self.update_waves(delta_time)

        # Tlak kolem robota (10× za sekundu) + statistika pro ladění obtížnosti
        self.pressure_timer += delta_time
        if self.pressure_timer >= 0.1:
            self.pressure = self.measure_pressure()
            stats = self.debug_stats
            enemy_count = len(self.enemy_list)
            if enemy_count > stats["max_enemies"]:
                stats["max_enemies"], stats["max_enemies_time"] = enemy_count, self.game_time
            if self.pressure["free"] <= 1:
                stats["trapped_time"] += self.pressure_timer
            stats["min_free"] = min(stats["min_free"], self.pressure["free"])
            self.pressure_timer = 0.0
    
    def robot_hits(self, x, y, cannon_angle, second_cannon):
        """Nepřátelé, kteří se dotýkají robota v bodě (x, y) - hráče i buddyho.

        Kolize podle viditelných pixelů nepřítele a kruhu robota (ne podle hit boxů,
        ty pokrývají i prázdná místa obrázku a robot umíral bez viditelného dotyku).
        Zabíjí i dotek s dělem; v noci dělo mizí a neviditelné dělo zabíjet nesmí.

        Returns:
            (všichni zasahující nepřátelé, ti z nich, co zasáhli jen dělo)
        """
        hit_enemies = [enemy for enemy in self.enemy_list
                       if not enemy.exploding and sprite_touches_circle(enemy, x, y, ROBOT_RADIUS)]
        hit_by_cannon = []
        visible_length = self.current_cannon_length()
        if visible_length <= 0:
            return hit_enemies, hit_by_cannon
        cannon_angles = [cannon_angle]
        if second_cannon:
            cannon_angles.append(cannon_angle + 180)
        for angle in cannon_angles:
            angle_rad = math.radians(angle)
            start_x = x + PERIMETER_RADIUS * math.cos(angle_rad)
            start_y = y + PERIMETER_RADIUS * math.sin(angle_rad)
            end_x = start_x + visible_length * math.cos(angle_rad)
            end_y = start_y + visible_length * math.sin(angle_rad)
            for enemy in self.enemy_list:
                if enemy.exploding or enemy in hit_enemies:
                    continue
                # Viditelné pixely nepřítele proti úsečce děla (tloušťka 5 px jako při vykreslení)
                if sprite_touches_segment(enemy, start_x, start_y, end_x, end_y, 2.5):
                    hit_enemies.append(enemy)
                    hit_by_cannon.append(enemy)
        return hit_enemies, hit_by_cannon

    def enemy_hit(self, enemy) -> bool:
        """Zásah nepřítele za hráče (buddy): skóre a bonus z UFO jdou hráči"""
        if enemy.take_damage(1):
            self.score += 1
            self.spawn_bonus_from_enemy(enemy)
            return True
        return False

    def active_buddy(self):
        """Buddy, který právě bojuje (nebo None)"""
        for buddy in self.buddy_list:
            if buddy.fighting:
                return buddy
        return None

    def add_enemy(self, enemy):
        """Přidej nepřítele do hry (u hada přidá i všechny jeho články)"""
        # Každý, kdo může pronásledovat hráče (Prudič, Pancéřník...), potřebuje odkaz
        # na hráče - ať už přišel běžným spawnem, nebo vlnou
        if hasattr(enemy, 'player') and enemy.player is None:
            enemy.player = self.player
        if isinstance(enemy, Snake):
            enemy.player = self.player
            # Články přidej dřív než hlavu, aby se hlava kreslila navrch
            for segment in reversed(enemy.segments):
                self.enemy_list.append(segment)
        self.enemy_list.append(enemy)

    def spawn_enemy(self, enemy_type=None):
        """Vytvoř nového nepřítele
        
        Args:
            enemy_type: Typ nepřítele ('crab', 'star', ...). Pokud None, vybere náhodně.
        """
        # Pokud není zadán typ, vyber náhodně
        if enemy_type is None:
            enemy_type = random.choice(list(ENEMY_TYPES.keys()))
        
        EnemyClass = ENEMY_TYPES[enemy_type]
        
        # Speciální spawn pro UFO (flythrough) - letí přes obrazovku
        if EnemyClass.MOVEMENT_TYPE == "flythrough":
            self.spawn_ufo(EnemyClass)
            return
        
        # Vyber náhodný okraj
        edge = random.randint(0, 3)
        margin = EnemyClass.RADIUS + 30
        
        if edge == 0:  # Nahoře
            x = random.randint(margin, SCREEN_WIDTH - margin)
            y = SCREEN_HEIGHT - margin
        elif edge == 1:  # Vpravo
            x = SCREEN_WIDTH - margin
            y = random.randint(margin, SCREEN_HEIGHT - margin)
        elif edge == 2:  # Dole
            x = random.randint(margin, SCREEN_WIDTH - margin)
            y = margin
        else:  # Vlevo
            x = margin
            y = random.randint(margin, SCREEN_HEIGHT - margin)
        
        # Střed obrazovky jako cíl
        center_x = SCREEN_WIDTH // 2
        center_y = SCREEN_HEIGHT // 2
        
        # Vytvoř enemy - pro direct pohyb předej cílovou pozici
        if EnemyClass.MOVEMENT_TYPE == "direct":
            enemy = EnemyClass(x, y, side_direction=None, target_x=center_x, target_y=center_y)
        else:
            enemy = EnemyClass(x, y, side_direction=None)
        
        # Pokud je to torpédo, nastav reference na miny a hráče
        if enemy.MOVEMENT_TYPE == "seeking":
            enemy.mine_list = self.mine_list
            enemy.player = self.player
        
        # Pokud je to Prudic (player_seeking), nastav reference na hráče
        if enemy.MOVEMENT_TYPE in ("player_seeking", "wander"):
            enemy.player = self.player
        
        # Pokud je to postranní pohyb (krab), nastav optimální směr
        if enemy.MOVEMENT_TYPE == "sideway":
            dx = center_x - x
            dy = center_y - y
            angle_to_center = math.degrees(math.atan2(dy, dx))
            
            crab_angle = enemy.angle
            
            movement_left = abs(crab_angle + (-90))
            movement_right = abs(crab_angle + 90)
            
            angle_to_center_norm = angle_to_center % 360
            if angle_to_center_norm < 0:
                angle_to_center_norm += 360
            
            movement_left_norm = movement_left % 360
            movement_right_norm = movement_right % 360
            
            diff_left = min(abs(movement_left_norm - angle_to_center_norm), 
                           360 - abs(movement_left_norm - angle_to_center_norm))
            diff_right = min(abs(movement_right_norm - angle_to_center_norm), 
                            360 - abs(movement_right_norm - angle_to_center_norm))
            
            if diff_left < diff_right:
                enemy.side_direction = -1
            else:
                enemy.side_direction = 1
            
            # Přepočítej pohyb
            if enemy.side_direction == -1:
                movement_angle_degrees = enemy.angle + (-90)
            else:
                movement_angle_degrees = enemy.angle + 90
            movement_angle_rad = math.radians(abs(movement_angle_degrees))
            enemy.change_x = math.cos(movement_angle_rad) * enemy.SPEED
            enemy.change_y = math.sin(movement_angle_rad) * enemy.SPEED
        
        self.add_enemy(enemy)
    
    def spawn_ufo(self, EnemyClass):
        """Spawn UFO - letí přes obrazovku v náhodném směru
        
        Dráha je 10-30% od středu obrazovky (ne úplně v kraji ani ve středu)
        """
        margin = EnemyClass.RADIUS * EnemyClass.SCALE_MULTIPLIER + 50
        
        # Vyber náhodný okraj pro start (0=horní, 1=pravý, 2=dolní, 3=levý)
        start_edge = random.randint(0, 3)
        
        # Offset od středu (10-30% od středu obrazovky)
        offset_percent = random.uniform(0.1, 0.3)
        offset_direction = random.choice([-1, 1])  # Nahoře/dole nebo vlevo/vpravo od středu
        
        if start_edge == 0:  # Start nahoře
            # X pozice: střed + offset
            x = SCREEN_WIDTH // 2 + offset_direction * offset_percent * SCREEN_WIDTH // 2
            y = SCREEN_HEIGHT + margin
            # Cíl: dole (opačná strana)
            target_x = SCREEN_WIDTH // 2 - offset_direction * offset_percent * SCREEN_WIDTH // 2
            target_y = -margin
        elif start_edge == 1:  # Start vpravo
            x = SCREEN_WIDTH + margin
            y = SCREEN_HEIGHT // 2 + offset_direction * offset_percent * SCREEN_HEIGHT // 2
            # Cíl: vlevo
            target_x = -margin
            target_y = SCREEN_HEIGHT // 2 - offset_direction * offset_percent * SCREEN_HEIGHT // 2
        elif start_edge == 2:  # Start dole
            x = SCREEN_WIDTH // 2 + offset_direction * offset_percent * SCREEN_WIDTH // 2
            y = -margin
            # Cíl: nahoře
            target_x = SCREEN_WIDTH // 2 - offset_direction * offset_percent * SCREEN_WIDTH // 2
            target_y = SCREEN_HEIGHT + margin
        else:  # Start vlevo
            x = -margin
            y = SCREEN_HEIGHT // 2 + offset_direction * offset_percent * SCREEN_HEIGHT // 2
            # Cíl: vpravo
            target_x = SCREEN_WIDTH + margin
            target_y = SCREEN_HEIGHT // 2 - offset_direction * offset_percent * SCREEN_HEIGHT // 2
        
        # Vytvoř UFO
        enemy = EnemyClass(x, y, target_x=target_x, target_y=target_y)
        self.add_enemy(enemy)
    
    def activate_shockwave(self):
        """Aktivuje shockwave vlnu (pouze v noci a pokud má hráč náboje)"""
        if not self.is_day and self.player.shockwave_charges > 0 and not self.shockwave_active:
            self.shockwave_active = True
            self.shockwave_timer = 0
            self.shockwave_radius_current = 0
            self.shockwave_hit_enemies.clear()  # Reset zasažených nepřátel
            self.player.shockwave_charges -= 1
    
    def get_droppable_bonuses(self):
        """Bonusy, které teď může UFO vypustit.

        Trvalé bonusy padají jen jednou (dokud je hráč neztratí).
        Předměty na jedno použití (návnada, brzda) mohou padnout znovu,
        jakmile je hráč nemá v zásobě.
        """
        bonuses = []
        permanent = [
            ("extra_zivot", BonusExtraZivot),
            ("miny", BonusMiny),
            ("shockwave", BonusShockwave),
            ("kanon", BonusKanon),
            ("navadene_miny", BonusNavadeneMiny),
            ("prurazny_laser", BonusPruraznyLaser),
            ("extra_baterie", BonusExtraBaterie),
        ]
        for bonus_type, BonusClass in permanent:
            if bonus_type not in self.collected_bonus_types:
                bonuses.append((bonus_type, BonusClass))

        if self.decoy_count == 0:
            bonuses.append(("navnada", BonusNavnada))
        if self.buddy_count == 0:
            bonuses.append(("buddy", BonusBuddy))
        if self.time_brake_count == 0:
            bonuses.append(("casova_brzda", BonusCasovaBrzda))
        return bonuses

    def has_all_bonuses(self):
        """Zkontroluj, jestli má hráč všechny bonusy (pak UFO nelétá)"""
        return not self.get_droppable_bonuses()

    def spawn_bonus_from_enemy(self, enemy):
        """Vytvoř náhodný bonus pokud nepřítel má DROPS_BONUS"""
        if getattr(enemy, 'DROPS_BONUS', False):
            available_bonuses = self.get_droppable_bonuses()

            # Náhodně vyber bonus
            if available_bonuses:
                bonus_type, BonusClass = random.choice(available_bonuses)
                bonus = BonusClass(enemy.center_x, enemy.center_y)
                self.bonus_list.append(bonus)
                print(f"🎁 UFO zničeno! Bonus '{bonus_type}' vytvořen na ({enemy.center_x:.0f}, {enemy.center_y:.0f})")
    
    def use_extra_life(self):
        """Použij extra život - respawn uprostřed s menší světelnou bombou"""
        self.extra_lives -= 1
        print(f"💔 Ztracen extra život! Zbývá: {self.extra_lives}")
        
        # Přesuň hráče doprostřed obrazovky
        self.player.center_x = SCREEN_WIDTH // 2
        self.player.center_y = SCREEN_HEIGHT // 2
        
        # Aktivuj respawn bombu (menší světelná bomba - půlka obrazovky)
        self.respawn_bomb_active = True
        self.respawn_bomb_timer = 0
        self.respawn_bomb_radius_current = 0
        
        # Resetuj VŠECHNY bonusy - hráč musí znovu sbírat vše
        self.collected_bonus_types.clear()
        self.current_max_mines = MAX_MINES
        self.current_shockwave_radius = SHOCKWAVE_RADIUS
        self.has_second_cannon = False  # Reset druhého děla
        self.has_guided_mines = False  # Reset naváděných min
        self.light_bomb_count = 0  # Bez bomby - nabíjí se znovu od nuly
        self.light_bomb_charge = 0.0
        self.decoy_count = 0  # Bez předmětů z UFO
        self.buddy_count = 0  # (aktivní buddy dobojuje)
        self.time_brake_count = 0
        self.has_pierce_laser = False
        self._reset_battery_bonus()
        self.ensure_item_selection()

        print("🔄 RESPAWN! Všechny bonusy ztraceny - musíš znovu sbírat.")

    def _reset_battery_bonus(self):
        """Bez bonusu Extra baterie - kapacita zpět na základ, přebytek vln propadne"""
        self.player.max_shockwave_charges = SHOCKWAVE_MAX_CHARGES
        self.player.shockwave_charges = min(self.player.shockwave_charges, SHOCKWAVE_MAX_CHARGES)

    def _load_voice(self, path):
        """Načti hlasovou hlášku, nebo None (soubor chybí / hlas vypnutý)"""
        if VOICE_VOLUME <= 0:
            return None
        if not os.path.exists(path):
            print(f"VAROVÁNÍ: Hlas {path} nenalezen (vytvoř: uv run python generuj_hlasy.py)")
            return None
        return arcade.load_sound(path)

    def play_voice(self, name):
        """Přehraj hlášku a po dobu jejího trvání ztlum hudbu (ducking)"""
        sound = self.voices.get(name)
        if sound is None:
            return
        arcade.play_sound(sound, volume=VOICE_VOLUME)
        self.voice_duck_timer = max(self.voice_duck_timer, sound.get_length())
        self._apply_music_volume()

    def _music_target_volume(self):
        return MUSIC_DUCK_VOLUME if self.voice_duck_timer > 0 else MUSIC_VOLUME

    def _apply_music_volume(self):
        if self.current_music_player:
            self.current_music_player.volume = self._music_target_volume()

    def update_light_bomb_charge(self, delta_time):
        """Dobíjí světelnou bombu, dokud jich hráč nemá maximum"""
        self.light_bomb_ready_flash = max(0.0, self.light_bomb_ready_flash - delta_time)
        if self.light_bomb_count >= LIGHT_BOMB_MAX_COUNT:
            self.light_bomb_charge = 0.0
            return
        self.light_bomb_charge += delta_time
        if self.light_bomb_charge >= LIGHT_BOMB_RECHARGE_TIME:
            self.light_bomb_charge = 0.0
            self.light_bomb_count += 1
            self.collected_bonus_types.add("bomba")
            self.light_bomb_ready_flash = 1.5
            self.ensure_item_selection()
            self.play_voice("lightbomb_ready")
            print("💣 Světelná bomba nabita!")

    def activate_light_bomb(self):
        """Aktivuje světelnou atomovou bombu (zničí všechny nepřátele)

        Returns:
            True pokud se bomba použila
        """
        if self.light_bomb_count > 0 and not self.light_bomb_active:
            self.light_bomb_active = True
            self.light_bomb_timer = 0
            self.light_bomb_radius_current = 0
            self.light_bomb_count -= 1
            self.play_voice("lightbomb_emit")
            print("💥 SVĚTELNÁ ATOMOVÁ BOMBA AKTIVOVÁNA!")
            self.ensure_item_selection()
            return True
        return False

    def activate_time_brake(self):
        """Časová brzda - zpomalí nepřátele (nejde použít, dokud jedna běží)"""
        if self.time_brake_count > 0 and self.time_brake_timer <= 0:
            self.time_brake_count -= 1
            self.time_brake_timer = TIME_BRAKE_DURATION
            print(f"⏳ ČASOVÁ BRZDA na {TIME_BRAKE_DURATION}s!")
            return True
        return False

    def activate_decoy(self):
        """Světelná návnada - hologram LightBota na místě kurzoru (= hráče)"""
        # Návnada a buddy naráz nejdou - nebylo by jasné, po kom nepřátelé jdou
        if self.decoy_count > 0 and len(self.decoy_list) == 0 and self.active_buddy() is None:
            self.decoy_count -= 1
            # Dělo hologramu vypadá stejně jako to hráčovo v tuto chvíli (v noci zatažené)
            cannon_length = self.current_cannon_length()
            decoy = Decoy(
                self.player.center_x, self.player.center_y,
                ROBOT_RADIUS, PERIMETER_RADIUS,
                self.cannon_angle, cannon_length, self.has_second_cannon,
                DECOY_DURATION
            )
            self.decoy_list.append(decoy)
            BaseEnemy.DECOY = decoy
            print(f"🟣 SVĚTELNÁ NÁVNADA na {DECOY_DURATION}s!")
            return True
        return False

    def activate_buddy(self):
        """Buddy - AI parťák se portne naproti hráči a na BUDDY_DURATION s bojuje"""
        if self.buddy_count <= 0 or len(self.buddy_list) > 0 or len(self.decoy_list) > 0:
            return False
        x, y = Buddy.find_spawn(self.player.center_x, self.player.center_y, self.enemy_list)
        self.buddy_count -= 1
        buddy = Buddy(x, y)
        self.buddy_list.append(buddy)
        BaseEnemy.DECOY = buddy
        print(f"🤖 BUDDY na {BUDDY_DURATION:g}s na ({x:.0f}, {y:.0f})")
        return True

    def apply_test_items(self):
        """TEST: naplň zásobu předmětů podle sekce 'test' v game_config.yaml"""
        if not TEST_START_ITEMS:
            return
        self.decoy_count = int(TEST_START_ITEMS.get('navnada', 0) or 0)
        self.time_brake_count = int(TEST_START_ITEMS.get('casova_brzda', 0) or 0)
        self.buddy_count = int(TEST_START_ITEMS.get('buddy', 0) or 0)
        self.has_pierce_laser = bool(TEST_START_ITEMS.get('prurazny_laser', False))
        if self.has_pierce_laser:
            self.collected_bonus_types.add("prurazny_laser")
        if TEST_START_ITEMS.get('bomba'):
            self.light_bomb_count = int(TEST_START_ITEMS['bomba'])
            self.collected_bonus_types.add("bomba")
        # Nepřátelé od startu (např. "pancernik: 1")
        for enemy_type in ENEMY_TYPES:
            for _ in range(int(TEST_START_ITEMS.get(enemy_type, 0) or 0)):
                self.spawn_enemy(enemy_type)
        print(f"🧪 TEST předměty: návnada={self.decoy_count}, buddy={self.buddy_count}, brzda={self.time_brake_count}, "
              f"průrazný laser={self.has_pierce_laser}, bomba={self.light_bomb_count}")

    # ------------------------------------------------------------------
    # Výběr předmětů (kolečko myši)
    # ------------------------------------------------------------------
    def item_count(self, key):
        """Kolik kusů daného předmětu má hráč v zásobě"""
        if key == "navnada":
            return self.decoy_count
        if key == "buddy":
            return self.buddy_count
        if key == "casova_brzda":
            return self.time_brake_count
        if key == "bomba":
            return self.light_bomb_count
        return 0

    def available_items(self):
        """Předměty v zásobě, v pořadí rotace"""
        return [key for key in ITEM_ORDER if self.item_count(key) > 0]

    def ensure_item_selection(self):
        """Pokud vybraný předmět došel (nebo není vybraný žádný), vyber první dostupný"""
        available = self.available_items()
        if self.selected_item not in available:
            self.selected_item = available[0] if available else None

    def cycle_item(self, direction):
        """Přepni předmět: -1 = nahoru (předchozí), +1 = dolů (další)"""
        available = self.available_items()
        self.ensure_item_selection()
        if len(available) < 2:
            return
        index = available.index(self.selected_item)
        self.selected_item = available[(index + direction) % len(available)]
        self.item_scroll_dir = direction
        self.item_scroll_timer = 0.2

    def use_selected_item(self):
        """Použij předmět vybraný kolečkem"""
        self.ensure_item_selection()
        key = self.selected_item
        if key is None:
            return
        if key == "navnada":
            used = self.activate_decoy()
        elif key == "buddy":
            used = self.activate_buddy()
        elif key == "casova_brzda":
            used = self.activate_time_brake()
        else:
            used = self.activate_light_bomb()
        if used:
            # Bomba a buddy mají vlastní hlášku
            voice = {"bomba": None, "buddy": "buddy_deployed"}.get(key, "bonus_activated")
            if voice:
                self.play_voice(voice)
            self.item_use_key = key
            self.item_use_timer = 0.4
            self.item_scroll_timer = 0.0
        self.ensure_item_selection()
    
    def restart_game(self):
        """Restart hry"""
        self.player.center_x = SCREEN_WIDTH // 2
        self.player.center_y = SCREEN_HEIGHT // 2
        self.player.game_over = False
        self.player.explode_timer = 0
        self.stop_cannon_rotation()
        self._reset_debug_stats()
        self.player.max_shockwave_charges = SHOCKWAVE_MAX_CHARGES  # Bez Extra baterie
        self.player.shockwave_charges = SHOCKWAVE_MAX_CHARGES
        
        # Reset světelné atomové bomby
        self.light_bomb_count = 1 if LIGHT_BOMB_STARTING else 0
        self.light_bomb_active = False
        self.light_bomb_timer = 0
        self.light_bomb_charge = 0.0
        self.light_bomb_ready_flash = 0.0

        # Reset respawn bomby
        self.respawn_bomb_active = False
        self.respawn_bomb_timer = 0
        
        self.score = 0
        
        self.mine_list.clear()
        self.enemy_list.clear()
        self.bonus_list.clear()
        self.collected_bonus_types.clear()  # Reset sebraných bonusů
        if LIGHT_BOMB_STARTING:
            self.collected_bonus_types.add("bomba")  # Má bombu od začátku
        self.current_max_mines = MAX_MINES  # Reset max min
        self.current_shockwave_radius = SHOCKWAVE_RADIUS  # Reset shockwave radius
        self.extra_lives = 0  # Reset extra životů
        self.has_second_cannon = False  # Reset druhého děla
        self.has_guided_mines = False  # Reset naváděných min

        # Reset předmětů z UFO a jejich efektů
        self.decoy_count = 0
        self.buddy_count = 0
        self.time_brake_count = 0
        self.has_pierce_laser = False
        self.laser_pierce = False
        self.time_brake_timer = 0.0
        self.decoy_list.clear()
        self.buddy_list.clear()
        BaseEnemy.TIME_SCALE = 1.0
        BaseEnemy.DECOY = None
        self.item_scroll_timer = 0.0
        self.item_use_timer = 0.0
        self.selected_item = None
        self.paused = False  # Pauza (klávesa P)
        self.apply_test_items()
        self.ensure_item_selection()  # Startovní bomba / testovací předměty

        # Reset spawn timerů pro každého nepřítele
        for enemy_type in ENEMY_TYPES.keys():
            # Timer vždy začíná na 0 - první spawn nastane hned jakmile game_time >= start_time
            self.enemy_spawn_timers[enemy_type] = 0
        
        # Reset herního času
        self.game_time = 0
        
        # Reset wave systému
        for wave in self.waves:
            wave['last_trigger'] = -999
            wave['held_since'] = None
        self.last_held_release = -999.0
        self.pressure = {"free": PRESSURE_SECTORS, "near": 0, "near_big": 0}
        
        self.laser_active = False
        self.laser_charge_time = LASER_RECHARGE_TIME if START_WITH_DAY else 0
        
        self.is_day = START_WITH_DAY
        if self.is_day:
            self.day_night_timer = DAY_LENGTH
        else:
            self.day_night_timer = NIGHT_LENGTH
        
        # Reset animace děla
        self.cannon_fade_timer = 0.0 if START_WITH_DAY else self.cannon_fade_time
        
        # Aktualizuj barvu hráče
        # (bez přechodu - nová hra začne rovnou dnem/nocí)
        self.night_amount = 0.0 if self.is_day else 1.0
        self.player.update_color(self.is_day, DAY_ROBOT_COLOR, NIGHT_ROBOT_COLOR)

        # Nová hra - znovu se zeptej na jméno (bez restartu programu)
        self._ask_player_name()

    def on_mouse_motion(self, x, y, dx, dy):
        """Pohyb myši"""
        if self.name_entry.active:
            return

        # V menu aktualizuj výběr podle pozice myši
        if self.menu.visible:
            self.menu.select_by_mouse(x, y)
            return
        
        if not self.player.game_over and not self.respawn_bomb_active and not self.paused:
            if self.mouse_exclusive:
                # Snížená citlivost - robot se posune o zlomek pohybu myši
                s = self.mouse_sensitivity()
                self.player.center_x = min(max(self.player.center_x + dx * s, 0), SCREEN_WIDTH)
                self.player.center_y = min(max(self.player.center_y + dy * s, 0), SCREEN_HEIGHT)
            else:
                self.player.center_x = x
                self.player.center_y = y
    
    def init_waves(self):
        """Inicializuj wave systém z konfigurace"""
        for wave_config in WAVES_CONFIG:
            wave = {
                'name': wave_config['name'],
                'trigger_time': wave_config['trigger_time'],
                'repeat_interval': wave_config.get('repeat_interval', 0),
                'last_trigger': -999,  # Čas posledního spuštění
                'enemies': wave_config['enemies'],
                'hold': wave_config.get('hold', False),  # Velká vlna - pod tlakem počká
                'held_since': None,  # Od kdy čeká (None = nečeká)
            }
            self.waves.append(wave)
        
        if self.waves:
            print(f"Načteno {len(self.waves)} vln nepřátel")
    
    def wave_pressure(self) -> int:
        """Tlak kolem robota: zavřené směry + velcí nepřátelé blízko (ti mají větší váhu)"""
        p = self.pressure
        return (PRESSURE_SECTORS - p['free']) + p['near_big'] * WAVE_HOLD_BIG_WEIGHT

    def update_waves(self, delta_time):
        """Aktualizuj wave systém - kontrola časů a spouštění vln"""
        pressure_high = self.wave_pressure() >= WAVE_HOLD_PRESSURE
        for wave in self.waves:
            # První spuštění (last_trigger < 0 znamená, že vlna ještě nebyla spuštěna)
            first = wave['last_trigger'] < 0
            if first:
                due = self.game_time >= wave['trigger_time']
            else:
                due = (wave['repeat_interval'] > 0
                       and self.game_time - wave['last_trigger'] >= wave['repeat_interval'])
            if not due or self._hold_wave(wave, first, pressure_high):
                continue
            if first:
                print(f"🌊 Spouštím vlnu '{wave['name']}' (game_time={self.game_time:.2f}, trigger_time={wave['trigger_time']})")
            else:
                print(f"🔄 Opakuji vlnu '{wave['name']}' (game_time={self.game_time:.2f}, "
                      f"time_since_last={self.game_time - wave['last_trigger']:.2f})")
            self.spawn_wave(wave)
            # Od skutečného spuštění - pozdržená vlna posune i svá další opakování
            wave['last_trigger'] = self.game_time

    def _hold_wave(self, wave, first, pressure_high) -> bool:
        """Má velká vlna ještě počkat? Čeká pod tlakem, nejdéle WAVE_HOLD_MAX sekund.

        Pozdržené vlny se pouští s rozestupem WAVE_HOLD_RELEASE_GAP, aby po uvolnění
        tlaku nespadly všechny najednou. Úvodní vlny (trigger_time 0) nečekají nikdy.
        """
        if not wave['hold'] or (first and wave['trigger_time'] == 0):
            return False
        if wave['held_since'] is None:
            if not pressure_high:
                return False
            wave['held_since'] = self.game_time
            print(f"DEBUG: Pozdržuji vlnu '{wave['name']}' (tlak {self.wave_pressure()}, "
                  f"volné směry {self.pressure['free']}, velcí blízko {self.pressure['near_big']})")
            return True
        held_for = self.game_time - wave['held_since']
        gap_ok = self.game_time - self.last_held_release >= WAVE_HOLD_RELEASE_GAP
        if not gap_ok or (pressure_high and held_for < WAVE_HOLD_MAX):
            return True
        print(f"DEBUG: Pouštím pozdrženou vlnu '{wave['name']}' po {held_for:.1f}s "
              f"(tlak {self.wave_pressure()}{', vypršel limit' if pressure_high else ''})")
        wave['held_since'] = None
        self.last_held_release = self.game_time
        return False
    
    def spawn_wave(self, wave):
        """Spusť vlnu - spawn všech nepřátel z vlny"""
        print(f"🌊 WAVE: {wave['name']}")
        
        for enemy_config in wave['enemies']:
            enemy_type = enemy_config['type']
            # Škálování počtu nepřátel podle obtížnosti, zaokrouhleno nahoru (min 1)
            base_count = enemy_config['count']
            count = max(1, math.ceil(base_count * self.difficulty_scale))
            pattern = enemy_config['spawn_pattern']
            first_new = len(self.enemy_list)
            
            # Spawn podle pattern
            if pattern == "circle":
                self.spawn_wave_circle(enemy_type, count)
            elif pattern == "left":
                self.spawn_wave_left(enemy_type, count)
            elif pattern == "right":
                self.spawn_wave_right(enemy_type, count)
            elif pattern == "top":
                self.spawn_wave_top(enemy_type, count)
            elif pattern == "bottom":
                self.spawn_wave_bottom(enemy_type, count)
            elif pattern == "corners":
                self.spawn_wave_corners(enemy_type, count)
            elif pattern == "corners_charge":
                self.spawn_wave_corners(enemy_type, count, charge_through_center=True)

            # Formace (hvězdy) po průletu odletí - jinak se vlny hromadí donekonečna
            passes = enemy_config.get('passes', WAVE_FORMATION_PASSES)
            if pattern in FORMATION_PATTERNS and passes > 0:
                for enemy in list(self.enemy_list)[first_new:]:
                    if enemy.MOVEMENT_TYPE in FORMATION_MOVEMENT_TYPES:
                        enemy.mark_as_formation(passes)
    
    def spawn_wave_circle(self, enemy_type, count):
        """Spawn nepřátel v kruhu kolem obrazovky"""
        EnemyClass = ENEMY_TYPES[enemy_type]
        center_x = SCREEN_WIDTH // 2
        center_y = SCREEN_HEIGHT // 2
        
        for i in range(count):
            # Rozděl kruhem rovnoměrně
            angle = (360 / count) * i
            angle_rad = math.radians(angle)
            
            # Vyber vzdálenost od středu (na okraji obrazovky)
            # Použij větší z rozměrů + margin
            distance = max(SCREEN_WIDTH, SCREEN_HEIGHT) // 2 + 50
            
            x = center_x + distance * math.cos(angle_rad)
            y = center_y + distance * math.sin(angle_rad)
            
            # Vytvoř nepřítele směřujícího ke středu
            if EnemyClass.MOVEMENT_TYPE == "direct":
                enemy = EnemyClass(x, y, side_direction=None, target_x=center_x, target_y=center_y)
            else:
                enemy = EnemyClass(x, y, side_direction=None)
            
            # Nastavení pro torpédo
            if enemy.MOVEMENT_TYPE == "seeking":
                enemy.mine_list = self.mine_list
                enemy.player = self.player
            
            # Nastavení pro Prudic (player_seeking)
            if enemy.MOVEMENT_TYPE == "player_seeking":
                enemy.player = self.player
            
            # Pro krab/sideway nastav směr směrem ke středu
            if enemy.MOVEMENT_TYPE == "sideway":
                dx = center_x - x
                dy = center_y - y
                angle_to_center = math.degrees(math.atan2(dy, dx))
                
                crab_angle = enemy.angle
                movement_left = abs(crab_angle + (-90))
                movement_right = abs(crab_angle + 90)
                
                angle_to_center_norm = angle_to_center % 360
                if angle_to_center_norm < 0:
                    angle_to_center_norm += 360
                
                movement_left_norm = movement_left % 360
                movement_right_norm = movement_right % 360
                
                diff_left = min(abs(movement_left_norm - angle_to_center_norm), 
                               360 - abs(movement_left_norm - angle_to_center_norm))
                diff_right = min(abs(movement_right_norm - angle_to_center_norm), 
                                360 - abs(movement_right_norm - angle_to_center_norm))
                
                if diff_left < diff_right:
                    enemy.side_direction = -1
                else:
                    enemy.side_direction = 1
                
                if enemy.side_direction == -1:
                    movement_angle_degrees = enemy.angle + (-90)
                else:
                    movement_angle_degrees = enemy.angle + 90
                movement_angle_rad = math.radians(abs(movement_angle_degrees))
                enemy.change_x = math.cos(movement_angle_rad) * enemy.SPEED
                enemy.change_y = math.sin(movement_angle_rad) * enemy.SPEED
            
            self.add_enemy(enemy)
    
    def spawn_wave_left(self, enemy_type, count):
        """Spawn nepřátel na levé straně směřujících doprava"""
        EnemyClass = ENEMY_TYPES[enemy_type]
        margin = EnemyClass.RADIUS + 30
        
        # Cíl napravo
        target_x = SCREEN_WIDTH + 100
        
        for i in range(count):
            # Rozděl rovnoměrně po levé straně
            y = (SCREEN_HEIGHT / (count + 1)) * (i + 1)
            x = -margin
            
            target_y = y  # Stejná výška
            
            # Vytvoř nepřítele
            if EnemyClass.MOVEMENT_TYPE == "direct":
                enemy = EnemyClass(x, y, side_direction=None, target_x=target_x, target_y=target_y)
            else:
                enemy = EnemyClass(x, y, side_direction=None)
                # Pro sideway nastav směr doprava
                enemy.change_x = enemy.SPEED
                enemy.change_y = 0
            
            # Nastavení pro torpédo
            if enemy.MOVEMENT_TYPE == "seeking":
                enemy.mine_list = self.mine_list
                enemy.player = self.player
            
            # Nastavení pro Prudic (player_seeking)
            if enemy.MOVEMENT_TYPE == "player_seeking":
                enemy.player = self.player
            
            self.add_enemy(enemy)
    
    def spawn_wave_right(self, enemy_type, count):
        """Spawn nepřátel na pravé straně směřujících doleva"""
        EnemyClass = ENEMY_TYPES[enemy_type]
        margin = EnemyClass.RADIUS + 30
        
        # Cíl nalevo
        target_x = -100
        
        for i in range(count):
            # Rozděl rovnoměrně po pravé straně
            y = (SCREEN_HEIGHT / (count + 1)) * (i + 1)
            x = SCREEN_WIDTH + margin
            
            target_y = y  # Stejná výška
            
            # Vytvoř nepřítele
            if EnemyClass.MOVEMENT_TYPE == "direct":
                enemy = EnemyClass(x, y, side_direction=None, target_x=target_x, target_y=target_y)
            else:
                enemy = EnemyClass(x, y, side_direction=None)
                # Pro sideway nastav směr doleva
                enemy.change_x = -enemy.SPEED
                enemy.change_y = 0
            
            # Nastavení pro torpédo
            if enemy.MOVEMENT_TYPE == "seeking":
                enemy.mine_list = self.mine_list
                enemy.player = self.player
            
            # Nastavení pro Prudic (player_seeking)
            if enemy.MOVEMENT_TYPE == "player_seeking":
                enemy.player = self.player
            
            self.add_enemy(enemy)
    
    def spawn_wave_top(self, enemy_type, count):
        """Spawn nepřátel nahoře směřujících dolů"""
        EnemyClass = ENEMY_TYPES[enemy_type]
        margin = EnemyClass.RADIUS + 30
        
        # Cíl dole
        target_y = -100
        
        for i in range(count):
            # Rozděl rovnoměrně po horní straně
            x = (SCREEN_WIDTH / (count + 1)) * (i + 1)
            y = SCREEN_HEIGHT + margin
            
            target_x = x  # Stejná X pozice
            
            # Vytvoř nepřítele
            if EnemyClass.MOVEMENT_TYPE == "direct":
                enemy = EnemyClass(x, y, side_direction=None, target_x=target_x, target_y=target_y)
            else:
                enemy = EnemyClass(x, y, side_direction=None)
                # Pro sideway nastav směr dolů
                enemy.change_x = 0
                enemy.change_y = -enemy.SPEED
            
            # Nastavení pro torpédo
            if enemy.MOVEMENT_TYPE == "seeking":
                enemy.mine_list = self.mine_list
                enemy.player = self.player
            
            # Nastavení pro Prudic (player_seeking)
            if enemy.MOVEMENT_TYPE == "player_seeking":
                enemy.player = self.player
            
            self.add_enemy(enemy)
    
    def spawn_wave_bottom(self, enemy_type, count):
        """Spawn nepřátel dole směřujících nahoru"""
        EnemyClass = ENEMY_TYPES[enemy_type]
        margin = EnemyClass.RADIUS + 30
        
        # Cíl nahoře
        target_y = SCREEN_HEIGHT + 100
        
        for i in range(count):
            # Rozděl rovnoměrně po dolní straně
            x = (SCREEN_WIDTH / (count + 1)) * (i + 1)
            y = -margin
            
            target_x = x  # Stejná X pozice
            
            # Vytvoř nepřítele
            if EnemyClass.MOVEMENT_TYPE == "direct":
                enemy = EnemyClass(x, y, side_direction=None, target_x=target_x, target_y=target_y)
            else:
                enemy = EnemyClass(x, y, side_direction=None)
                # Pro sideway nastav směr nahoru
                enemy.change_x = 0
                enemy.change_y = enemy.SPEED
            
            # Nastavení pro torpédo
            if enemy.MOVEMENT_TYPE == "seeking":
                enemy.mine_list = self.mine_list
                enemy.player = self.player
            
            # Nastavení pro Prudic (player_seeking)
            if enemy.MOVEMENT_TYPE == "player_seeking":
                enemy.player = self.player
            
            self.add_enemy(enemy)
    
    def spawn_wave_corners(self, enemy_type, count, charge_through_center=False):
        """Spawn nepřátel v rozích obrazovky.

        charge_through_center: Beran hned míří přes střed do protějšího rohu
        (bod zrcadlený přes střed obrazovky) a po zamíření vyrazí.
        """
        EnemyClass = ENEMY_TYPES[enemy_type]
        margin = EnemyClass.RADIUS + MAX_SPAWN_MARGIN
        
        # Definuj 4 rohy
        corners = [
            (margin, margin),  # Levý horní
            (SCREEN_WIDTH - margin, margin),  # Pravý horní
            (margin, SCREEN_HEIGHT - margin),  # Levý dolní
            (SCREEN_WIDTH - margin, SCREEN_HEIGHT - margin),  # Pravý dolní
        ]
        
        # Rozděl count rovnoměrně mezi rohy
        base_count_per_corner = count // 4
        remainder = count % 4
        
        # Spawn nepřátel
        for corner_idx in range(4):
            # Počet nepřátel v tomto rohu
            corner_count = base_count_per_corner
            if corner_idx < remainder:
                corner_count += 1
            
            corner_x, corner_y = corners[corner_idx]
            
            # Spawn nepřátel v tomto rohu
            for i in range(corner_count):
                # Pro více nepřátel v rohu, rozmísti je trochu od sebe
                if corner_count > 1:
                    # Rozmísti v malém kruhu kolem rohu
                    angle_offset = (360 / corner_count) * i
                    angle_rad = math.radians(angle_offset)
                    offset_distance = EnemyClass.RADIUS * 2
                    offset_x = offset_distance * math.cos(angle_rad)
                    offset_y = offset_distance * math.sin(angle_rad)
                else:
                    offset_x = 0
                    offset_y = 0
                
                x = corner_x + offset_x
                y = corner_y + offset_y
                
                # Vytvoř nepřítele
                enemy = EnemyClass(x, y, side_direction=None)
                
                # Nastavení pro torpédo
                if enemy.MOVEMENT_TYPE == "seeking":
                    enemy.mine_list = self.mine_list
                    enemy.player = self.player
                
                # Nastavení pro Prudic (player_seeking)
                if enemy.MOVEMENT_TYPE == "player_seeking":
                    enemy.player = self.player

                if charge_through_center:
                    if hasattr(enemy, "start_charge_to"):
                        enemy.start_charge_to(SCREEN_WIDTH - x, SCREEN_HEIGHT - y)
                    else:
                        print(f"VAROVÁNÍ: {enemy_type} neumí corners_charge - spawnuje se jako corners")
                
                self.add_enemy(enemy)
    
    def play_song_at_index(self, index: int):
        """Přehraj píseň na daném indexu"""
        if not self.music_files:
            return
        
        # Zastav předchozí píseň, pokud hraje
        if self.current_music_player:
            self.current_music_player.delete()
            self.current_music_player = None
        
        # Nastav index (s wrap around)
        self.current_music_index = index % len(self.music_files)
        
        # Načti píseň
        current_file = self.music_files[self.current_music_index]
        
        # Extrahuj název (bez .mp3)
        self.current_song_name = os.path.basename(current_file).replace('.mp3', '')
        
        # Reset timeru pro zobrazení názvu
        self.song_name_display_timer = self.song_name_display_duration
        
        # Přehraj píseň pomocí Arcade
        music_sound = arcade.load_sound(current_file, streaming=True)
        self.current_music_player = music_sound.play(volume=self._music_target_volume())
        
        print(f"♪ Přehrávám: {self.current_song_name}")
    
    def play_next_song(self):
        """Přehraj další píseň v seznamu (cyklicky) - klávesa W"""
        if not self.music_files:
            return
        next_index = (self.current_music_index + 1) % len(self.music_files)
        self.play_song_at_index(next_index)
    
    def play_previous_song(self):
        """Přehraj předchozí píseň v seznamu (cyklicky) - dvojité E"""
        if not self.music_files:
            return
        prev_index = (self.current_music_index - 1) % len(self.music_files)
        self.play_song_at_index(prev_index)
    
    def restart_current_song(self):
        """Restartuj aktuální píseň od začátku - klávesa E"""
        if not self.music_files:
            return
        self.play_song_at_index(self.current_music_index)
    
    def update_music(self, delta_time):
        """Aktualizuj hudbu - kontrola konce písně a návrat hlasitosti po hlášce"""
        if self.voice_duck_timer > 0:
            self.voice_duck_timer -= delta_time
            if self.voice_duck_timer <= 0:
                self._apply_music_volume()
        # Kontrola, zda píseň skončila
        if self.current_music_player:
            # get_stream_position() vrací pozici přehrávání
            # Pokud je None nebo player už neexistuje, píseň skončila
            if not self.current_music_player.playing:
                # Píseň skončila, přehraj další
                self.play_next_song()
        elif self.music_files:
            # Žádný player, ale máme soubory -> spusť první
            self.play_next_song()
        
        # Aktualizuj timer pro zobrazení názvu
        if self.song_name_display_timer > 0:
            self.song_name_display_timer -= delta_time
    
    def can_fire_laser(self):
        """Zkontroluj, zda lze střílet"""
        return self.is_day and self.laser_charge_time >= LASER_RECHARGE_TIME
    
    def on_mouse_press(self, x, y, button, modifiers):
        """Kliknutí myši"""
        if self.name_entry.active:
            return

        # V menu - kliknutí aktivuje vybranou položku
        if self.menu.visible:
            # Otevřená informační stránka - kliknutí vrátí do menu
            if self.menu.active_page is not None:
                self.menu.close_page()
                return
            if button == arcade.MOUSE_BUTTON_LEFT:
                # Nejdřív aktualizuj výběr podle pozice
                if self.menu.select_by_mouse(x, y):
                    result = self.menu.activate_selected()
                    self._process_menu_action(result)
            return
        
        if self.player.game_over or self.paused:
            return
        
        if button == arcade.MOUSE_BUTTON_LEFT:
            # V noci aktivuj shockwave místo laseru
            if not self.is_day:
                self.activate_shockwave()
            else:
                # Ve dne střílej laserem
                if not self.can_fire_laser():
                    return
                
                self.laser_active = True
                self.laser_timer = LASER_DURATION
                self.laser_charge_time = 0
                self.debug_shot_count += 1
                # Průrazný laser (trvalý bonus) - výstřel projde více nepřáteli
                self.laser_pierce = self.has_pierce_laser
                self.update_laser_position()
        elif button == arcade.MOUSE_BUTTON_MIDDLE:
            # Stisk kolečka - použij vybraný předmět
            self.use_selected_item()
        elif button == arcade.MOUSE_BUTTON_RIGHT:
            if len(self.mine_list) < self.current_max_mines:
                if self.has_guided_mines:
                    # Naváděná mina
                    mine = GuidedMine(self.player.center_x, self.player.center_y, MINE_RADIUS, MINE_CORE_RADIUS)
                    mine.enemy_list = self.enemy_list  # Nastav reference na nepřátele
                else:
                    # Statická mina
                    mine = Mine(self.player.center_x, self.player.center_y, MINE_RADIUS, MINE_CORE_RADIUS)
                self.mine_list.append(mine)
    
    def on_mouse_scroll(self, x, y, scroll_x, scroll_y):
        """Kolečko myši - výběr předmětu (nahoru = předchozí, dolů = další)"""
        if self.name_entry.active or self.menu.visible or self.player.game_over or self.paused:
            return
        if scroll_y > 0:
            self.cycle_item(-1)
        elif scroll_y < 0:
            self.cycle_item(1)

    def on_key_press(self, key, modifiers):
        """Stisknutí klávesy"""
        # Zadávání jména - znaky chodí přes on_text, tady jen Enter a Backspace.
        # Ostatní klávesy (W, E, F1...) se ignorují, aby se při psaní nepřepínala hudba.
        if self.name_entry.active:
            if key in (arcade.key.ENTER, arcade.key.NUM_ENTER):
                self._confirm_player_name()
            elif key == arcade.key.BACKSPACE:
                self.name_entry.backspace()
            return

        # F1 - otevření/zavření menu
        if key == arcade.key.F1:
            self.menu.toggle()
            self.stop_cannon_rotation()
            # Zobraz/schovej kurzor myši podle stavu menu
            self.set_mouse_visible(self.menu.visible or self.paused)
            return
        
        # Ovládání hudby - funguje vždy (i v menu a game over)
        if key == arcade.key.W:
            # W = další písnička
            self.play_next_song()
            return
        elif key == arcade.key.E:
            # E = restart aktuální / EE = předchozí písnička
            current_time = time.time()
            if current_time - self.last_e_press_time < self.double_press_threshold:
                # Dvojité stisknutí - předchozí písnička
                self.play_previous_song()
                self.last_e_press_time = 0  # Reset pro další detekci
            else:
                # Jednoduché stisknutí - restart aktuální
                self.restart_current_song()
                self.last_e_press_time = current_time
            return
        
        # Pokud je menu otevřené, zpracuj klávesy pro menu
        if self.menu.visible:
            self._handle_menu_keys(key)
            return
        
        if self.player.game_over:
            return

        # P - pauza (zapnout / vypnout)
        if key == arcade.key.P:
            self.toggle_pause()
            return
        if self.paused:
            return

        if key == arcade.key.A or key == arcade.key.LEFT:
            self.rotate_left = True
        elif key == arcade.key.D or key == arcade.key.RIGHT:
            self.rotate_right = True
        elif key == arcade.key.Q or key == arcade.key.ENTER:
            # Použij předmět vybraný v bočním panelu (Q pro levou ruku, Enter pro pravou)
            self.use_selected_item()
    
    def _handle_menu_keys(self, key):
        """Zpracování kláves v menu"""
        # Otevřená informační stránka - ESC / Enter / Backspace vrátí do menu
        if self.menu.active_page is not None:
            if key in (arcade.key.ESCAPE, arcade.key.ENTER, arcade.key.BACKSPACE):
                self.menu.close_page()
            return

        # ESC - zavření menu
        if key == arcade.key.ESCAPE:
            self.menu.hide()
            self.set_mouse_visible(False)
            return
        
        # Šipky nahoru/dolů - navigace
        if key == arcade.key.UP:
            self.menu.move_selection(-1)
        elif key == arcade.key.DOWN:
            self.menu.move_selection(1)
        
        # Enter - aktivace vybrané položky
        elif key == arcade.key.ENTER:
            result = self.menu.activate_selected()
            self._process_menu_action(result)
        
        # Čísla 1-9 - přímý výběr položky
        elif arcade.key.KEY_1 <= key <= arcade.key.KEY_9:
            result = self.menu.select_by_number(key - arcade.key.KEY_1 + 1)
            self._process_menu_action(result)
    
    def _process_menu_action(self, result: Optional[str]):
        """Zpracování akce z menu"""
        if result is None:
            return
        
        # High score - při otevření stránky načti čerstvá online data
        if result == "page_High score":
            highscore.refresh_online()

        # Konec hry
        if result == "action_Konec hry":
            arcade.close_window()
        
        # Zde budou další akce podle potřeby
        # Pro submenu zatím jen debug výpis
        if result.startswith("submenu_"):
            submenu_name = result.replace("submenu_", "")
            print(f"📋 Submenu '{submenu_name}' - zatím neimplementováno")
        
        # Toggle obtížnosti
        if result == "toggle_Obtížnost":
            self.difficulty_name = self.menu.item_by_label("Obtížnost").value
            self.difficulty_scale = DIFFICULTY_SCALES.get(self.difficulty_name, 1.0)
            print(f"🎮 Obtížnost změněna na: {self.difficulty_name} (škála: {self.difficulty_scale})")
    
    def on_key_release(self, key, modifiers):
        """Uvolnění klávesy"""
        # Uvolnění otáčení se zpracuje vždy - i v menu a při game over. Jinak by se
        # klávesa puštěná v menu/při smrti "zasekla" a dělo se točilo samo dokola.
        if key == arcade.key.A or key == arcade.key.LEFT:
            self.rotate_left = False
        elif key == arcade.key.D or key == arcade.key.RIGHT:
            self.rotate_right = False

    def stop_cannon_rotation(self):
        """Zastav otáčení děla (puštění kláves se nemusí dostat do hry)"""
        self.rotate_left = False
        self.rotate_right = False

    def on_deactivate(self):
        """Okno ztratilo fokus (Alt+Tab...) - uvolnění klávesy už nepřijde"""
        self.stop_cannon_rotation()
        self.window_active = False
        if self.mouse_exclusive:
            self.set_exclusive_mouse(False)
            self.mouse_exclusive = False

    def on_activate(self):
        """Okno má zase fokus - myš se případně znovu zamkne v on_update"""
        self.window_active = True


def preload_enemy_textures():
    """Předem načti všechny textury nepřátel, aby se hra nezasekávala při spawnu"""
    print("Načítám textury nepřátel...")
    for enemy_type, EnemyClass in ENEMY_TYPES.items():
        print(f"  - {enemy_type}...")
        # Zavolej _load_cached_animations na třídě, aby se textury načetly do cache
        EnemyClass._load_cached_animations()
    print("Textury načteny!")


def main():
    # Předem načti textury
    preload_enemy_textures()
    
    game = Game()
    arcade.run()


if __name__ == "__main__":
    main()

