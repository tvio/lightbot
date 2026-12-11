"""
LightBot - Infrastrukturní funkce
Sdílené funkce pro manipulaci s animacemi, kolizemi a jinými utility
"""
import arcade
import math
from typing import Tuple, Optional, Dict, List


# ============================================================================
# VÝKON: cache textur a textů
# ============================================================================

_soft_circle_cache: Dict[tuple, arcade.Texture] = {}


def soft_circle_texture(diameter: int, color, outer_alpha: int = 255) -> arcade.Texture:
    """Kruhová textura vyrobená jen jednou pro danou velikost a barvu.

    Arcade při vytvoření každé nové textury počítá z pixelů obrázku její kolizní
    obrys (hit box) - v Pythonu, pixel po pixelu. Vyrábět texturu v každém snímku
    (např. blikání výbuchu) je proto velmi drahé, i když se kolize nikdy nepoužijí.
    """
    key = (int(diameter), tuple(color), outer_alpha)
    texture = _soft_circle_cache.get(key)
    if texture is None:
        texture = arcade.make_soft_circle_texture(int(diameter), color, outer_alpha=outer_alpha)
        _soft_circle_cache[key] = texture
    return texture


_radial_glow_cache: Dict[tuple, arcade.Texture] = {}


def radial_glow_texture(radius: int, color, center_alpha: int) -> arcade.Texture:
    """Měkká kruhová záře (průhlednost klesá od středu k okraji), vyrobená jen jednou.

    Hit box se počítá jen jako obdélník - záře se nikdy nekontroluje na kolize.
    """
    key = (int(radius), tuple(color), int(center_alpha))
    texture = _radial_glow_cache.get(key)
    if texture is None:
        from PIL import Image
        size = int(radius) * 2
        r, g, b = color[:3]
        alpha_values = []
        for y in range(size):
            for x in range(size):
                t = math.hypot(x + 0.5 - radius, y + 0.5 - radius) / radius
                alpha_values.append(int(center_alpha * (1 - t) ** 1.5) if t < 1 else 0)
        image = Image.new("RGBA", (size, size), (r, g, b, 0))
        alpha = Image.new("L", (size, size))
        alpha.putdata(alpha_values)
        image.putalpha(alpha)
        texture = arcade.Texture(image, hit_box_algorithm=arcade.hitbox.algo_bounding_box,
                                 hash=f"radial_glow_{key}")
        _radial_glow_cache[key] = texture
    return texture


class HudText:
    """Náhrada za arcade.draw_text() pro texty, které se kreslí každý snímek.

    arcade.draw_text() sdílí jeden objekt textu pro všechna volání se stejnou
    velikostí písma a zarovnáním, takže ho v každém snímku znovu sází (~0.4 ms
    na volání). Tady má každý text vlastní arcade.Text a přepočítá se jen tehdy,
    když se opravdu změní obsah, pozice nebo barva.

    Použití: self.hud.draw("skore", f"Skóre: {s}", x, y, barva, 16, anchor_x="left")
    Klíč musí být pro každé místo v kódu jiný; ostatní parametry (anchor, bold...)
    se berou z prvního volání.
    """

    def __init__(self):
        self._labels: Dict[str, arcade.Text] = {}
        self._state: Dict[str, tuple] = {}

    def draw(self, key: str, text, x: float, y: float, color, font_size: float = 12, **kwargs):
        text = str(text)
        label = self._labels.get(key)
        if label is None:
            label = arcade.Text(text, x, y, color, font_size, **kwargs)
            self._labels[key] = label
            self._state[key] = (text, x, y, color)
        else:
            old_text, old_x, old_y, old_color = self._state[key]
            if text != old_text:
                label.text = text
            if x != old_x or y != old_y:
                label.position = (x, y)
            if color != old_color:
                label.color = color
            self._state[key] = (text, x, y, color)
        label.draw()


