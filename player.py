"""
LightBot - Player a Mine sprites
"""
import arcade
from infrastruktura import soft_circle_texture


class Player(arcade.Sprite):
    """Sprite pro hráče (robota)"""
    
    def __init__(self, x: float, y: float, radius: int, max_shockwave_charges: int = 7):
        """
        Inicializuj hráče
        
        Args:
            x, y: Počáteční pozice
            radius: Poloměr robota
            max_shockwave_charges: Maximální počet shockwave vln
        """
        # Vytvoř texturu pro hráče (bílý kruh)
        player_texture = soft_circle_texture(
            radius * 2,
            arcade.color.WHITE,
            outer_alpha=255
        )
        super().__init__(player_texture, center_x=x, center_y=y)
        
        self.radius = radius
        
        # Stav pro konec hry
        self.game_over = False
        self.explode_timer = 0
        self.blink_state = False
        
        # Shockwave baterie
        self.max_shockwave_charges = max_shockwave_charges
        self.shockwave_charges = max_shockwave_charges
    
    def set_body_color(self, color: tuple):
        """Nastav barvu robota (plynulý přechod den/noc). Nová textura jen při změně barvy."""
        if self.game_over or color == getattr(self, "_body_color", None):
            return
        self.texture = soft_circle_texture(self.radius * 2, color, outer_alpha=255)
        self._body_color = color

    def start_game_over(self):
        """Začni konec hry - zčervení a blikání"""
        self._body_color = None  # Červená textura přepíše barvu - po restartu nastav znovu
        self.game_over = True
        self.explode_timer = 0.5  # Bliká 0.5 sekundy
        self.blink_state = True
    
    def update_game_over(self):
        """Aktualizuj blikání při konci hry"""
        if self.game_over:
            # Rychle bliká mezi červenou a jasnější červenou
            self.blink_state = not self.blink_state
            if self.blink_state:
                color = arcade.color.RED
            else:
                color = arcade.color.ORANGE_RED  # Jasnější červená
                
            red_texture = soft_circle_texture(
                self.radius * 2,
                color,
                outer_alpha=255
            )
            self.texture = red_texture
    
    def update_color(self, is_day: bool, day_color: tuple, night_color: tuple):
        """Aktualizuj barvu robota podle dne/noci (pokud není game over)"""
        if not self.game_over:
            if is_day:
                color = day_color
            else:
                color = night_color
            
            new_texture = soft_circle_texture(
                self.radius * 2,
                color,
                outer_alpha=255
            )
            self.texture = new_texture
            self._body_color = color


class Mine(arcade.Sprite):
    """Sprite pro statickou minu (záloha původní implementace)"""
    
    def __init__(self, x: float, y: float, radius: int, core_radius: int):
        """
        Inicializuj minu
        
        Args:
            x, y: Počáteční pozice
            radius: Poloměr miny
            core_radius: Poloměr červeného středu
        """
        # Vytvoř texturu pro minu
        mine_texture = soft_circle_texture(
            radius * 2,
            arcade.color.BLUE,
            outer_alpha=255
        )
        super().__init__(mine_texture, center_x=x, center_y=y)
        self.radius = radius
        self.core_radius = core_radius
        self.blink_state = False
    
    def draw_core(self, blink_on: bool):
        """Vykresli blikající červený střed"""
        if blink_on:
            arcade.draw_circle_filled(
                self.center_x, self.center_y,
                self.core_radius,
                arcade.color.RED
            )


# Alias pro zpětnou kompatibilitu
StaticMine = Mine


import math

