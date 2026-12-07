"""
LightBot - Snake Enemy
Nepřítel Had - hlava + N článků, které se plazí po stopě hlavy a vlní se.

Pravidla:
- Každá část hada (hlava i články) je samostatný sprite v enemy_list,
  takže kolize s hráčem/laserem/minami/vlnami fungují jako u ostatních nepřátel.
- Zničit lze vždy jen NEJZADNĚJŠÍ živý článek. Ostatní články zásah pohltí.
- Hlavu lze zničit až po zničení všech článků.
"""
from collections import deque
import math
from typing import Optional, List

import arcade

from .base_enemy import BaseEnemy


class SnakeSegment(BaseEnemy):
    """Článek hada - pozici mu nastavuje hlava, sám se nehýbe"""

    ENEMY_TYPE_NAME = "snake_segment"
    SPRITE_IMAGE_PATH = "pict/snake_segment.png"  # Přepíše se z game_config.yaml (segment_path)
    RADIUS = 10
    SCALE_MULTIPLIER = 1
    MOVEMENT_TYPE = "snake_segment"
    MAX_HEALTH = 1

    # Vlastní cache (nesdílet s BaseEnemy ani s hlavou)
    _animation_cache: Optional[List[arcade.Texture]] = None
    _base_texture_size: Optional[int] = None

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
            print(f"CHYBA: Nelze nacist obrazek {cls.SPRITE_IMAGE_PATH}: {e}")
            return None

    def __init__(self, x: float, y: float, head: "Snake", index: int):
        self.head = head
        self.seg_index = index  # 0 = hned za hlavou, poslední = ocas
        super().__init__(x, y)
        self.angle = 0  # Články se neotáčí

    def _setup_movement(self, side_direction: Optional[int]):
        self.change_x = 0
        self.change_y = 0

    @property
    def alive_part(self) -> bool:
        return not self.exploding and self.health > 0

    def take_damage(self, damage: int = 1):
        # Zranitelný je jen aktuální ocas
        if self.head.tail_segment() is not self:
            return False
        return super().take_damage(damage)

    def update(self, delta_time: float = 1/60):
        # Pozici řídí hlava; zde jen dožití výbuchu
        if self.exploding:
            super().update(delta_time)