def load_sprite_sheet(png_path: str, sprite_width: int, sprite_height: int, 
                     columns: int, rows: int, margin: int = 0) -> Tuple[Optional[List], Optional[int]]:
    """
    Načte animační textury z PNG sprite sheetu pomocí vestavěné funkce Arcade.
    
    Používá arcade.SpriteSheet a get_texture_grid() - oficiální API Arcade 3.x pro načítání sprite sheetů.
    Dokumentace: https://api.arcade.academy/en/stable/api_docs/api/texture.html#arcade.SpriteSheet
    
    Args:
        png_path: Cesta k PNG souboru (např. "pict/prudicV2.png")
        sprite_width: Šířka jednoho sprite v pixelech (0 = automaticky z obrázku)
        sprite_height: Výška jednoho sprite v pixelech (0 = automaticky z obrázku)
        columns: Počet sloupců v sprite sheetu
        rows: Počet řádků v sprite sheetu
        margin: Margin na okrajích obrázku (v pixelech) - použije se pro všechny okraje (left, right, bottom, top)
    
    Returns:
        Tuple (textures_list, base_texture_size) nebo (None, None) pokud se nepodaří
    """
    try:
        import os
        from PIL import Image
        
        # Zkontroluj, jestli soubor existuje
        if not os.path.exists(png_path):
            print(f"CHYBA: Sprite sheet soubor neexistuje: {png_path}")
            return None, None
        
        # Načti obrázek pro výpočet velikosti
        img = Image.open(png_path)
        img_width, img_height = img.size
        
        # Pokud není zadána velikost spritů, automaticky ji vypočítej z velikosti obrázku
        # S ohledem na margin: celková šířka = 2*margin + columns*sprite_width + (columns-1)*margin
        # Zjednodušeně: sprite_width = (img_width - 2*margin - (columns-1)*margin) / columns
        # = (img_width - margin*(columns+1)) / columns
        if sprite_width == 0 or sprite_height == 0:
            print(f"DEBUG: Velikost obrázku: {img_width}x{img_height} px, columns={columns}, rows={rows}, margin={margin}")
            
            if sprite_width == 0:
                sprite_width = (img_width - margin * (columns + 1)) // columns
            if sprite_height == 0:
                sprite_height = (img_height - margin * (rows + 1)) // rows
            print(f"Automaticky vypočítaná velikost spritů: {sprite_width}x{sprite_height} px (z obrázku {img_width}x{img_height} px)")
        
        # Ověř, že velikost spritů je větší než 0
        if sprite_width <= 0 or sprite_height <= 0:
            raise ValueError(f"Neplatná velikost spritů: {sprite_width}x{sprite_height} px")
        
        # Vypočítej celkový počet spritů
        count = columns * rows
        
        print(f"DEBUG: Načítám sprite sheet s parametry: size=({sprite_width}, {sprite_height}), columns={columns}, count={count}, margin={margin}")
        
        # V Arcade 3.x: Načti sprite sheet a použij get_texture_grid()
        # Margin tuple: (left, right, bottom, top) - všechny hodnoty se vztahují k okrajům obrázku
        sprite_sheet = arcade.SpriteSheet(png_path)
        
        textures = sprite_sheet.get_texture_grid(
            size=(sprite_width, sprite_height),
            columns=columns,
            count=count,
            margin=(margin, margin, margin, margin)  # (left, right, bottom, top) - stejný margin pro všechny okraje
        )
        
        if textures and len(textures) > 0:
            print(f"Úspěšně načteno {len(textures)} textur ze sprite sheetu: {png_path}")
            # Zjisti základní velikost (použijeme pro škálování)
            test_texture = textures[0]
            print(f"DEBUG: Velikost první textury: {test_texture.width}x{test_texture.height} px")
            base_size = max(test_texture.width, test_texture.height)
            if base_size == 0:
                print(f"VAROVÁNÍ: Textury mají nulovou velikost!")
            return textures, base_size
        else:
            raise ValueError(f"Žádné sprites v sprite sheetu: {png_path}")
    except Exception as e:
        print(f"Nelze načíst sprite sheet: {png_path} - {e}")
        import traceback
        traceback.print_exc()
        return None, None


def load_enemy_animations(gif_path: str) -> Tuple[Optional[List], Optional[int]]:
    """
    Načte animační textury z GIF souboru a uloží do cache (singleton pattern).
    
    Args:
        gif_path: Cesta k GIF souboru (např. "pict/crab-red.gif")
    
    Returns:
        Tuple (textures_list, base_texture_size) nebo (None, None) pokud se nepodaří
    """
    try:
        from PIL import Image
        import io
        
        gif_image = Image.open(gif_path)
        textures = []
        frame_count = 0
        
        # Extrahuj všechny framy z GIFu
        try:
            while True:
                gif_image.seek(frame_count)
                
                # Konvertuj na RGBA pokud není
                if gif_image.mode != 'RGBA':
                    frame_img = gif_image.convert('RGBA')
                else:
                    frame_img = gif_image.copy()
                
                # Ulož do BytesIO
                img_bytes = io.BytesIO()
                frame_img.save(img_bytes, format='PNG')
                img_bytes.seek(0)
                
                # Načti jako texture v Arcade
                texture = arcade.load_texture(img_bytes)
                textures.append(texture)
                
                frame_count += 1
        except EOFError:
            pass
        
        if textures:
            # Zjisti základní velikost (použijeme pro škálování)
            test_texture = textures[0]
            base_size = max(test_texture.width, test_texture.height)
            return textures, base_size
        else:
            raise ValueError(f"Žádné framy v GIFu: {gif_path}")
    except Exception as e:
        print(f"Nelze načíst GIF: {gif_path} - {e}")
        return None, None