class GuidedMine(arcade.Sprite):
    """Naváděná mina - sleduje nejbližšího nepřítele"""
    
    # Konfigurace naváděné miny
    SPEED = 1.2  # Stejná rychlost jako torpédo
    MAX_ROTATION_SPEED = 90  # stupně za sekundu (pomalejší než torpédo)
    DIRECTION_CHANGE_TIME = 0.3  # Jak často přehodnocuje cíl (sekundy)
    
    def __init__(self, x: float, y: float, radius: int, core_radius: int):
        """
        Inicializuj naváděnou minu
        
        Args:
            x, y: Počáteční pozice
            radius: Poloměr miny
            core_radius: Poloměr červeného středu
        """
        # Vytvoř texturu pro minu (zelená pro naváděnou)
        mine_texture = soft_circle_texture(
            radius * 2,
            arcade.color.LIME_GREEN,
            outer_alpha=255
        )
        super().__init__(mine_texture, center_x=x, center_y=y)
        self.radius = radius
        self.core_radius = core_radius
        self.blink_state = False
        
        # Reference na seznam nepřátel (nastaví se z main.py)
        self.enemy_list = None
        
        # Aktuální cíl
        self.current_target = None
        
        # Aktuální směr pohybu (úhel v radiánech)
        self.movement_angle = 0.0
        
        # Rychlost pohybu
        self.change_x = 0.0
        self.change_y = 0.0
        
        # Časovač pro přehodnocení cíle
        self.movement_timer = 0.0
    
    def draw_core(self, blink_on: bool):
        """Vykresli blikající červený střed"""
        if blink_on:
            arcade.draw_circle_filled(
                self.center_x, self.center_y,
                self.core_radius,
                arcade.color.RED
            )
    
    def find_closest_enemy(self):
        """
        Najdi nejbližšího nepřítele
        
        Returns:
            Nejbližší nepřítel nebo None pokud žádný není
        """
        if not self.enemy_list or len(self.enemy_list) == 0:
            return None

        # Had (LURES_GUIDED_MINES) přitahuje všechny naváděné miny do své hlavy -
        # pokud nějaký je, ostatní nepřátelé se ignorují
        lures = [e for e in self.enemy_list
                 if getattr(e, 'LURES_GUIDED_MINES', False) and not getattr(e, 'exploding', False)]
        candidates = lures if lures else self.enemy_list

        closest_enemy = None
        closest_distance = float('inf')

        for enemy in candidates:
            # Přeskoč explodující nepřátele
            if hasattr(enemy, 'exploding') and enemy.exploding:
                continue
            
            dx = enemy.center_x - self.center_x
            dy = enemy.center_y - self.center_y
            distance = math.sqrt(dx**2 + dy**2)
            
            if distance < closest_distance:
                closest_distance = distance
                closest_enemy = enemy
        
        return closest_enemy
    
    def calculate_angle_to_target(self, target_x: float, target_y: float) -> float:
        """
        Vypočítej úhel k cíli
        
        Args:
            target_x, target_y: Pozice cíle
            
        Returns:
            Úhel v radiánech
        """
        dx = target_x - self.center_x
        dy = target_y - self.center_y
        return math.atan2(dy, dx)
    
    def smooth_rotate_towards(self, target_angle: float, delta_time: float) -> float:
        """
        Plynule otoč směrem k cílovému úhlu
        
        Args:
            target_angle: Cílový úhel (radiány)
            delta_time: Časový krok (sekundy)
            
        Returns:
            Nový úhel pohybu (radiány)
        """
        # Vypočítej rozdíl úhlů
        angle_diff = target_angle - self.movement_angle
        
        # Normalizuj do rozsahu [-π, π] (nejkratší cesta)
        while angle_diff > math.pi:
            angle_diff -= 2 * math.pi
        while angle_diff < -math.pi:
            angle_diff += 2 * math.pi
        
        # Omez maximální rychlost otáčení
        max_rotation = math.radians(self.MAX_ROTATION_SPEED) * delta_time
        
        if abs(angle_diff) <= max_rotation:
            return target_angle
        else:
            if angle_diff > 0:
                return self.movement_angle + max_rotation
            else:
                return self.movement_angle - max_rotation
    
    def update(self, delta_time: float = 1/60):
        """Update pozice a navádění"""
        # Časovač pro přehodnocení cíle
        self.movement_timer += delta_time
        
        should_reevaluate = False
        if self.movement_timer >= self.DIRECTION_CHANGE_TIME:
            self.movement_timer = 0
            should_reevaluate = True
        
        # Kontrola, zda aktuální cíl ještě existuje
        if self.current_target is not None:
            if self.enemy_list is None or self.current_target not in self.enemy_list:
                self.current_target = None
                should_reevaluate = True
            elif hasattr(self.current_target, 'exploding') and self.current_target.exploding:
                self.current_target = None
                should_reevaluate = True
        
        # Najdi cíl
        target_x = None
        target_y = None
        
        if should_reevaluate or self.current_target is None:
            closest_enemy = self.find_closest_enemy()
            if closest_enemy:
                self.current_target = closest_enemy
                target_x = closest_enemy.center_x
                target_y = closest_enemy.center_y
        elif self.current_target:
            target_x = self.current_target.center_x
            target_y = self.current_target.center_y
        
        # Pokud máme cíl, otoč se k němu a pohybuj se
        if target_x is not None and target_y is not None:
            target_angle = self.calculate_angle_to_target(target_x, target_y)
            self.movement_angle = self.smooth_rotate_towards(target_angle, delta_time)
            
            # Aktualizuj rychlost podle směru
            self.change_x = math.cos(self.movement_angle) * self.SPEED
            self.change_y = math.sin(self.movement_angle) * self.SPEED
        
        # Pohyb
        self.center_x += self.change_x
        self.center_y += self.change_y


