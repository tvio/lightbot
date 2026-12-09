# Výkon v Arcade – co je drahé a co ne

Rozpočet jednoho snímku při 60 Hz je **16,6 ms**. Měřeno 12/2026: 81 nepřátel, 10 min.

## Princip

- Python je pomalý. Každé volání arcade jde přes Python, pak pyglet, pak ctypes a nakonec OpenGL.
- **`SpriteList.draw()` je levné.** Všechny sprity jdou na grafickou kartu najednou jedním příkazem,
  takže 80 nepřátel stojí skoro jako jeden.
- **Funkce `arcade.draw_*` jsou drahé.** Každé volání počítá geometrii v Pythonu, posílá ji
  na kartu a čeká na ni. Rozhoduje tedy **počet těchto volání za snímek**, ne počet
  objektů ani rozlišení.
- Když snímek nestihne 16,6 ms, VSync ho ukáže až v dalším obnovení monitoru. FPS pak
  přeskakuje mezi 60 a 30, což je vidět jako škubání. Vstup (myš, kolečko) se zpracuje až
  mezi snímky, takže dlouhé snímky znamenají i zpožděnou reakci.

## Pravidla pro tento projekt

1. **Nepoužívat `arcade.draw_text()` v `on_draw`.** Jedno volání stojí ~0,4 ms
   (sdílený objekt textu se pokaždé znovu sází). Místo toho použít `self.hud.draw("klic", ...)`
   (`HudText` v `infrastruktura.py`). Ten drží vlastní `arcade.Text` pro každý text a přepočítá
   ho jen při změně (~0,02 ms).
2. **Nevyrábět textury za běhu.** Každá nová `Texture` si z pixelů v Pythonu počítá
   kolizní obrys (hit box), i když se kolize nikdy nepoužijí (např. blikání výbuchu).
   Kruhové textury brát z `soft_circle_texture()` v `infrastruktura.py` (cache),
   ostatní načíst jednou do cache třídy.
3. **Neměnné tvary sestavit jednou** do `arcade.shape_list.ShapeElementList`
   (viz boční panel předmětů). `draw_polygon_filled` každý snímek znovu rozkládá
   mnohoúhelník na trojúhelníky.
4. **Spatial hash jen pro velké, statické seznamy.** Pro pár min nebo pro pohyblivé
   nepřátele je dražší než prosté porovnání, proto je všude vypnutý.
5. Pohyb nepřátel je zatím počítaný „za snímek“ (`change_x`), ne podle `delta_time`. Při poklesu
   FPS se proto hra zpomalí (had už `delta_time` používá).

## Naměřeno před úpravou (12/2026)

| Položka | Čas na snímek |
|---|---|
| texty HUD (19× `draw_text`) | ~6 ms |
| panel předmětů (`draw_polygon_filled`) | 1–2 ms |
| kolize nepřátelé × miny přes spatial hash | 1–2 ms |
| pohyb všech nepřátel | ~1,5 ms |
| vykreslení všech spritů | < 1 ms |
| výbuchy (nová textura každý snímek) | +15–80 ms ve špičce |
