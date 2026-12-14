"""
LightBot - Buddy (předmět z UFO)

AI parťák: na DURATION sekund se portne na druhou stranu obrazovky než hráč a bojuje
jako hráč - ve dne dělem (laser), v noci vlnami (shockwave). Pronásledovatelé (Prudič,
torpéda bez min, had, naštvaný Pancéřník) jdou po něm místo po hráči (BaseEnemy.DECOY).
Zabije ho dotek čehokoli (tělo i dělo, stejně jako hráče). Hráčův laser a vlna mu
neublíží - buddy není v seznamu nepřátel.

Chování:
- Pohyb: jen v okruhu MOVE_RADIUS kolem místa portnutí. Každý snímek ohodnotí
  16 směrů podle odstupu od nejbližšího nepřítele (i podle toho, kde nepřítel bude
  za chvíli, a podle dráhy výpadu Berana) a jde tím nejbezpečnějším. Když má všude
  aspoň SAFE_DISTANCE, přešlapuje po okruhu (každých pár sekund jiný bod).
  V noci s nabitou vlnou pustí nepřítele blíž (vlna má malý dosah), po vlně couvá.
- Den: dělo se otáčí stejnou rychlostí jako hráčovo, vystřelí, až míří na cíl.
  Cíle podle priority: mířící Beran, Prudič, naštvaný Pancéřník, torpédo, UFO, ostatní.
  Hada a pasivního Pancéřníka neřeší.
- Noc: vlna, když je nepřítel v dosahu; mezi vlnami náhodná pauza WAVE_INTERVAL,
  aby to nevypadalo strojově (na Prudiče je vidět několik vln za sebou).
"""
import math
import random

import arcade

from infrastruktura import soft_circle_texture, find_laser_hits, calculate_laser_end

SPAWN, ACTIVE, LEAVING, DYING = "spawn", "active", "leaving", "dying"

# Priorita cílů pro dělo (vyšší = dřív). Had a pasivní Pancéřník chybí = neřeší je.
TARGET_WEIGHTS = {
    "beran": 90,
    "prudic": 80,
    "pancernik": 70,  # Jen naštvaný
    "torpedo": 60,
    "ufo": 50,
    "crab": 20,
    "star": 20,
}
BERAN_AIM_BONUS = 30  # Beran, který stojí a míří, je nejnebezpečnější a zároveň snadný cíl
THREAT_BONUS = 90  # Nepřítel těsně u buddyho - přednost před vzdáleným velkým cílem
IGNORED_TYPES = ("snake", "snake_segment")


def _lerp_color(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def _point_segment_distance(px, py, ax, ay, bx, by):
    sx, sy = bx - ax, by - ay
    length_sq = sx * sx + sy * sy
    if length_sq == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * sx + (py - ay) * sy) / length_sq))
    return math.hypot(ax + t * sx - px, ay + t * sy - py)


def _enemy_radius(enemy):
    return enemy.RADIUS * getattr(enemy, 'SCALE_MULTIPLIER', 1)


def _is_passive_pancernik(enemy):
    return enemy.ENEMY_TYPE_NAME == "pancernik" and not getattr(enemy, 'angry', False)


