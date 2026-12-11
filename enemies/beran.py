"""
LightBot - Beran
Bloudí, pak se zastaví, zamíří (ukáže svítící dráhu >>>>) a vyrazí velkou
rychlostí skoro přes celou obrazovku. Pak zase bloudí.

Volba směru výpadu: zkusí se několik náhodných směrů a vybere se ten s nejlepším
skóre. Skóre = délka dráhy (v obrazovce, bez přetečení přes okraj) + bonus za to,
jak blízko dráha vede středu obrazovky + trochu náhody. S pravděpodobností
EDGE_CHARGE_CHANCE se naopak dá přednost dráze daleko od středu (podél okraje).
"""
import math
import random
from typing import List, Optional, Tuple

import arcade

from .base_enemy import BaseEnemy

WANDER, AIM, CHARGE = "wander", "aim", "charge"


class Beran(BaseEnemy):
    ENEMY_TYPE_NAME = "beran"
    GIF_PATH = None
    SPRITE_IMAGE_PATH = "pict/beran.png"  # Přepíše se z game_config.yaml
    MOVEMENT_TYPE = "ram"
    HAS_OVERLAY = True  # main.py kreslí draw_overlay() (dráhu výpadu)

    RADIUS = 22
    SCALE_MULTIPLIER = 2
    SPEED = 0.8                  # Bloudění, px za frame (při 60 FPS)
    TURN_SPEED = 80              # Stáčení při bloudění (stupně/s)
    WANDER_CHANGE_TIME = [1.5, 3.5]  # Jak často si při bloudění vybere nový směr (s)
    WANDER_TIME = [4.0, 8.0]     # Jak dlouho bloudí mezi výpady (s)
    AIM_TIME = 3.0               # Jak dlouho předem ukazuje dráhu výpadu (s)
    CHARGE_SPEED = 16            # Výpad, px za frame (při 60 FPS) = 960 px/s
    CHARGE_REACH = 0.95          # Jakou část volné dráhy (k okraji) projede
    CHARGE_MIN_LENGTH = 500      # Nejkratší přijatelná dráha výpadu (px)
    CENTER_WEIGHT = 1.0          # Váha "dráha vede přes střed" proti délce dráhy
    RANDOMNESS = 0.35            # Náhoda ve volbě směru (0 = vždy nejlepší)
    EDGE_CHARGE_CHANCE = 0.15    # Šance, že výpad schválně povede podél okraje
    CANDIDATES = 36              # Kolik náhodných směrů se zkusí
    MAX_HEALTH = 2

    PATH_COLOR = (255, 150, 40)  # Barva svítící dráhy
    CHEVRON_SPACING = 34         # Rozestup šipek > (px)
    CHEVRON_SIZE = 11            # Velikost šipky (px)

    _animation_cache: Optional[List[arcade.Texture]] = None
    _base_texture_size: Optional[int] = None

    @classmethod
    def apply_config(cls, cfg: dict):
        """Parametry specifické pro Berana (společné načte main.py)"""
        for key, attr in (('turn_speed', 'TURN_SPEED'), ('wander_time', 'WANDER_TIME'),
                          ('aim_time', 'AIM_TIME'), ('charge_speed', 'CHARGE_SPEED'),
                          ('charge_reach', 'CHARGE_REACH'),
                          ('charge_min_length', 'CHARGE_MIN_LENGTH'),
                          ('center_weight', 'CENTER_WEIGHT'), ('randomness', 'RANDOMNESS'),
                          ('edge_charge_chance', 'EDGE_CHARGE_CHANCE'),
                          ('animation_path', 'SPRITE_IMAGE_PATH')):
            if key in cfg:
                setattr(cls, attr, cfg[key])

    @classmethod
    def _load_cached_animations(cls) -> Optional[List[arcade.Texture]]:
        if cls._animation_cache is not None:
            return cls._animation_cache
        try:
            texture = arcade.load_texture(cls.SPRITE_IMAGE_PATH)
            cls._animation_cache = [texture]
            cls._base_texture_size = max(texture.width, texture.height)
            return cls._animation_cache
        except Exception as e:
            print(f"CHYBA: Nelze nacist obrazek Berana {cls.SPRITE_IMAGE_PATH}: {e}")
            return None

    def __init__(self, x: float, y: float, side_direction: Optional[int] = None,
                 target_x: Optional[float] = None, target_y: Optional[float] = None):
        self.player = None
        self.state = WANDER
        self.anim_time = 0.0
        self.charge_target: Optional[Tuple[float, float]] = None
        super().__init__(x, y, side_direction, target_x, target_y)

    def _setup_movement(self, side_direction: Optional[int]):
        self.heading = random.uniform(0, 2 * math.pi)
        self.angle = -math.degrees(self.heading)
        self._start_wander()

    # ------------------------------------------------------------------
    # Stavy
    # ------------------------------------------------------------------

    def _start_wander(self):
        self.state = WANDER
        self.state_timer = random.uniform(*self.WANDER_TIME)
        self.wander_heading = self.heading
        self.wander_timer = random.uniform(*self.WANDER_CHANGE_TIME)
        self.charge_target = None

    def _start_aim(self):
        """Zvol cíl výpadu a začni ho ukazovat"""
        target = self.choose_charge_target()
        if target is None:
            # Nikde není dost místa (např. těsně za okrajem) - zkus to za chvíli
            self.state_timer = 0.5
            return
        self.state = AIM
        self.state_timer = self.AIM_TIME
        self.charge_target = target
        self.heading = math.atan2(target[1] - self.center_y, target[0] - self.center_x)
        self.angle = -math.degrees(self.heading)

    def _start_charge(self):
        self.state = CHARGE

    def start_charge_to(self, target_x: float, target_y: float):
        """Hned zamiř na zadaný bod (Beran wave) - po AIM_TIME vyrazí, pak normálně bloudí"""
        self.state = AIM
        self.state_timer = self.AIM_TIME
        self.charge_target = (target_x, target_y)
        self.heading = math.atan2(target_y - self.center_y, target_x - self.center_x)
        self.angle = -math.degrees(self.heading)

    # ------------------------------------------------------------------
    # Volba směru výpadu
    # ------------------------------------------------------------------

    def _free_length(self, x: float, y: float, dx: float, dy: float, margin: float) -> float:
        """Jak daleko lze jet směrem (dx, dy), než se narazí na okraj obrazovky
        (zmenšený o margin). Záporné/nulové = směr ven z obrazovky."""
        t = math.inf
        if dx > 0:
            t = min(t, (self.SCREEN_WIDTH - margin - x) / dx)
        elif dx < 0:
            t = min(t, (margin - x) / dx)
        if dy > 0:
            t = min(t, (self.SCREEN_HEIGHT - margin - y) / dy)
        elif dy < 0:
            t = min(t, (margin - y) / dy)
        return t

    @staticmethod
    def _point_segment_distance(px, py, ax, ay, bx, by) -> float:
        abx, aby = bx - ax, by - ay
        length_sq = abx * abx + aby * aby
        if length_sq == 0:
            return math.hypot(px - ax, py - ay)
        t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / length_sq))
        return math.hypot(px - (ax + t * abx), py - (ay + t * aby))

    def choose_charge_target(self) -> Optional[Tuple[float, float]]:
        """Vyber koncový bod výpadu (viz popis modulu)"""
        w, h = self.SCREEN_WIDTH, self.SCREEN_HEIGHT
        margin = self.RADIUS * self.SCALE_MULTIPLIER
        diagonal = math.hypot(w, h)
        cx, cy = w / 2, h / 2
        # Počítej od nejbližšího bodu uvnitř obrazovky (Beran může být částečně
        # za okrajem po přechodu přes něj) - cíl pak vždy leží uvnitř
        x = min(max(self.center_x, margin), w - margin)
        y = min(max(self.center_y, margin), h - margin)
        edge_charge = random.random() < self.EDGE_CHARGE_CHANCE

        best = None
        best_score = -math.inf
        fallback = None  # Nejdelší dráha, kdyby žádná nesplnila minimum
        for _ in range(self.CANDIDATES):
            angle = random.uniform(0, 2 * math.pi)
            dx, dy = math.cos(angle), math.sin(angle)
            free = self._free_length(x, y, dx, dy, margin)
            if free <= 0 or math.isinf(free):
                continue
            length = free * self.CHARGE_REACH
            end = (x + dx * length, y + dy * length)
            if fallback is None or length > fallback[0]:
                fallback = (length, end)
            if length < self.CHARGE_MIN_LENGTH:
                continue

            center_closeness = 1 - self._point_segment_distance(cx, cy, x, y, *end) / (diagonal / 2)
            if edge_charge:
                center_closeness = 1 - center_closeness  # Schválně podél okraje
            score = (length / diagonal
                     + self.CENTER_WEIGHT * center_closeness
                     + random.uniform(0, self.RANDOMNESS))
            if score > best_score:
                best_score, best = score, end

        if best is not None:
            return best
        return fallback[1] if fallback else None

    # ------------------------------------------------------------------
    # Update a kreslení
    # ------------------------------------------------------------------

    def _turn_towards(self, target_heading: float, delta_time: float):
        diff = (target_heading - self.heading + math.pi) % (2 * math.pi) - math.pi
        max_turn = math.radians(self.TURN_SPEED) * delta_time
        self.heading += max(-max_turn, min(max_turn, diff))

    def update(self, delta_time: float = 1/60):
        if self.exploding:
            super().update(delta_time)
            return

        # delta_time už je zpomalený Časovou brzdou (main.py)
        self.anim_time += delta_time
        self.state_timer -= delta_time

        if self.state == WANDER:
            self.wander_timer -= delta_time
            if self.wander_timer <= 0:
                self.wander_heading = self.heading + random.uniform(-math.pi / 2, math.pi / 2)
                self.wander_timer = random.uniform(*self.WANDER_CHANGE_TIME)
            self._turn_towards(self.wander_heading, delta_time)
            step = self.SPEED * 60 * delta_time
            self.center_x += math.cos(self.heading) * step
            self.center_y += math.sin(self.heading) * step
            self.angle = -math.degrees(self.heading)
            self._handle_wraparound()
            if self.state_timer <= 0:
                self._start_aim()

        elif self.state == AIM:
            # Stojí a ukazuje dráhu; jemně se třese, ať je vidět, že se chystá
            if self.state_timer <= 0:
                self._start_charge()
            else:
                shake = 3 * math.sin(self.anim_time * 40)
                self.angle = -math.degrees(self.heading) + shake

        elif self.state == CHARGE:
            tx, ty = self.charge_target
            remaining = math.hypot(tx - self.center_x, ty - self.center_y)
            step = self.CHARGE_SPEED * 60 * delta_time
            self.angle = -math.degrees(self.heading)
            if step >= remaining:
                self.center_x, self.center_y = tx, ty
                self._start_wander()
            else:
                self.center_x += math.cos(self.heading) * step
                self.center_y += math.sin(self.heading) * step

    def draw_overlay(self):
        """Svítící dráha výpadu >>>> (při míření i během výpadu)"""
        if self.exploding or self.charge_target is None or self.state == WANDER:
            return
        ux, uy = math.cos(self.heading), math.sin(self.heading)
        px, py = -uy, ux
        front = self.RADIUS * self.SCALE_MULTIPLIER
        start_x, start_y = self.center_x + ux * front, self.center_y + uy * front
        tx, ty = self.charge_target
        length = (tx - start_x) * ux + (ty - start_y) * uy
        if length <= 0:
            return

        spacing, size = self.CHEVRON_SPACING, self.CHEVRON_SIZE
        offset = (self.anim_time * 120) % spacing  # Šipky "tečou" směrem výpadu
        points = []
        d = offset
        while d < length:
            cx, cy = start_x + ux * d, start_y + uy * d
            back_x, back_y = cx - ux * size, cy - uy * size
            points += [(back_x + px * size, back_y + py * size), (cx, cy),
                       (back_x - px * size, back_y - py * size), (cx, cy)]
            d += spacing
        if not points:
            return

        if self.state == AIM:
            # Pulzuje a sílí, jak se blíží výpad
            progress = 1 - max(0.0, self.state_timer) / self.AIM_TIME
            alpha = int(90 + 120 * progress + 40 * math.sin(self.anim_time * 10))
        else:
            alpha = 230
        alpha = max(0, min(255, alpha))
        r, g, b = self.PATH_COLOR
        # Jedno volání na vrstvu (záře + jádro) - draw_lines kreslí všechny úsečky naráz
        arcade.draw_lines(points, (r, g, b, alpha // 2), 9)
        arcade.draw_lines(points, (min(255, r + 40), min(255, g + 70), min(255, b + 60), alpha), 4)
