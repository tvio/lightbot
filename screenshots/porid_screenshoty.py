"""Screenshoty LightBotu: simuluje hru (autopilot) a v pravé chvíle uloží snímek okna.

uv run python screenshots/porid_screenshoty.py screenshots

Robot je nesmrtelný, střílí sám, HUD ladění je vypnutý a nic se neposílá do online high score.
"""
import math
import os
import random
import sys

OUT = os.path.abspath(sys.argv[1])
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pyglet
pyglet.options.audio = ("silent",)

import arcade
import highscore

# Nic neposílat online, nic neukládat
highscore.add_score = lambda *a, **k: None
highscore.refresh_online = lambda: None

import main as M

M.DEBUG_HUD = False
arcade.get_fps = lambda *a, **k: 60.0  # Simulace neběží v reálném čase
M.Game.robot_hits = lambda self, *a, **k: ([], [])  # Nesmrtelný robot (i buddy)

random.seed(7)
game = M.Game()
game.name_entry.active = False
game.menu.visible = False

W, H = M.SCREEN_WIDTH, M.SCREEN_HEIGHT
DT = 1 / 60
t = 0.0
taken = set()


def step():
    global t
    t += DT
    # Robot krouží kolem středu
    x = W / 2 + 160 * math.sin(t * 0.35)
    y = H / 2 + 110 * math.sin(t * 0.5)
    game.on_mouse_motion(x, y, 0, 0)
    enemies = [e for e in game.enemy_list if not e.exploding]
    if enemies:
        px, py = game.player.center_x, game.player.center_y
        near = min(enemies, key=lambda e: (e.center_x - px) ** 2 + (e.center_y - py) ** 2)
        dist = math.hypot(near.center_x - px, near.center_y - py)
        game.cannon_angle = math.degrees(math.atan2(near.center_y - py, near.center_x - px))
        if game.is_day and game.can_fire_laser():
            game.on_mouse_press(x, y, arcade.MOUSE_BUTTON_LEFT, 0)
        elif not game.is_day and game.night_amount >= 1.0 and not game.shockwave_active and dist < 140:
            game.on_mouse_press(x, y, arcade.MOUSE_BUTTON_LEFT, 0)
    if random.random() < 0.01:
        game.on_mouse_press(x, y, arcade.MOUSE_BUTTON_RIGHT, 0)
    game.on_update(DT)


def frame(save_as=None):
    game.clear()
    game.on_draw()
    if save_as:
        img = arcade.get_image(0, 0, W, H)
        path = os.path.join(OUT, save_as)
        img.convert("RGB").save(path)
        print(f"SNÍMEK {save_as}: t={t:.1f}s, nepřátel {len(game.enemy_list)}, den={game.is_day}")
        taken.add(save_as)
    game.flip()
    game.dispatch_events()


def run_until(cond, max_t, name=None):
    """Simuluj, dokud cond() neplatí (nebo do max_t), pak volitelně ulož snímek"""
    n = 0
    while t < max_t and not cond():
        step()
        n += 1
        if n % 6 == 0:
            frame()
    frame(name)


alive = lambda: len([e for e in game.enemy_list if not e.exploding])

# 1) Den - frej: první vlny, laser svítí, hodně nepřátel a výbuchů
def near_robot(r):
    px, py = game.player.center_x, game.player.center_y
    return sum(1 for e in game.enemy_list if not e.exploding
               and math.hypot(e.center_x - px, e.center_y - py) < r)


run_until(lambda: t > 5 and game.laser_active and near_robot(450) >= 28, 28, "1_den.png")

# 2) Noc - po setmění počkej na nepřátele kolem robota a odpal shockwave
def near_robot(r):
    px, py = game.player.center_x, game.player.center_y
    return sum(1 for e in game.enemy_list if not e.exploding
               and math.hypot(e.center_x - px, e.center_y - py) < r)


run_until(lambda: game.night_amount >= 1.0 and t > 40 and near_robot(260) >= 12, 55)
print(f"DEBUG: noc t={t:.1f}, kolem robota {near_robot(260)}, baterie {game.player.shockwave_charges}")
game.player.shockwave_charges = max(1, game.player.shockwave_charges)
game.shockwave_active = False
game.activate_shockwave()
run_until(lambda: game.shockwave_radius_current > 0.6 * game.current_shockwave_radius, t + 3, "2_noc.png")

# 3) Velcí nepřátelé - ráno pošli pancéřníky, berany, hada a průdiče
run_until(lambda: game.is_day and game.night_amount <= 0.0, 75)
for kind, count in [("pancernik", 3), ("beran", 2), ("snake", 2), ("prudic", 2)]:
    for _ in range(count):
        game.spawn_enemy(kind)
start = t
big = (M.Pancernik, M.Beran, M.Snake, M.Prudic)


def big_on_screen():
    return sum(1 for e in game.enemy_list if isinstance(e, big) and not e.exploding
               and 80 < e.center_x < W - 80 and 80 < e.center_y < H - 80)


run_until(lambda: t > start + 3 and big_on_screen() >= 6, start + 12, "3_velci_nepratele.png")

# 4) Světelná atomová bomba - počkej na hodně nepřátel, odpal, snímek v polovině vlny
run_until(lambda: alive() > 50, t + 20)
game.light_bomb_count = max(1, game.light_bomb_count)
game.activate_light_bomb()
run_until(lambda: game.light_bomb_timer >= M.LIGHT_BOMB_ANIMATION_DURATION * 0.4, t + 5,
          "4_svetelna_bomba.png")

print("HOTOVO", sorted(taken))
game.close()