class Buddy(arcade.Sprite):
    """AI parťák LightBota (viz popis modulu)"""

    DAY_COLOR = (255, 150, 30)    # Oranžový - odliší se od žlutého hráče
    NIGHT_COLOR = (255, 205, 160)

    # Nastaví main.py přes configure() z game_config.yaml
    DURATION = 7.0
    MOVE_RADIUS = 150.0
    SPEED = 200.0
    SAFE_DISTANCE = 110.0
    WAVE_INTERVAL = (0.8, 1.4)
    BATTERY = 8
    ROBOT_RADIUS = 20
    PERIMETER_RADIUS = 25
    CANNON_LENGTH = 15
    ROTATION_SPEED = 180.0        # Stupně za sekundu (hráč: stupně za snímek × 60)
    LASER_RECHARGE = 0.4
    LASER_DURATION = 0.1
    WAVE_RADIUS = 80.0
    WAVE_DURATION = 0.2
    WAVE_COLOR = (255, 255, 255)
    SCREEN_WIDTH = 1600
    SCREEN_HEIGHT = 1000
    RIGHT_RESERVED = 135  # Pravý okraj zabírá panel předmětů - buddy pod něj nechodí

    SPAWN_TIME = 0.35   # Animace portnutí
    LEAVE_TIME = 0.35   # Animace odchodu po vypršení
    DIE_TIME = 0.6      # Výbuch
    LOOKAHEAD = 0.3     # Na kolik sekund dopředu odhaduje pohyb nepřátel
    IDLE_TIME = (1.2, 2.5)  # Jak často si v klidu vybere jiný bod v okruhu (s)
    DIRECTIONS = 16

    @classmethod
    def configure(cls, **values):
        for key, value in values.items():
            setattr(cls, key.upper(), value)

    def __init__(self, x: float, y: float):
        super().__init__(soft_circle_texture(self.ROBOT_RADIUS * 2, self.DAY_COLOR),
                         center_x=x, center_y=y)
        self.anchor_x, self.anchor_y = x, y
        self.state = SPAWN
        self.state_timer = self.SPAWN_TIME
        self.time_left = self.DURATION
        self.velocity = (0.0, 0.0)
        self.move_dir = None
        self.idle_x, self.idle_y = x, y  # Bod, ke kterému se v klidu přesouvá
        self.idle_timer = random.uniform(*self.IDLE_TIME)
        self._body_color = None

        self.cannon_angle = random.uniform(0, 360)
        self.target = None
        self.laser_charge = 0.0
        self.laser_timer = 0.0
        self.laser_line = None  # (x1, y1, x2, y2)

        self.battery = self.BATTERY
        self.wave_cooldown = 0.0
        self.wave_active = False
        self.wave_timer = 0.0
        self.wave_radius = 0.0
        self.wave_hit = set()

        self._last_positions = {}  # id(nepřítel) -> (x, y) z minulého snímku
        self._velocities = {}

    # ------------------------------------------------------------------
    # Stav
    # ------------------------------------------------------------------
    @property
    def fighting(self) -> bool:
        """Bojuje (je cílem nepřátel a může ho něco zabít)"""
        return self.state in (SPAWN, ACTIVE)

    def die(self):
        if not self.fighting:
            return
        self.state = DYING
        self.state_timer = self.DIE_TIME
        self.laser_timer = 0.0
        self.wave_active = False

    # ------------------------------------------------------------------
    # Portnutí
    # ------------------------------------------------------------------
    @classmethod
    def find_spawn(cls, player_x, player_y, enemies):
        """Místo portnutí: naproti hráči přes střed obrazovky, kde je nejvíc volno"""
        w, h = cls.SCREEN_WIDTH, cls.SCREEN_HEIGHT
        margin = cls.PERIMETER_RADIUS + cls.CANNON_LENGTH + 40
        max_x = w - cls.RIGHT_RESERVED - margin
        mirror_x, mirror_y = w - player_x, h - player_y
        min_player_dist = min(w, h) * 0.35
        # Hráč stojí blízko středu - zrcadlo by bylo hned vedle něj, odsuň ho dál
        dx, dy = mirror_x - player_x, mirror_y - player_y
        if math.hypot(dx, dy) < min_player_dist * 1.2:
            angle = math.atan2(dy, dx) if (dx or dy) else random.uniform(0, 2 * math.pi)
            mirror_x = player_x + math.cos(angle) * min_player_dist * 1.4
            mirror_y = player_y + math.sin(angle) * min_player_dist * 1.4
        candidates = [(mirror_x, mirror_y)]
        for _ in range(40):
            angle = random.uniform(0, 2 * math.pi)
            dist = random.uniform(40, 320)
            candidates.append((mirror_x + math.cos(angle) * dist, mirror_y + math.sin(angle) * dist))
        for _ in range(20):  # Záloha: kdekoli na obrazovce
            candidates.append((random.uniform(margin, max_x), random.uniform(margin, h - margin)))

        best, best_score = None, -math.inf
        for x, y in candidates:
            x = min(max(x, margin), max_x)
            y = min(max(y, margin), h - margin)
            clearance = cls._clearance_static(x, y, enemies)
            score = min(clearance, cls.SAFE_DISTANCE * 1.5)
            score -= math.hypot(x - mirror_x, y - mirror_y) * 0.15  # Co nejblíž zrcadlu
            if math.hypot(x - player_x, y - player_y) < min_player_dist:
                score -= 1000  # Hráč stojí uprostřed - zrcadlo by bylo hned vedle něj
            if score > best_score:
                best, best_score = (x, y), score
        return best

    @classmethod
    def _clearance_static(cls, x, y, enemies):
        best = math.inf
        for enemy in enemies:
            if enemy.exploding:
                continue
            gap = math.hypot(enemy.center_x - x, enemy.center_y - y) - _enemy_radius(enemy) - cls.ROBOT_RADIUS
            best = min(best, gap)
        return best

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update_ai(self, delta_time: float, game):
        """Jeden krok AI. game = hlavní okno (enemy_list, is_day, enemy_hit...)"""
        if self.state == DYING or self.state == LEAVING:
            self.state_timer -= delta_time
            if self.state_timer <= 0:
                self.remove_from_sprite_lists()
            return

        if self.state == SPAWN:
            self.state_timer -= delta_time
            if self.state_timer <= 0:
                self.state = ACTIVE

        self.time_left -= delta_time
        if self.time_left <= 0:
            self.state = LEAVING
            self.state_timer = self.LEAVE_TIME
            self.laser_timer = 0.0
            self.wave_active = False
            return

        enemies = [e for e in game.enemy_list if not e.exploding]
        self._track_velocities(enemies, delta_time)
        self._update_movement(delta_time, enemies, game.is_day)
        if game.is_day:
            self._update_cannon(delta_time, game, enemies)
        else:
            self.laser_charge = 0.0
            self._update_waves(delta_time, game, enemies)
        self._update_wave_animation(delta_time, game)
        if self.laser_timer > 0:
            self.laser_timer -= delta_time
            self._retrace_laser(game)

        self.alpha = 255
        if self.time_left < 1.5:
            # Poslední chvíle - bliká jako návnada před koncem
            self.alpha = 255 if int(self.time_left * 10) % 2 == 0 else 90

    def _track_velocities(self, enemies, delta_time):
        """Rychlost nepřátel z rozdílu pozic (funguje pro všechny druhy pohybu)"""
        positions = {}
        velocities = {}
        for enemy in enemies:
            key = id(enemy)
            positions[key] = (enemy.center_x, enemy.center_y)
            last = self._last_positions.get(key)
            if last is not None and delta_time > 0:
                dx, dy = enemy.center_x - last[0], enemy.center_y - last[1]
                if abs(dx) < 100 and abs(dy) < 100:  # Skok přes okraj obrazovky není rychlost
                    velocities[key] = (dx / delta_time, dy / delta_time)
        self._last_positions = positions
        self._velocities = velocities

    # ------------------------------------------------------------------
    # Pohyb - drží si odstup od nepřátel
    # ------------------------------------------------------------------
    def _clearance(self, x, y, enemies):
        """Nejmenší mezera mezi robotem v bodě (x, y) a nepřáteli (teď i za LOOKAHEAD s)"""
        best = math.inf
        for enemy in enemies:
            radius = _enemy_radius(enemy) + self.ROBOT_RADIUS
            ex, ey = enemy.center_x, enemy.center_y
            gap = math.hypot(ex - x, ey - y) - radius
            vx, vy = self._velocities.get(id(enemy), (0.0, 0.0))
            if vx or vy:
                fx, fy = ex + vx * self.LOOKAHEAD, ey + vy * self.LOOKAHEAD
                gap = min(gap, _point_segment_distance(x, y, ex, ey, fx, fy) - radius)
            # Beran míří / vyráží - celá dráha výpadu je nebezpečná
            if enemy.ENEMY_TYPE_NAME == "beran" and getattr(enemy, 'state', None) in ("aim", "charge"):
                target = getattr(enemy, 'charge_target', None)
                if target is not None:
                    gap = min(gap, _point_segment_distance(x, y, ex, ey, *target) - radius)
            best = min(best, gap)
        return best

    def _clamp_to_area(self, x, y):
        """Bod uvnitř okruhu kolem kotvy a uvnitř obrazovky"""
        dx, dy = x - self.anchor_x, y - self.anchor_y
        dist = math.hypot(dx, dy)
        if dist > self.MOVE_RADIUS:
            x = self.anchor_x + dx / dist * self.MOVE_RADIUS
            y = self.anchor_y + dy / dist * self.MOVE_RADIUS
        margin = self.PERIMETER_RADIUS
        return (min(max(x, margin), self.SCREEN_WIDTH - self.RIGHT_RESERVED - margin),
                min(max(y, margin), self.SCREEN_HEIGHT - margin))

    def _safe_distance(self, is_day):
        """Jaký odstup chce. V noci s nabitou vlnou pustí nepřítele do jejího dosahu."""
        if not is_day and self.battery > 0 and self.wave_cooldown <= 0 and not self.wave_active:
            return max(15.0, self.WAVE_RADIUS * 0.9 - self.ROBOT_RADIUS - 25)
        return self.SAFE_DISTANCE

    def _update_movement(self, delta_time, enemies, is_day=True):
        # Přešlapování v klidu - občas si vybere jiný bod v okruhu
        self.idle_timer -= delta_time
        if self.idle_timer <= 0:
            self.idle_timer = random.uniform(*self.IDLE_TIME)
            angle = random.uniform(0, 2 * math.pi)
            dist = random.uniform(0, self.MOVE_RADIUS * 0.6)
            self.idle_x, self.idle_y = self._clamp_to_area(self.anchor_x + math.cos(angle) * dist,
                                                           self.anchor_y + math.sin(angle) * dist)
        safe = self._safe_distance(is_day)
        step = self.SPEED * self.LOOKAHEAD
        # Pro odstup stačí nepřátelé v okolí (Beran s výpadem vždy - jeho dráha je dlouhá)
        reach = step + self.SAFE_DISTANCE + 250
        enemies = [e for e in enemies
                   if (abs(e.center_x - self.center_x) < reach and abs(e.center_y - self.center_y) < reach)
                   or (e.ENEMY_TYPE_NAME == "beran" and getattr(e, 'state', None) in ("aim", "charge"))]
        best_point, best_score, best_dir = (self.center_x, self.center_y), -math.inf, None
        options = [None] + list(range(self.DIRECTIONS))
        for option in options:
            if option is None:
                px, py = self.center_x, self.center_y
            else:
                angle = option * 2 * math.pi / self.DIRECTIONS
                px, py = self._clamp_to_area(self.center_x + math.cos(angle) * step,
                                             self.center_y + math.sin(angle) * step)
            clearance = self._clearance(px, py, enemies)
            # Nad bezpečným odstupem je mu jedno, kde stojí - pak jde k bodu přešlapování
            score = min(clearance, safe)
            score -= 0.05 * math.hypot(px - self.idle_x, py - self.idle_y)
            if option is not None and option == self.move_dir:
                score += 2  # Setrvačnost - necuká mezi dvěma podobnými směry
            if score > best_score:
                best_point, best_score, best_dir = (px, py), score, option
        self.move_dir = best_dir

        # Plynulý rozjezd a brzdění
        dx, dy = best_point[0] - self.center_x, best_point[1] - self.center_y
        dist = math.hypot(dx, dy)
        if dist > 2:
            speed = min(self.SPEED, dist / self.LOOKAHEAD)
            want = (dx / dist * speed, dy / dist * speed)
        else:
            want = (0.0, 0.0)
        blend = min(1.0, delta_time * 8)
        self.velocity = (self.velocity[0] + (want[0] - self.velocity[0]) * blend,
                         self.velocity[1] + (want[1] - self.velocity[1]) * blend)
        self.center_x, self.center_y = self._clamp_to_area(
            self.center_x + self.velocity[0] * delta_time,
            self.center_y + self.velocity[1] * delta_time)

    # ------------------------------------------------------------------
    # Den - dělo
    # ------------------------------------------------------------------
    def _target_score(self, enemy):
        if enemy.ENEMY_TYPE_NAME in IGNORED_TYPES or _is_passive_pancernik(enemy):
            return None
        if not (0 <= enemy.center_x <= self.SCREEN_WIDTH and 0 <= enemy.center_y <= self.SCREEN_HEIGHT):
            return None
        score = TARGET_WEIGHTS.get(enemy.ENEMY_TYPE_NAME, 20)
        if enemy.ENEMY_TYPE_NAME == "beran" and getattr(enemy, 'state', None) == "aim":
            score += BERAN_AIM_BONUS
        dist = math.hypot(enemy.center_x - self.center_x, enemy.center_y - self.center_y)
        score -= dist / 25
        # Kdo je blízko (nebo se rychle blíží), ten jde první - jinak by ho při míření
        # na vzdáleného Prudiče dostalo torpédo zezadu
        vx, vy = self._velocities.get(id(enemy), (0.0, 0.0))
        future = math.hypot(enemy.center_x + vx * self.LOOKAHEAD * 2 - self.center_x,
                            enemy.center_y + vy * self.LOOKAHEAD * 2 - self.center_y)
        gap = min(dist, future) - _enemy_radius(enemy) - self.ROBOT_RADIUS
        danger_zone = self.SAFE_DISTANCE * 2.5
        if gap < danger_zone:
            score += THREAT_BONUS * (1 - max(0.0, gap) / danger_zone)
        return score

    def _choose_target(self, delta_time, enemies):
        current_score = None
        if self.target is not None and self.target in enemies:
            current_score = self._target_score(self.target)
        best, best_score = None, -math.inf
        for enemy in enemies:
            score = self._target_score(enemy)
            if score is not None and score > best_score:
                best, best_score = enemy, score
        # Drž cíl, dokud žije a jiný není o hodně lepší (jinak by dělo těkalo sem a tam)
        if current_score is not None and current_score >= best_score - 15:
            return self.target
        self.target = best
        return best

    def _cannon_start(self, angle_deg):
        rad = math.radians(angle_deg)
        reach = self.PERIMETER_RADIUS + self.CANNON_LENGTH
        return self.center_x + reach * math.cos(rad), self.center_y + reach * math.sin(rad)

    def _update_cannon(self, delta_time, game, enemies):
        self.laser_charge = min(self.LASER_RECHARGE, self.laser_charge + delta_time)
        target = self._choose_target(delta_time, enemies)
        if target is not None:
            # Míří s malým předstihem - dělo se otáčí jen omezenou rychlostí
            vx, vy = self._velocities.get(id(target), (0.0, 0.0))
            aim_x = target.center_x + vx * 0.1
            aim_y = target.center_y + vy * 0.1
            wanted = math.degrees(math.atan2(aim_y - self.center_y, aim_x - self.center_x))
            diff = (wanted - self.cannon_angle + 180) % 360 - 180
            turn = self.ROTATION_SPEED * delta_time
            self.cannon_angle = (self.cannon_angle + max(-turn, min(turn, diff))) % 360

        if self.laser_charge < self.LASER_RECHARGE:
            return
        # Vystřelí, kdykoli paprsek právě teď trefí platný cíl (i jiný než ten, na který
        # zrovna míří) - jako hráč, který střelí, když mu někdo vběhne do rány
        start_x, start_y = self._cannon_start(self.cannon_angle)
        end_x, end_y = calculate_laser_end(start_x, start_y, math.radians(self.cannon_angle),
                                           self.SCREEN_WIDTH, self.SCREEN_HEIGHT)
        hits = find_laser_hits(start_x, start_y, end_x, end_y, game.enemy_list, 1)
        if not hits:
            return
        hit_x, hit_y, enemy = hits[0]
        # V cestě je had nebo pasivní Pancéřník - nestřílí, počká
        if self._target_score(enemy) is None:
            return
        game.enemy_hit(enemy)
        self.laser_charge = 0.0
        self.laser_timer = self.LASER_DURATION
        self.laser_line = (start_x, start_y, hit_x, hit_y)

    def _retrace_laser(self, game):
        """Paprsek během svícení sleduje dělo (bez dalšího poškození) - jako u hráče"""
        if self.laser_timer <= 0:
            self.laser_line = None
            return
        start_x, start_y = self._cannon_start(self.cannon_angle)
        end_x, end_y = calculate_laser_end(start_x, start_y, math.radians(self.cannon_angle),
                                           self.SCREEN_WIDTH, self.SCREEN_HEIGHT)
        hits = find_laser_hits(start_x, start_y, end_x, end_y, game.enemy_list, 1)
        if hits:
            end_x, end_y = hits[0][0], hits[0][1]
        self.laser_line = (start_x, start_y, end_x, end_y)

    # ------------------------------------------------------------------
    # Noc - vlny
    # ------------------------------------------------------------------
    EMERGENCY_GAP = 15  # Nepřítel skoro u těla - vlna hned, i když neuběhla pauza

    def _update_waves(self, delta_time, game, enemies):
        self.wave_cooldown = max(0.0, self.wave_cooldown - delta_time)
        if self.wave_active or self.battery <= 0:
            return
        for enemy in enemies:
            if enemy.ENEMY_TYPE_NAME in IGNORED_TYPES or _is_passive_pancernik(enemy):
                continue
            gap = math.hypot(enemy.center_x - self.center_x, enemy.center_y - self.center_y) - _enemy_radius(enemy)
            emergency = gap - self.ROBOT_RADIUS <= self.EMERGENCY_GAP
            if gap <= self.WAVE_RADIUS * 0.9 and (self.wave_cooldown <= 0 or emergency):
                self.wave_active = True
                self.wave_timer = 0.0
                self.wave_radius = 0.0
                self.wave_hit.clear()
                self.battery -= 1
                self.wave_cooldown = random.uniform(*self.WAVE_INTERVAL)
                return

    def _update_wave_animation(self, delta_time, game):
        if not self.wave_active:
            return
        self.wave_timer += delta_time
        self.wave_radius = self.WAVE_RADIUS * min(1.0, self.wave_timer / self.WAVE_DURATION)
        for enemy in game.enemy_list:
            if enemy.exploding or id(enemy) in self.wave_hit or _is_passive_pancernik(enemy):
                continue
            dist = math.hypot(enemy.center_x - self.center_x, enemy.center_y - self.center_y)
            if dist <= self.wave_radius + _enemy_radius(enemy):
                self.wave_hit.add(id(enemy))
                game.enemy_hit(enemy)
        if self.wave_timer >= self.WAVE_DURATION:
            self.wave_active = False

    # ------------------------------------------------------------------
    # Kreslení
    # ------------------------------------------------------------------
    def body_color(self, night: float):
        t = round(night * 16) / 16
        return _lerp_color(self.DAY_COLOR, self.NIGHT_COLOR, t)

    def set_body_color(self, color):
        if self.state == DYING:
            color = (255, 60, 60)
        if color != self._body_color:
            self.texture = soft_circle_texture(self.ROBOT_RADIUS * 2, color)
            self._body_color = color

    def draw_extras(self, night: float, cannon_length: float):
        """Perimetr, dělo, paprsek, vlna, odpočet a animace portnutí / výbuchu"""
        color = self.body_color(night)
        x, y = self.center_x, self.center_y

        if self.state == DYING:
            progress = 1 - self.state_timer / self.DIE_TIME
            alpha = int(255 * (1 - progress))
            arcade.draw_circle_outline(x, y, self.PERIMETER_RADIUS + 60 * progress,
                                       (255, 60, 60, alpha), 4)
            return
        if self.state == LEAVING:
            progress = 1 - self.state_timer / self.LEAVE_TIME
            alpha = int(255 * (1 - progress))
            self.alpha = alpha
            arcade.draw_circle_outline(x, y, self.PERIMETER_RADIUS + 40 * progress, (*color, alpha), 3)
            return

        alpha = self.alpha
        arcade.draw_circle_outline(x, y, self.PERIMETER_RADIUS, (*color, alpha), 2)
        if cannon_length > 0:
            rad = math.radians(self.cannon_angle)
            arcade.draw_line(x + self.PERIMETER_RADIUS * math.cos(rad),
                             y + self.PERIMETER_RADIUS * math.sin(rad),
                             x + (self.PERIMETER_RADIUS + cannon_length) * math.cos(rad),
                             y + (self.PERIMETER_RADIUS + cannon_length) * math.sin(rad),
                             (*color, alpha), 5)
        if self.laser_timer > 0 and self.laser_line is not None:
            arcade.draw_line(*self.laser_line, color, 3)
        if self.wave_active:
            arcade.draw_circle_outline(x, y, self.wave_radius, self.WAVE_COLOR, 5)

        # Odpočet - oblouk kolem robota se zkracuje
        fraction = max(0.0, self.time_left / self.DURATION)
        if fraction > 0:
            ring = (self.PERIMETER_RADIUS + 7) * 2
            arcade.draw_arc_outline(x, y, ring, ring, (*color, 160), 90, 90 + 360 * fraction, 3)

        # Portnutí - kruh se stáhne do robota
        if self.state == SPAWN:
            progress = 1 - self.state_timer / self.SPAWN_TIME
            arcade.draw_circle_outline(x, y, self.PERIMETER_RADIUS + 70 * (1 - progress),
                                       (*color, int(255 * (1 - progress))), 4)
