"""
LightBot - Torpedo Enemy
Nepřítel torpédo - inteligentní vyhledávání cílů (min nebo hráče)
"""
from .base_enemy import BaseEnemy
import math
from typing import Optional


class Torpedo(BaseEnemy):
    """Torpédo - inteligentní nepřítel vyhledávající miny nebo hráče"""
    
    # Konfigurace torpéda
    ENEMY_TYPE_NAME = "torpedo"
    GIF_PATH = None  # Načte se z game_config.yaml
    RADIUS = 10
    SPEED = 1.2
    ANIMATION_FRAME_DURATION = 0.12
    SCALE_MULTIPLIER = 3  # Zvětšeno o 50% (z 2 na 3)
    MOVEMENT_TYPE = "seeking"  # Nový typ - vyhledávací pohyb
    DIRECTION_CHANGE_TIME_RANGE = [0.5, 0.5]  # Každých 0.5s přehodnocuje cíl
    
    # Parametry otáčení
    MAX_ROTATION_SPEED = 120  # stupně za sekundu (rozumná rychlost otáčení)
    
    # Offset rotace sprite (protože přední část je nahoře na obrázku = 90°)
    SPRITE_ROTATION_OFFSET = 90
    
    def __init__(self, x: float, y: float, side_direction: Optional[int] = None, 
                 target_x: Optional[float] = None, target_y: Optional[float] = None):
        """
        Inicializuj torpédo
        
        Args:
            x, y: Počáteční pozice
            side_direction: Nepoužívá se pro torpédo
            target_x, target_y: Nepoužívá se (torpédo si vybírá cíl samo)
        """
        # Reference na seznamy (budou nastaveny z main.py)
        self.mine_list = None
        self.player = None
        
        # Aktuální cíl (None = hledá nový)
        self.current_target = None
        self.current_target_type = None  # "mine" nebo "player"
        
        # Aktuální směr pohybu (úhel v radiánech)
        self.movement_angle = 0
        
        super().__init__(x, y, side_direction, target_x, target_y)
    
    def _setup_movement(self, side_direction: Optional[int]):
        """Nastav pohyb pro torpédo - přepíše základní metodu"""
        # Začni s náhodným směrem
        # self.angle je již nastaven v BaseEnemy.__init__ jako náhodný
        # Převeď ho na radiány pro movement_angle (bez offsetu, protože offset je jen pro zobrazení)
        self.movement_angle = math.radians(-self.angle)  # Záporně kvůli Arcade konvenci
        
        self.change_x = math.cos(self.movement_angle) * self.SPEED
        self.change_y = math.sin(self.movement_angle) * self.SPEED
        
        # Nastav správnou vizuální rotaci sprite s offsetem
        self.angle = -math.degrees(self.movement_angle) + self.SPRITE_ROTATION_OFFSET
        
        # Časovač pro aktualizaci cíle
        self.movement_timer = 0
        self.direction_change_time = self.DIRECTION_CHANGE_TIME_RANGE[0]
    
    def find_closest_mine(self):
        """
        Najdi nejbližší minu
        
        Returns:
            Nejbližší mina nebo None pokud žádná není
        """
        if not self.mine_list or len(self.mine_list) == 0:
            return None
        
        closest_mine = None
        closest_distance = float('inf')
        
        for mine in self.mine_list:
            dx = mine.center_x - self.center_x
            dy = mine.center_y - self.center_y
            distance = math.sqrt(dx**2 + dy**2)
            
            if distance < closest_distance:
                closest_distance = distance
                closest_mine = mine
        
        return closest_mine
    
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
        
        Matematika:
        1. Vypočítej rozdíl úhlů (delta)
        2. Normalizuj do rozsahu [-π, π] (nejkratší cesta)
        3. Omez maximální rychlost otáčení
        4. Aplikuj změnu
        
        Args:
            target_angle: Cílový úhel (radiány)
            delta_time: Časový krok (sekundy)
            
        Returns:
            Nový úhel pohybu (radiány)
        """
        # 1. Vypočítej rozdíl úhlů
        angle_diff = target_angle - self.movement_angle
        
        # 2. Normalizuj do rozsahu [-π, π] (nejkratší cesta)
        # Pokud je rozdíl větší než π, otáčíme se opačným směrem
        while angle_diff > math.pi:
            angle_diff -= 2 * math.pi
        while angle_diff < -math.pi:
            angle_diff += 2 * math.pi
        
        # 3. Omez maximální rychlost otáčení
        max_rotation = math.radians(self.MAX_ROTATION_SPEED) * delta_time
        
        if abs(angle_diff) <= max_rotation:
            # Můžeme se otočit přímo k cíli
            return target_angle
        else:
            # Otočíme se jen o maximální povolenou hodnotu
            if angle_diff > 0:
                return self.movement_angle + max_rotation
            else:
                return self.movement_angle - max_rotation
    
    def update_seeking_behavior(self, delta_time: float):
        """
        Aktualizuj vyhledávací chování
        
        Logika:
        1. Najdi nejbližší minu
        2. Pokud není mina, jdi na hráče
        3. Plynule otoč směrem k cíli
        4. Aktualizuj rychlost pohybu
        """
        # 1. Kontrola časovače pro přehodnocení cíle
        self.movement_timer += delta_time
        
        should_reevaluate = False
        if self.movement_timer >= self.direction_change_time:
            self.movement_timer = 0
            should_reevaluate = True
        
        # 2. Kontrola, zda aktuální cíl (mina) ještě existuje
        if self.current_target_type == "mine":
            if self.current_target not in self.mine_list:
                self.current_target = None
                should_reevaluate = True
        
        # Návnada se objevila / zmizela -> hned přehodnoť cíl "hráč"
        if self.current_target_type == "player" and self.current_target is not self.chase_target():
            should_reevaluate = True

        # 3. Najdi cíl
        target_x = None
        target_y = None
        
        if should_reevaluate or self.current_target is None:
            # Zkus najít nejbližší minu
            closest_mine = self.find_closest_mine()
            
            if closest_mine:
                self.current_target = closest_mine
                self.current_target_type = "mine"
                target_x = closest_mine.center_x
                target_y = closest_mine.center_y
            elif self.chase_target():
                # Žádná mina → jdi na hráče (nebo na návnadu)
                target = self.chase_target()
                self.current_target = target
                self.current_target_type = "player"
                target_x = target.center_x
                target_y = target.center_y
        else:
            # Použij aktuální cíl
            if self.current_target:
                target_x = self.current_target.center_x
                target_y = self.current_target.center_y
        
        # 4. Pokud máme cíl, otoč se k němu
        if target_x is not None and target_y is not None:
            target_angle = self.calculate_angle_to_target(target_x, target_y)
            self.movement_angle = self.smooth_rotate_towards(target_angle, delta_time)
            
            # 5. Aktualizuj rychlost podle směru
            self.change_x = math.cos(self.movement_angle) * self.SPEED
            self.change_y = math.sin(self.movement_angle) * self.SPEED
            
            # 6. Aktualizuj vizuální rotaci sprite
            # Přední část torpéda je nahoře na obrázku (90°), proto přičítáme offset
            self.angle = -math.degrees(self.movement_angle) + self.SPRITE_ROTATION_OFFSET
    
    def update(self, delta_time: float = 1/60):
        """
        Update pozice a vyhledávacího chování
        
        Přepíše základní update metodu
        """
        # Aktualizuj animaci (ze základní třídy)
        if self.animation_textures and len(self.animation_textures) > 1 and not self.exploding:
            self.animation_timer += delta_time
            if self.animation_timer >= self.ANIMATION_FRAME_DURATION:
                self.animation_timer = 0
                self.current_frame = (self.current_frame + 1) % len(self.animation_textures)
                self.texture = self.animation_textures[self.current_frame]
        
        # Pokud exploduje, blikej a zmiz
        if self.exploding:
            self.explode_timer += delta_time
            
            # Blikání (každých 0.05s - rychlejší)
            if int(self.explode_timer * 20) % 2 == 0:
                self.visible = True
            else:
                self.visible = False
            
            # Po 0.3s zmiz
            if self.explode_timer > 0.5:
                self.remove_from_sprite_lists()
            return
        
        # Aktualizuj vyhledávací chování
        self.update_seeking_behavior(delta_time)
        
        # Pohyb
        self.center_x += self.change_x * BaseEnemy.TIME_SCALE
        self.center_y += self.change_y * BaseEnemy.TIME_SCALE
        
        # Wraparound (ze základní třídy)
        if self.center_x < -self.RADIUS:
            self.center_x = self.SCREEN_WIDTH + self.RADIUS
        elif self.center_x > self.SCREEN_WIDTH + self.RADIUS:
            self.center_x = -self.RADIUS
        
        if self.center_y < -self.RADIUS:
            self.center_y = self.SCREEN_HEIGHT + self.RADIUS
        elif self.center_y > self.SCREEN_HEIGHT + self.RADIUS:
            self.center_y = -self.RADIUS