def find_laser_collision_with_enemies(
    laser_start_x: float,
    laser_start_y: float,
    laser_end_x: float,
    laser_end_y: float,
    enemy_list: arcade.SpriteList,
    enemy_radius: float,
    debug: bool = False
) -> Tuple[bool, float, float, Optional[arcade.Sprite]]:
    """
    Najde nejbližší kolizi laseru s nepřáteli pomocí matematického výpočtu průsečíku přímky s kruhem.
    
    Args:
        laser_start_x, laser_start_y: Začátek laseru
        laser_end_x, laser_end_y: Konec laseru
        enemy_list: SpriteList s nepřáteli
        enemy_radius: Poloměr nepřítele (fallback)
        debug: Pokud True, vypisuj debug informace
    
    Returns:
        Tuple (hit, collision_x, collision_y, enemy_sprite) nebo (False, 0, 0, None)
    """
    # Směrový vektor laseru
    dx = laser_end_x - laser_start_x
    dy = laser_end_y - laser_start_y
    laser_length = math.sqrt(dx * dx + dy * dy)
    
    if laser_length < 1:
        return False, 0, 0, None
    
    # Normalizovaný směrový vektor
    dir_x = dx / laser_length
    dir_y = dy / laser_length
    
    closest_hit = None
    closest_t = laser_length  # Parametr t pro nejbližší průsečík
    
    for enemy in enemy_list:
        if hasattr(enemy, 'exploding') and enemy.exploding:
            continue
        
        # Vizuální poloměr nepřítele (RADIUS * SCALE_MULTIPLIER)
        base_radius = getattr(enemy, 'RADIUS', enemy_radius)
        scale_multiplier = getattr(enemy, 'SCALE_MULTIPLIER', 1)
        visual_radius = base_radius * scale_multiplier
        
        # Vektor od začátku laseru k středu nepřítele
        to_enemy_x = enemy.center_x - laser_start_x
        to_enemy_y = enemy.center_y - laser_start_y
        
        # Projekce na směr laseru (nejbližší bod na přímce k nepříteli)
        t_closest = to_enemy_x * dir_x + to_enemy_y * dir_y
        
        # Nejbližší bod na přímce laseru
        closest_x = laser_start_x + t_closest * dir_x
        closest_y = laser_start_y + t_closest * dir_y
        
        # Vzdálenost od nejbližšího bodu k středu nepřítele
        dist_to_center = math.sqrt(
            (closest_x - enemy.center_x) ** 2 + 
            (closest_y - enemy.center_y) ** 2
        )
        
        # Pokud je vzdálenost menší než poloměr, laser protíná kruh
        if dist_to_center <= visual_radius:
            # Vypočítej přesný bod průsečíku (vstupní bod do kruhu)
            # Použijeme Pythagorovu větu: half_chord = sqrt(r² - d²)
            half_chord = math.sqrt(visual_radius ** 2 - dist_to_center ** 2)
            
            # Bod vstupu laseru do kruhu (bližší průsečík)
            t_hit = t_closest - half_chord
            
            # Kontrola, že průsečík je na úsečce laseru (t >= 0 a t <= laser_length)
            if t_hit >= 0 and t_hit <= laser_length:
                if t_hit < closest_t:
                    closest_t = t_hit
                    collision_x = laser_start_x + t_hit * dir_x
                    collision_y = laser_start_y + t_hit * dir_y
                    closest_hit = (collision_x, collision_y, enemy)
                    
                    if debug:
                        print(f"[DEBUG] Hit {enemy.ENEMY_TYPE_NAME} at ({collision_x:.1f}, {collision_y:.1f}), t={t_hit:.1f}, visual_radius={visual_radius}")
    
    if closest_hit:
        return True, closest_hit[0], closest_hit[1], closest_hit[2]
    
    return False, 0, 0, None