class BonusBomba(arcade.Sprite):
    """Bonus - přidá náboj do světelné bomby"""
    
    BONUS_TYPE = "bomba"
    RADIUS = 30
    
    def __init__(self, x: float, y: float):
        """
        Inicializuj bonus
        
        Args:
            x, y: Pozice bonusu
        """
        # Načti texturu z PNG
        try:
            super().__init__("pict/bonus_bomba.png", center_x=x, center_y=y)
            # Škáluj na správnou velikost
            if self.texture.width > 0:
                self.scale = (self.RADIUS * 2) / max(self.texture.width, self.texture.height)
        except Exception as e:
            print(f"CHYBA: Nelze načíst bonus_bomba.png: {e}")
            # Fallback - žlutý kruh
            bonus_texture = soft_circle_texture(
                self.RADIUS * 2,
                arcade.color.GOLD,
                outer_alpha=255
            )
            super().__init__(bonus_texture, center_x=x, center_y=y)
        
        # Životnost bonusu (zmizí po 10 sekundách)
        self.lifetime = 10.0
    
    def update(self, delta_time: float = 1/60):
        """Update bonusu - životnost"""
        self.lifetime -= delta_time
        if self.lifetime <= 0:
            self.remove_from_sprite_lists()


class BonusMiny(arcade.Sprite):
    """Bonus - zdvojnásobí maximální počet min"""
    
    BONUS_TYPE = "miny"
    RADIUS = 30
    
    def __init__(self, x: float, y: float):
        """
        Inicializuj bonus
        
        Args:
            x, y: Pozice bonusu
        """
        # Načti texturu z PNG
        try:
            super().__init__("pict/bonus_pocet_min.png", center_x=x, center_y=y)
            # Škáluj na správnou velikost
            if self.texture.width > 0:
                self.scale = (self.RADIUS * 2) / max(self.texture.width, self.texture.height)
        except Exception as e:
            print(f"CHYBA: Nelze načíst bonus_pocet_min.png: {e}")
            # Fallback - modrý kruh
            bonus_texture = soft_circle_texture(
                self.RADIUS * 2,
                arcade.color.BLUE,
                outer_alpha=255
            )
            super().__init__(bonus_texture, center_x=x, center_y=y)
        
        # Životnost bonusu (zmizí po 10 sekundách)
        self.lifetime = 10.0
    
    def update(self, delta_time: float = 1/60):
        """Update bonusu - životnost"""
        self.lifetime -= delta_time
        if self.lifetime <= 0:
            self.remove_from_sprite_lists()


class BonusShockwave(arcade.Sprite):
    """Bonus - zdvojnásobí průměr shockwave"""
    
    BONUS_TYPE = "shockwave"
    RADIUS = 30
    
    def __init__(self, x: float, y: float):
        """
        Inicializuj bonus
        
        Args:
            x, y: Pozice bonusu
        """
        # Načti texturu z PNG
        try:
            super().__init__("pict/bonus_shockwave.png", center_x=x, center_y=y)
            # Škáluj na správnou velikost
            if self.texture.width > 0:
                self.scale = (self.RADIUS * 2) / max(self.texture.width, self.texture.height)
        except Exception as e:
            print(f"CHYBA: Nelze načíst bonus_shockwave.png: {e}")
            # Fallback - bílý kruh
            bonus_texture = soft_circle_texture(
                self.RADIUS * 2,
                arcade.color.WHITE,
                outer_alpha=255
            )
            super().__init__(bonus_texture, center_x=x, center_y=y)
        
        # Životnost bonusu (zmizí po 10 sekundách)
        self.lifetime = 10.0
    
    def update(self, delta_time: float = 1/60):
        """Update bonusu - životnost"""
        self.lifetime -= delta_time
        if self.lifetime <= 0:
            self.remove_from_sprite_lists()


