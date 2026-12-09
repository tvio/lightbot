"""
LightBot - Pancéřník
Obrněný nepřítel odolný proti světelné (atomové) bombě.

- Klidný: bloudí náhodně po mapě, vydrží MAX_HEALTH zásahů (2).
- Atomovka ho nezničí, ale naštve: změní obrázek, obnoví si pancíř na
  ANGRY_HEALTH zásahů (5) a jde rychleji přímo na hráče (nebo na návnadu).
"""
import math
import random
from typing import List, Optional

import arcade

from .base_enemy import BaseEnemy


class Pancernik(BaseEnemy):
    """Pancéřník - bloudí, atomovka ho jen naštve"""

    ENEMY_TYPE_NAME = "pancernik"
    GIF_PATH = None
    SPRITE_IMAGE_PATH = "pict/pancernik_pasivni.png"   # Přepíše se z game_config.yaml
    ANGRY_IMAGE_PATH = "pict/pancernik_aktivni.png"    # Přepíše se z game_config.yaml
    MOVEMENT_TYPE = "wander"

    RADIUS = 20
    SCALE_MULTIPLIER = 2
    SPEED = 0.9            # px za frame (při 60 FPS) - klidné bloudění
    ANGRY_SPEED = 1.6      # Naštvaný
    TURN_SPEED = 70        # Stupně/s při bloudění
    ANGRY_TURN_SPEED = 140 # Stupně/s při pronásledování
    WANDER_CHANGE_TIME = [1.5, 4.0]  # Jak často si vybere nový směr (s)
    ROTATION_SPEED = 12          # Rotace obrázku klidného (stupně/s) - skoro neznatelná
    ANGRY_ROTATION_SPEED = 900   # Rotace obrázku naštvaného (stupně/s) - zběsilá
    MAX_HEALTH = 2         # Zásahy do smrti před atomovkou
    ANGRY_HEALTH = 5       # Zásahy do smrti po atomovce

    # Atomovka (i respawn bomba) ho nezničí - main.py místo zásahu volá on_light_bomb()
    BOMB_RESISTANT = True

    _animation_cache: Optional[List[arcade.Texture]] = None
    _base_texture_size: Optional[int] = None
    _angry_texture: Optional[arcade.Texture] = None

    @classmethod
    def apply_config(cls, cfg: dict):
        """Nastav parametry z game_config.yaml"""
        cls.RADIUS = cfg.get('radius', cls.RADIUS)
        cls.SCALE_MULTIPLIER = cfg.get('scale_multiplier', cls.SCALE_MULTIPLIER)
        cls.SPEED = cfg.get('speed', cls.SPEED)
        cls.ANGRY_SPEED = cfg.get('angry_speed', cls.ANGRY_SPEED)
        cls.TURN_SPEED = cfg.get('turn_speed', cls.TURN_SPEED)
        cls.ANGRY_TURN_SPEED = cfg.get('angry_turn_speed', cls.ANGRY_TURN_SPEED)
        cls.ROTATION_SPEED = cfg.get('rotation_speed', cls.ROTATION_SPEED)
        cls.ANGRY_ROTATION_SPEED = cfg.get('angry_rotation_speed', cls.ANGRY_ROTATION_SPEED)
        cls.MAX_HEALTH = cfg.get('max_health', cls.MAX_HEALTH)
        cls.ANGRY_HEALTH = cfg.get('angry_health', cls.ANGRY_HEALTH)
        cls.SPRITE_IMAGE_PATH = cfg.get('animation_path', cls.SPRITE_IMAGE_PATH)
        cls.ANGRY_IMAGE_PATH = cfg.get('angry_path', cls.ANGRY_IMAGE_PATH)

    @classmethod
    def _load_cached_animations(cls) -> Optional[List[arcade.Texture]]:
        if cls._animation_cache is not None:
            return cls._animation_cache
        try:
            texture = arcade.load_texture(cls.SPRITE_IMAGE_PATH)
            cls._angry_texture = arcade.load_texture(cls.ANGRY_IMAGE_PATH)
            cls._animation_cache = [texture]
            cls._base_texture_size = max(texture.width, texture.height)
            return cls._animation_cache
        except Exception as e:
            print(f"CHYBA: Nelze nacist obrazek Pancéřníka: {e}")
            return None

    def __init__(self, x: float, y: float, side_direction: Optional[int] = None,
                 target_x: Optional[float] = None, target_y: Optional[float] = None):
        self.player = None  # Nastaví main.py
        self.angry = False
        super().__init__(x, y, side_direction, target_x, target_y)

    def _setup_movement(self, side_direction: Optional[int]):
        # Vlastní pohyb podle směru (heading) - change_x/y se nepoužívají
        self.heading = random.uniform(0, 2 * math.pi)
        self.wander_heading = self.heading
        self.wander_timer = random.uniform(*self.WANDER_CHANGE_TIME)
        # Kulatý obrázek se otáčí sám, nezávisle na směru pohybu
        self.spin_direction = random.choice([-1, 1])

    def on_light_bomb(self):
        """Zasáhla ho atomovka: nezemře, ale naštve se (jen poprvé)"""
        if self.angry or self.exploding:
            return
        self.angry = True
        self.health = self.ANGRY_HEALTH
        self.max_health = self.ANGRY_HEALTH
        if self._angry_texture is not None:
            self.texture = self._angry_texture
        print("😠 Pancéřník přežil atomovku a je naštvaný!")

    def _turn_towards(self, target_heading: float, turn_speed: float, delta_time: float):
        diff = (target_heading - self.heading + math.pi) % (2 * math.pi) - math.pi
        max_turn = math.radians(turn_speed) * delta_time
        self.heading += max(-max_turn, min(max_turn, diff))

    def update(self, delta_time: float = 1/60):
        if self.exploding:
            super().update(delta_time)
            return

        target = self.chase_target() if self.angry else None
        if target is not None:
            # Naštvaný: přímo na hráče (nebo na světelnou návnadu)
            to_target = math.atan2(target.center_y - self.center_y, target.center_x - self.center_x)
            self._turn_towards(to_target, self.ANGRY_TURN_SPEED, delta_time)
            speed = self.ANGRY_SPEED
        else:
            # Klidný: občas si vybere nový náhodný směr a plynule se k němu stočí
            self.wander_timer -= delta_time
            if self.wander_timer <= 0:
                self.wander_heading = self.heading + random.uniform(-math.pi / 2, math.pi / 2)
                self.wander_timer = random.uniform(*self.WANDER_CHANGE_TIME)
            self._turn_towards(self.wander_heading, self.TURN_SPEED, delta_time)
            speed = self.SPEED

        # delta_time už je zpomalený Časovou brzdou (main.py), TIME_SCALE se nenásobí znovu
        step = speed * 60 * delta_time
        self.center_x += math.cos(self.heading) * step
        self.center_y += math.sin(self.heading) * step
        self._handle_wraparound()

        # Rotace obrázku: klidný skoro stojí, naštvaný se točí zběsile
        rotation = self.ANGRY_ROTATION_SPEED if self.angry else self.ROTATION_SPEED
        self.angle = (self.angle + self.spin_direction * rotation * delta_time) % 360