def find_laser_hits(
    laser_start_x: float,
    laser_start_y: float,
    laser_end_x: float,
    laser_end_y: float,
    enemy_list: arcade.SpriteList,
    max_hits: int = 1
) -> List[Tuple[float, float, arcade.Sprite]]:
    """
    Najde až max_hits nejbližších zásahů laseru (pro Průrazný laser).

    Stejná matematika jako find_laser_collision_with_enemies (průsečík přímky s kruhem),
    jen vrací víc zásahů seřazených od nejbližšího.

    Returns:
        Seznam (collision_x, collision_y, enemy) - nejbližší první, nejvýš max_hits položek
    """
    dx = laser_end_x - laser_start_x
    dy = laser_end_y - laser_start_y
    laser_length = math.sqrt(dx * dx + dy * dy)
    if laser_length < 1:
        return []

    dir_x = dx / laser_length
    dir_y = dy / laser_length

    hits = []  # (t, enemy)
    for enemy in enemy_list:
        if getattr(enemy, 'exploding', False):
            continue
        visual_radius = getattr(enemy, 'RADIUS', 15) * getattr(enemy, 'SCALE_MULTIPLIER', 1)

        to_enemy_x = enemy.center_x - laser_start_x
        to_enemy_y = enemy.center_y - laser_start_y
        t_closest = to_enemy_x * dir_x + to_enemy_y * dir_y

        closest_x = laser_start_x + t_closest * dir_x
        closest_y = laser_start_y + t_closest * dir_y
        dist_sq = (closest_x - enemy.center_x) ** 2 + (closest_y - enemy.center_y) ** 2

        if dist_sq <= visual_radius ** 2:
            t_hit = t_closest - math.sqrt(visual_radius ** 2 - dist_sq)
            if 0 <= t_hit <= laser_length:
                hits.append((t_hit, enemy))

    hits.sort(key=lambda h: h[0])
    return [(laser_start_x + t * dir_x, laser_start_y + t * dir_y, enemy)
            for t, enemy in hits[:max_hits]]


def calculate_laser_end(
    start_x: float,
    start_y: float,
    angle_rad: float,
    screen_width: int,
    screen_height: int
) -> Tuple[float, float]:
    """
    Spočítá, kde laser narazí na okraj obrazovky.
    
    Args:
        start_x, start_y: Počáteční pozice laseru
        angle_rad: Úhel laseru v radiánech
        screen_width, screen_height: Rozměry obrazovky
    
    Returns:
        Tuple (end_x, end_y) - pozice konce laseru na okraji
    """
    # Směrový vektor
    dx = math.cos(angle_rad)
    dy = math.sin(angle_rad)
    
    # Najdi průsečíky se všemi 4 hranami obrazovky
    t_values = []
    
    # Pravá hrana (x = screen_width)
    if dx > 0:
        t = (screen_width - start_x) / dx
        t_values.append(t)
    # Levá hrana (x = 0)
    elif dx < 0:
        t = -start_x / dx
        t_values.append(t)
    
    # Horní hrana (y = screen_height)
    if dy > 0:
        t = (screen_height - start_y) / dy
        t_values.append(t)
    # Dolní hrana (y = 0)
    elif dy < 0:
        t = -start_y / dy
        t_values.append(t)
    
    # Vyber nejmenší kladné t (nejbližší průsečík)
    if t_values:
        t = min(t for t in t_values if t > 0)
        end_x = start_x + t * dx
        end_y = start_y + t * dy
        return end_x, end_y
    
    # Fallback (nemělo by nastat)
    return start_x + 1000 * dx, start_y + 1000 * dy


# ============================================================================
# Přesná kolize s hráčem - podle viditelných pixelů
# ============================================================================
# Hit box z arcade je osmiúhelník kolem celého obrázku: u hvězdy, kraba s nohama
# apod. pokrývá i prázdná místa, takže hráč umíral, aniž by se čehokoli dotkl.
# Tady se kontrolují jen neprůhledné pixely aktuálního snímku (s rotací a škálou).

PIXEL_ALPHA_THRESHOLD = 64    # Od jaké neprůhlednosti je pixel "vidět" (0-255)
PIXEL_SAMPLE_SPACING = 2.0    # Rozestup vzorků na obrazovce v pixelech