class BonusExtraZivot(arcade.Sprite):
    """Bonus - přidá extra život"""
    
    BONUS_TYPE = "extra_zivot"
    RADIUS = 30
    
    def __init__(self, x: float, y: float):
        """
        Inicializuj bonus
        
        Args:
            x, y: Pozice bonusu
        """
        # Načti texturu z PNG
        try:
            super().__init__("pict/bonus_extra_zivot.png", center_x=x, center_y=y)
            # Škáluj na správnou velikost
            if self.texture.width > 0:
                self.scale = (self.RADIUS * 2) / max(self.texture.width, self.texture.height)
        except Exception as e:
            print(f"CHYBA: Nelze načíst bonus_extra_zivot.png: {e}")
            # Fallback - zelený kruh
            bonus_texture = soft_circle_texture(
                self.RADIUS * 2,
                arcade.color.GREEN,
                outer_alpha=255
            )
            super().__init__(bonus_texture, center_x=x, center_y=y)
        
        # Životnost bonusu (zmizí po 10 sekundách)
        self.lifetime = 10.0
    
    def update(self, delta_time: float = 1/60):
        """Update bonusu - životnost"""
        self.lifetime -= delta_time
        if self.lifetime <= 0:
            self.remove_from_sprite_lists()


class BonusKanon(arcade.Sprite):
    """Bonus - přidá druhý kanon"""
    
    BONUS_TYPE = "kanon"
    RADIUS = 30
    
    def __init__(self, x: float, y: float):
        """
        Inicializuj bonus
        
        Args:
            x, y: Pozice bonusu
        """
        # Načti texturu z PNG
        try:
            super().__init__("pict/bonus_kanon.png", center_x=x, center_y=y)
            # Škáluj na správnou velikost
            if self.texture.width > 0:
                self.scale = (self.RADIUS * 2) / max(self.texture.width, self.texture.height)
        except Exception as e:
            print(f"CHYBA: Nelze načíst bonus_kanon.png: {e}")
            # Fallback - oranžový kruh
            bonus_texture = soft_circle_texture(
                self.RADIUS * 2,
                arcade.color.ORANGE,
                outer_alpha=255
            )
            super().__init__(bonus_texture, center_x=x, center_y=y)
        
        # Životnost bonusu (zmizí po 10 sekundách)
        self.lifetime = 10.0
    
    def update(self, delta_time: float = 1/60):
        """Update bonusu - životnost"""
        self.lifetime -= delta_time
        if self.lifetime <= 0:
            self.remove_from_sprite_lists()


class BonusNavadeneMiny(arcade.Sprite):
    """Bonus - aktivuje naváděné miny místo statických"""
    
    BONUS_TYPE = "navadene_miny"
    RADIUS = 30
    
    def __init__(self, x: float, y: float):
        """
        Inicializuj bonus
        
        Args:
            x, y: Pozice bonusu
        """
        # Načti texturu z PNG
        try:
            super().__init__("pict/bonus_navadene_miny.png", center_x=x, center_y=y)
            # Škáluj na správnou velikost
            if self.texture.width > 0:
                self.scale = (self.RADIUS * 2) / max(self.texture.width, self.texture.height)
        except Exception as e:
            print(f"CHYBA: Nelze načíst bonus_navadene_miny.png: {e}")
            # Fallback - zelený kruh
            bonus_texture = soft_circle_texture(
                self.RADIUS * 2,
                arcade.color.LIME_GREEN,
                outer_alpha=255
            )
            super().__init__(bonus_texture, center_x=x, center_y=y)

        # Životnost bonusu (zmizí po 10 sekundách)
        self.lifetime = 10.0

    def update(self, delta_time: float = 1/60):
        """Update bonusu - životnost"""
        self.lifetime -= delta_time
        if self.lifetime <= 0:
            self.remove_from_sprite_lists()