class Snake(BaseEnemy):
    """Hlava hada - řídí pohyb celého hada"""

    ENEMY_TYPE_NAME = "snake"
    SPRITE_IMAGE_PATH = "pict/snake_head.png"  # Přepíše se z game_config.yaml (animation_path)
    RADIUS = 12            # Hlava: průměr 24 px (při SCALE_MULTIPLIER = 1)
    SCALE_MULTIPLIER = 1
    SPEED = 1.5            # px za frame (při 60 FPS), stejně jako u ostatních nepřátel
    MOVEMENT_TYPE = "snake"
    MAX_HEALTH = 1

    SEGMENT_COUNT = 4
    SEGMENT_SPACING = 19   # Vzdálenost středů sousedních článků (px)
    TURN_SPEED = 60        # Jak rychle se hlava stáčí za hráčem (stupně/s)
    WIGGLE_AMPLITUDE = 40  # Výchylka vlnění (stupně)
    WIGGLE_FREQUENCY = 0.9 # Vlnění za sekundu (Hz)
    # Hlava přitahuje všechny naváděné miny; mina, která narazí do chráněné
    # části hada, se zničí bez efektu
    LURES_GUIDED_MINES = True

    _animation_cache: Optional[List[arcade.Texture]] = None
    _base_texture_size: Optional[int] = None

    @classmethod
    def apply_config(cls, cfg: dict):
        """Nastav parametry hada z game_config.yaml"""
        cls.RADIUS = cfg.get('radius', cls.RADIUS)
        cls.SCALE_MULTIPLIER = cfg.get('scale_multiplier', cls.SCALE_MULTIPLIER)
        cls.SPEED = cfg.get('speed', cls.SPEED)
        cls.SPRITE_IMAGE_PATH = cfg.get('animation_path', cls.SPRITE_IMAGE_PATH)
        cls.SEGMENT_COUNT = cfg.get('segment_count', cls.SEGMENT_COUNT)
        cls.SEGMENT_SPACING = cfg.get('segment_spacing', cls.SEGMENT_SPACING)
        cls.TURN_SPEED = cfg.get('turn_speed', cls.TURN_SPEED)
        cls.WIGGLE_AMPLITUDE = cfg.get('wiggle_amplitude', cls.WIGGLE_AMPLITUDE)
        cls.WIGGLE_FREQUENCY = cfg.get('wiggle_frequency', cls.WIGGLE_FREQUENCY)
        cls.LURES_GUIDED_MINES = cfg.get('lures_guided_mines', cls.LURES_GUIDED_MINES)
        SnakeSegment.RADIUS = cfg.get('segment_radius', SnakeSegment.RADIUS)
        SnakeSegment.SCALE_MULTIPLIER = cfg.get('scale_multiplier', SnakeSegment.SCALE_MULTIPLIER)
        SnakeSegment.SPRITE_IMAGE_PATH = cfg.get('segment_path', SnakeSegment.SPRITE_IMAGE_PATH)

    @classmethod
    def _load_cached_animations(cls) -> Optional[List[arcade.Texture]]:
        SnakeSegment._load_cached_animations()
        if cls._animation_cache is not None:
            return cls._animation_cache
        try:
            texture = arcade.load_texture(cls.SPRITE_IMAGE_PATH)
            cls._animation_cache = [texture]
            cls._base_texture_size = max(texture.width, texture.height)
            return cls._animation_cache
        except Exception as e:
            print(f"CHYBA: Nelze nacist obrazek {cls.SPRITE_IMAGE_PATH}: {e}")
            return None

    def __init__(self, x: float, y: float, side_direction: Optional[int] = None,
                 target_x: Optional[float] = None, target_y: Optional[float] = None):
        self.player = None  # Nastaví main.py
        super().__init__(x, y, side_direction, target_x, target_y)

        seg_radius = SnakeSegment.RADIUS * SnakeSegment.SCALE_MULTIPLIER
        head_radius = self.RADIUS * self.SCALE_MULTIPLIER

        # Vzdálenost (po dráze) od hlavy ke každému článku
        head_gap = self.SEGMENT_SPACING + (head_radius - seg_radius)
        self.segment_distances = [head_gap + i * self.SEGMENT_SPACING
                                  for i in range(self.SEGMENT_COUNT)]
        self.max_trail_length = (self.segment_distances[-1] if self.segment_distances else 0) + self.SEGMENT_SPACING

        # Jak daleko za okraj může hlava vylézt, než se objeví na druhé straně
        # (= celý had je mimo obrazovku, takže přeskok není vidět)
        self.wrap_margin = self.max_trail_length + head_radius + seg_radius

        # Stopa hlavy: [0] = aktuální pozice hlavy, dál starší body
        self.trail = deque([(x, y)])

        # Články: [0] hned za hlavou ... [-1] ocas. Na startu leží pod hlavou
        # a postupně se "vysoukají" ven, jak hlava jede.
        self.segments: List[SnakeSegment] = [
            SnakeSegment(x, y, self, i) for i in range(self.SEGMENT_COUNT)
        ]

        self.angle = -math.degrees(self.heading)

    def _setup_movement(self, side_direction: Optional[int]):
        # Počáteční směr: do středu obrazovky
        dx = self.SCREEN_WIDTH / 2 - self.center_x
        dy = self.SCREEN_HEIGHT / 2 - self.center_y
        self.base_heading = math.atan2(dy, dx)  # Směr "kam had míří" (bez vlnění)
        self.heading = self.base_heading         # Skutečný směr pohybu (s vlněním)
        self.wiggle_phase = 0.0
        self.entered_screen = False
        self.change_x = 0
        self.change_y = 0

    # ------------------------------------------------------------------
    # Pravidla zranitelnosti
    # ------------------------------------------------------------------
    def tail_segment(self) -> Optional[SnakeSegment]:
        """Vrať nejzadnější živý článek (nebo None, pokud žádný nezbyl)"""
        for seg in reversed(self.segments):
            if seg.alive_part:
                return seg
        return None

    def take_damage(self, damage: int = 1):
        if self.tail_segment() is not None:
            return False  # Hlava je chráněná, dokud žije nějaký článek
        return super().take_damage(damage)

    # ------------------------------------------------------------------
    # Pohyb
    # ------------------------------------------------------------------
    def _steer(self, delta_time: float):
        target = self.chase_target()  # Hráč, nebo aktivní návnada
        if target is not None:
            desired = math.atan2(target.center_y - self.center_y,
                                 target.center_x - self.center_x)
            diff = (desired - self.base_heading + math.pi) % (2 * math.pi) - math.pi
            max_turn = math.radians(self.TURN_SPEED) * delta_time
            self.base_heading += max(-max_turn, min(max_turn, diff))

        self.wiggle_phase += 2 * math.pi * self.WIGGLE_FREQUENCY * delta_time
        self.heading = self.base_heading + math.radians(self.WIGGLE_AMPLITUDE) * math.sin(self.wiggle_phase)

    def _wrap(self):
        """Přeskok na druhou stranu obrazovky - posune se hlava i celá stopa"""
        if not self.entered_screen:
            if 0 <= self.center_x <= self.SCREEN_WIDTH and 0 <= self.center_y <= self.SCREEN_HEIGHT:
                self.entered_screen = True
            return

        m = self.wrap_margin
        shift_x = shift_y = 0.0
        if self.center_x > self.SCREEN_WIDTH + m:
            shift_x = -(self.SCREEN_WIDTH + 2 * m)
        elif self.center_x < -m:
            shift_x = self.SCREEN_WIDTH + 2 * m
        if self.center_y > self.SCREEN_HEIGHT + m:
            shift_y = -(self.SCREEN_HEIGHT + 2 * m)
        elif self.center_y < -m:
            shift_y = self.SCREEN_HEIGHT + 2 * m

        if shift_x or shift_y:
            self.center_x += shift_x
            self.center_y += shift_y
            self.trail = deque((px + shift_x, py + shift_y) for px, py in self.trail)

    def _update_trail_and_segments(self):
        self.trail.appendleft((self.center_x, self.center_y))

        # Projdi stopu a rozmísti články podle vzdálenosti po dráze
        targets = self.segment_distances
        seg_idx = 0
        acc = 0.0
        prev_x, prev_y = self.trail[0]
        cut_at = None
        for i in range(1, len(self.trail)):
            px, py = self.trail[i]
            step = math.hypot(prev_x - px, prev_y - py)
            while seg_idx < len(targets) and acc + step >= targets[seg_idx]:
                t = (targets[seg_idx] - acc) / step if step > 0 else 0
                self._place_segment(seg_idx, prev_x + (px - prev_x) * t, prev_y + (py - prev_y) * t)
                seg_idx += 1
            acc += step
            prev_x, prev_y = px, py
            if acc > self.max_trail_length:
                cut_at = i + 1
                break

        # Stopa ještě není dost dlouhá -> zbylé články čekají na jejím konci
        while seg_idx < len(targets):
            self._place_segment(seg_idx, prev_x, prev_y)
            seg_idx += 1

        # Zahoď nepotřebný konec stopy
        if cut_at is not None:
            while len(self.trail) > cut_at:
                self.trail.pop()

    def _place_segment(self, idx: int, x: float, y: float):
        seg = self.segments[idx]
        if seg.alive_part:
            seg.center_x = x
            seg.center_y = y

    def update(self, delta_time: float = 1/60):
        if self.exploding:
            super().update(delta_time)
            return

        self._steer(delta_time)

        # Pohyb je odvozený od delta_time, takže Časovou brzdu řeší už zpomalený
        # delta_time z main.py (TIME_SCALE se tu nenásobí podruhé)
        step = self.SPEED * 60 * delta_time
        self.center_x += math.cos(self.heading) * step
        self.center_y += math.sin(self.heading) * step

        # Hlava se natáčí ve směru pohybu (textura kouká doprava = úhel 0)
        self.angle = -math.degrees(self.heading)

        self._wrap()
        self._update_trail_and_segments()