# (id textury, krok) -> (textura, [(x, y) v pixelech textury od středu, y nahoru], max. poloměr)
_opaque_points_cache: Dict[tuple, tuple] = {}


def _opaque_points(texture: arcade.Texture, step: int) -> Tuple[List[Tuple[float, float]], float]:
    """Neprůhledné pixely textury (každý step-tý), spočítané jen jednou"""
    key = (id(texture), step)
    cached = _opaque_points_cache.get(key)
    if cached is not None and cached[0] is texture:
        return cached[1], cached[2]

    image = texture.image
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    alpha = image.getchannel("A").load()
    width, height = image.size
    half_w, half_h = width / 2, height / 2
    points = []
    max_radius = 0.0
    for y in range(step // 2, height, step):
        for x in range(step // 2, width, step):
            if alpha[x, y] >= PIXEL_ALPHA_THRESHOLD:
                local_x = x + 0.5 - half_w
                local_y = half_h - (y + 0.5)  # Obrázek má y dolů, svět nahoru
                points.append((local_x, local_y))
                max_radius = max(max_radius, math.hypot(local_x, local_y))

    _opaque_points_cache[key] = (texture, points, max_radius)
    return points, max_radius


def _sprite_frame(sprite: arcade.Sprite):
    """Viditelné body sprite + převod světové souřadnice do jeho (otočeného) rámce.

    Body jsou už vynásobené škálou, takže vzdálenosti vychází v pixelech obrazovky.
    """
    scale_x, scale_y = sprite.scale_x, sprite.scale_y
    max_scale = max(abs(scale_x), abs(scale_y), 1e-6)
    step = max(1, int(PIXEL_SAMPLE_SPACING / max_scale))
    points, max_radius = _opaque_points(sprite.texture, step)

    # Stejná rotace jako arcade hit box (úhel sprite je ve směru hodinových ručiček)
    rad = math.radians(sprite.angle)
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    center_x, center_y = sprite.center_x, sprite.center_y

    def to_local(x: float, y: float) -> Tuple[float, float]:
        dx, dy = x - center_x, y - center_y
        return dx * cos_a - dy * sin_a, dx * sin_a + dy * cos_a

    return points, scale_x, scale_y, max_radius * max_scale, to_local


def sprite_touches_circle(sprite: arcade.Sprite, x: float, y: float, radius: float) -> bool:
    """Dotýká se viditelná část sprite kruhu (x, y, radius)?"""
    points, scale_x, scale_y, reach, to_local = _sprite_frame(sprite)
    if math.hypot(x - sprite.center_x, y - sprite.center_y) > reach + radius:
        return False  # Rychlé vyřazení - kruh je mimo dosah obrázku
    local_x, local_y = to_local(x, y)
    radius_sq = radius * radius
    for px, py in points:
        dx = px * scale_x - local_x
        dy = py * scale_y - local_y
        if dx * dx + dy * dy < radius_sq:
            return True
    return False


def sprite_touches_segment(sprite: arcade.Sprite, x1: float, y1: float,
                           x2: float, y2: float, half_width: float) -> bool:
    """Dotýká se viditelná část sprite úsečky (x1, y1)-(x2, y2) o tloušťce 2*half_width?"""
    points, scale_x, scale_y, reach, to_local = _sprite_frame(sprite)

    # Rychlé vyřazení - nejbližší bod úsečky ke středu sprite je mimo dosah obrázku
    seg_x, seg_y = x2 - x1, y2 - y1
    length_sq = seg_x * seg_x + seg_y * seg_y
    if length_sq == 0:
        return sprite_touches_circle(sprite, x1, y1, half_width)
    t = max(0.0, min(1.0, ((sprite.center_x - x1) * seg_x + (sprite.center_y - y1) * seg_y) / length_sq))
    if math.hypot(x1 + t * seg_x - sprite.center_x, y1 + t * seg_y - sprite.center_y) > reach + half_width:
        return False

    # Úsečka v rámci sprite (rotace zachovává vzdálenosti)
    ax, ay = to_local(x1, y1)
    bx, by = to_local(x2, y2)
    abx, aby = bx - ax, by - ay
    half_width_sq = half_width * half_width
    for px, py in points:
        qx = px * scale_x - ax
        qy = py * scale_y - ay
        t = max(0.0, min(1.0, (qx * abx + qy * aby) / length_sq))
        dx, dy = qx - t * abx, qy - t * aby
        if dx * dx + dy * dy < half_width_sq:
            return True
    return False