class ImageBonus(arcade.Sprite):
    """Společný základ pro bonusy s obrázkem (padají z UFO, zmizí po 10 s)"""

    BONUS_TYPE = "unknown"
    IMAGE_PATH = ""
    FALLBACK_COLOR = arcade.color.WHITE
    RADIUS = 30

    def __init__(self, x: float, y: float):
        try:
            super().__init__(self.IMAGE_PATH, center_x=x, center_y=y)
            if self.texture.width > 0:
                self.scale = (self.RADIUS * 2) / max(self.texture.width, self.texture.height)
        except Exception as e:
            print(f"CHYBA: Nelze načíst {self.IMAGE_PATH}: {e}")
            bonus_texture = soft_circle_texture(
                self.RADIUS * 2, self.FALLBACK_COLOR, outer_alpha=255
            )
            super().__init__(bonus_texture, center_x=x, center_y=y)
        self.lifetime = 10.0

    def update(self, delta_time: float = 1/60):
        """Update bonusu - životnost"""
        self.lifetime -= delta_time
        if self.lifetime <= 0:
            self.remove_from_sprite_lists()


class BonusNavnada(ImageBonus):
    """Bonus - jedna Světelná návnada (hologram LightBota)"""
    BONUS_TYPE = "navnada"
    IMAGE_PATH = "pict/bonus_navnada.png"
    FALLBACK_COLOR = (150, 110, 255)


class BonusCasovaBrzda(ImageBonus):
    """Bonus - jedna Časová brzda (zpomalení nepřátel)"""
    BONUS_TYPE = "casova_brzda"
    IMAGE_PATH = "pict/bonus_casova_brzda.png"
    FALLBACK_COLOR = (64, 224, 208)


class BonusPruraznyLaser(ImageBonus):
    """Bonus - následující denní výstřely prorazí více nepřátel"""
    BONUS_TYPE = "prurazny_laser"
    IMAGE_PATH = "pict/bonus_prurazny_laser.png"
    FALLBACK_COLOR = (255, 105, 180)


class BonusExtraBaterie(ImageBonus):
    """Bonus - dvojnásobná baterie: v noci 2x víc shockwave vln"""
    BONUS_TYPE = "extra_baterie"
    IMAGE_PATH = "pict/bonus_extra_baterie.png"
    FALLBACK_COLOR = (80, 220, 120)


class BonusBuddy(ImageBonus):
    """Bonus - jeden Buddy (AI parťák, předmět do bočního panelu)"""
    BONUS_TYPE = "buddy"
    IMAGE_PATH = "pict/bonus_buddy_v2.png"
    FALLBACK_COLOR = (255, 150, 30)


class Decoy(arcade.Sprite):
    """Světelná návnada - blikající hologram LightBota.

    Vypadá jako hráč v okamžiku aktivace (koule, perimetr, dělo), jen má jinou barvu.
    Nepřátelé, kteří pronásledují hráče, jdou místo toho na něj. Je nehmotný.
    """

    COLOR = (170, 110, 255)  # Fialová (jako ikona návnady)

    def __init__(self, x: float, y: float, radius: int, perimeter_radius: int,
                 cannon_angle: float, cannon_length: float, second_cannon: bool,
                 duration: float):
        texture = soft_circle_texture(radius * 2, self.COLOR, outer_alpha=255)
        super().__init__(texture, center_x=x, center_y=y)
        self.perimeter_radius = perimeter_radius
        self.cannon_angle = cannon_angle
        self.cannon_length = cannon_length
        self.second_cannon = second_cannon
        self.duration = duration
        self.time_left = duration
        self.current_alpha = 255

    def update(self, delta_time: float = 1/60):
        self.time_left -= delta_time
        if self.time_left <= 0:
            self.remove_from_sprite_lists()
            return
        # Poblikávání; poslední sekundu bliká rychleji (varování, že končí)
        speed = 6 if self.time_left > 1.0 else 14
        wave = (math.sin((self.duration - self.time_left) * speed * 2 * math.pi) + 1) / 2
        self.current_alpha = int(70 + 170 * wave)
        self.alpha = self.current_alpha

    def draw_extras(self):
        """Perimetr a dělo(a) - stejně jako u hráče"""
        color = (*self.COLOR, self.current_alpha)
        arcade.draw_circle_outline(self.center_x, self.center_y, self.perimeter_radius, color, 2)
        if self.cannon_length <= 0:
            return
        angles = [self.cannon_angle]
        if self.second_cannon:
            angles.append(self.cannon_angle + 180)
        for angle in angles:
            rad = math.radians(angle)
            arcade.draw_line(
                self.center_x + self.perimeter_radius * math.cos(rad),
                self.center_y + self.perimeter_radius * math.sin(rad),
                self.center_x + (self.perimeter_radius + self.cannon_length) * math.cos(rad),
                self.center_y + (self.perimeter_radius + self.cannon_length) * math.sin(rad),
                color, 5
            )
