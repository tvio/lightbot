"""
Menu systém pro LightBot
Parametrizované třídy pro herní menu
"""
import math
import time
import arcade
from typing import List, Tuple, Optional, Callable, Dict


class NameEntry:
    """Okno pro zadání jména hráče (při startu hry).

    Předvyplněné jméno je "označené": první napsaný znak ho celé nahradí,
    Backspace maže po znacích. Jméno se píše velkými písmeny.
    """

    BOX_WIDTH = 620
    BOX_HEIGHT = 260
    BACKGROUND_COLOR = (20, 20, 40, 240)
    TITLE_COLOR = (255, 215, 0)
    NAME_COLOR = (255, 255, 255)
    PREFILL_COLOR = (150, 200, 255)  # Předvyplněné (označené) jméno
    HINT_COLOR = (150, 150, 150)

    def __init__(self, screen_width: int, screen_height: int, prefill: str = "",
                 max_length: int = 12):
        self.active = True
        self.max_length = max_length
        self.name = prefill.upper()[:max_length]
        self.prefilled = bool(self.name)

        cx, cy = screen_width // 2, screen_height // 2
        self.left = cx - self.BOX_WIDTH // 2
        self.right = cx + self.BOX_WIDTH // 2
        self.bottom = cy - self.BOX_HEIGHT // 2
        self.top = cy + self.BOX_HEIGHT // 2
        self.field_left = cx - 220
        self.field_right = cx + 220
        self.field_y = cy - 5

        self.title_text = arcade.Text("ZADEJ JMÉNO", cx, self.top - 50, self.TITLE_COLOR, 30,
                                      anchor_x="center", anchor_y="center", bold=True)
        self.name_text = arcade.Text("", cx, self.field_y, self.NAME_COLOR, 28,
                                     anchor_x="center", anchor_y="center", bold=True)
        self.hint_text = arcade.Text("Piš jméno  ·  Backspace: smazat  ·  Enter: hrát",
                                     cx, self.bottom + 40, self.HINT_COLOR, 14,
                                     anchor_x="center", anchor_y="center")
        self._sync_text()

    def _sync_text(self):
        self.name_text.text = self.name
        self.name_text.color = self.PREFILL_COLOR if self.prefilled else self.NAME_COLOR

    def add_text(self, text: str):
        """Napsané znaky (z on_text) - jen písmena, číslice, mezera, - a _"""
        allowed = "".join(ch for ch in text.upper() if ch.isalnum() or ch in " -_")
        if not allowed:
            return
        if self.prefilled:
            self.name = ""
            self.prefilled = False
        self.name = (self.name + allowed)[:self.max_length]
        self._sync_text()

    def backspace(self):
        self.prefilled = False
        self.name = self.name[:-1]
        self._sync_text()

    def confirm(self) -> Optional[str]:
        """Enter - vrátí hotové jméno, nebo None, pokud je prázdné"""
        name = self.name.strip()
        if not name:
            return None
        self.active = False
        return name

    def draw(self):
        if not self.active:
            return
        arcade.draw_lrbt_rectangle_filled(self.left, self.right, self.bottom, self.top,
                                          self.BACKGROUND_COLOR)
        arcade.draw_lrbt_rectangle_outline(self.left, self.right, self.bottom, self.top,
                                           self.TITLE_COLOR, 3)
        self.title_text.draw()
        # Vstupní pole
        arcade.draw_lrbt_rectangle_outline(self.field_left, self.field_right,
                                           self.field_y - 30, self.field_y + 30,
                                           (130, 130, 150), 2)
        if self.prefilled and self.name:
            # Zvýraznění "označeného" předvyplněného jména
            half = self.name_text.content_width / 2 + 8
            cx = (self.field_left + self.field_right) / 2
            arcade.draw_lrbt_rectangle_filled(cx - half, cx + half, self.field_y - 22,
                                              self.field_y + 22, (50, 70, 110))
        self.name_text.draw()
        # Blikající kurzor za jménem
        if not self.prefilled and int(time.monotonic() * 2) % 2 == 0:
            cursor_x = (self.field_left + self.field_right) / 2 + self.name_text.content_width / 2 + 6
            arcade.draw_line(cursor_x, self.field_y - 18, cursor_x, self.field_y + 18,
                             self.NAME_COLOR, 3)
        self.hint_text.draw()


class HighScorePage:
    """Stránka menu s nejlepšími výsledky - dvě tabulky vedle sebe (dospělí / děti).

    Sloupce: pořadí, jméno, skóre, čas hry, datum a čas smrti.
    """

    BACKGROUND_COLOR = (20, 20, 40, 240)
    TITLE_COLOR = (255, 215, 0)
    HEADER_COLOR = (150, 200, 255)
    ROW_COLOR = (220, 220, 220)
    HIGHLIGHT_COLOR = (100, 255, 100)  # Řádky aktuálního hráče
    HINT_COLOR = (150, 150, 150)
    STATUS_COLORS = {"online": (100, 255, 100), "offline": (150, 150, 150),
                     "načítám": (150, 200, 255)}
    STATUS_TEXTS = {"online": "online",
                    "offline": "offline - výsledky z tohoto počítače",
                    "načítám": "načítám online výsledky..."}
    MARGIN = 50
    ROW_HEIGHT = 50
    FONT_SIZE = 17

    def __init__(self, tables: List[Tuple[str, List[dict]]], screen_width: int,
                 screen_height: int, current_name: str = "",
                 time_formatter: Callable[[float], str] = str,
                 date_formatter: Callable[[str], str] = str, status: str = ""):
        """tables: [(nadpis, výsledky), ...] - každá tabulka dostane svůj sloupec"""
        cx = screen_width // 2
        self.left = self.MARGIN
        self.right = screen_width - self.MARGIN
        self.bottom = self.MARGIN
        self.top = screen_height - self.MARGIN
        self.line_y = self.top - 95

        self.texts: List[arcade.Text] = [
            arcade.Text("HIGH SCORE", cx, self.top - 40, self.TITLE_COLOR, 32,
                        anchor_x="center", anchor_y="center", bold=True),
            arcade.Text("ESC, Enter nebo kliknutí: zpět do menu", cx, self.bottom + 25,
                        self.HINT_COLOR, 14, anchor_x="center", anchor_y="center"),
        ]
        if status:
            self.texts.append(arcade.Text(self.STATUS_TEXTS.get(status, status), cx, self.top - 75,
                                          self.STATUS_COLORS.get(status, self.HINT_COLOR), 13,
                                          anchor_x="center", anchor_y="center"))

        # Svislé dělicí čáry mezi tabulkami
        table_width = (self.right - self.left) / max(1, len(tables))
        self.dividers = [self.left + table_width * i for i in range(1, len(tables))]

        for t, (heading, scores) in enumerate(tables):
            x0 = self.left + table_width * t
            col_rank = x0 + 60
            col_name = x0 + 80
            col_score = x0 + 340
            col_time = x0 + 445
            col_date = x0 + table_width - 30

            self.texts.append(arcade.Text(heading, x0 + table_width / 2, self.line_y - 35,
                                          self.TITLE_COLOR, 22, anchor_x="center",
                                          anchor_y="center", bold=True))
            header_y = self.line_y - 80
            for label, x, anchor in (("#", col_rank, "right"), ("JMÉNO", col_name, "left"),
                                     ("SKÓRE", col_score, "right"), ("ČAS HRY", col_time, "right"),
                                     ("DATUM A ČAS", col_date, "right")):
                self.texts.append(arcade.Text(label, x, header_y, self.HEADER_COLOR, 14,
                                              anchor_x=anchor, anchor_y="center", bold=True))

            if not scores:
                self.texts.append(arcade.Text("Zatím žádné výsledky", x0 + table_width / 2,
                                              header_y - 70, self.HINT_COLOR, 18,
                                              anchor_x="center", anchor_y="center"))

            for i, entry in enumerate(scores):
                y = header_y - (i + 1) * self.ROW_HEIGHT
                color = self.HIGHLIGHT_COLOR if current_name and entry.get("name") == current_name                     else self.ROW_COLOR
                for value, x, anchor in ((f"{i + 1}.", col_rank, "right"),
                                         (str(entry.get("name", "?")), col_name, "left"),
                                         (str(entry.get("score", 0)), col_score, "right"),
                                         (time_formatter(entry.get("time", 0)), col_time, "right"),
                                         (date_formatter(entry.get("date", "")), col_date, "right")):
                    self.texts.append(arcade.Text(value, x, y, color, self.FONT_SIZE,
                                                  anchor_x=anchor, anchor_y="center"))

    def draw(self):
        arcade.draw_lrbt_rectangle_filled(self.left, self.right, self.bottom, self.top,
                                          self.BACKGROUND_COLOR)
        arcade.draw_lrbt_rectangle_outline(self.left, self.right, self.bottom, self.top,
                                           self.TITLE_COLOR, 3)
        arcade.draw_line(self.left + 40, self.line_y, self.right - 40, self.line_y,
                         self.TITLE_COLOR, 2)
        for x in self.dividers:
            arcade.draw_line(x, self.line_y - 15, x, self.bottom + 50, (80, 80, 100), 1)
        for text in self.texts:
            text.draw()


class InfoPage:
    """Informační stránka menu: mřížka položek (obrázek, název, štítek, popis).

    Položka je dict: name, text, texture (může být None), volitelně tag a tag_color.
    Texty se vytvoří jednou jako arcade.Text (arcade.draw_text by víceřádkové
    popisy sázel znovu každý snímek).
    """

    BACKGROUND_COLOR = (20, 20, 40, 240)
    TITLE_COLOR = (255, 215, 0)
    NAME_COLOR = (255, 255, 255)
    TEXT_COLOR = (200, 200, 200)
    HINT_COLOR = (150, 150, 150)
    MARGIN = 50        # Okraj panelu od kraje obrazovky
    PADDING = 40       # Vnitřní okraj panelu
    MAX_ICON = 110     # Největší velikost obrázku

    @staticmethod
    def _wrap_text(text: str, width: float, font_size: float) -> List[str]:
        """Zalom text po celých slovech na řádky široké nejvýš width pixelů.

        Vlastní zalamování místo multiline=True: pyglet u víceřádkového textu
        lámal slova uprostřed a poslední slovo kreslil jinou barvou.
        """
        measure = arcade.Text("", 0, 0, font_size=font_size)
        lines: List[str] = []
        current = ""
        for word in text.split():
            candidate = f"{current} {word}" if current else word
            measure.text = candidate
            if current and measure.content_width > width:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
        return lines

    def __init__(self, title: str, entries: List[dict], screen_width: int, screen_height: int,
                 columns: int = 2, text_size: int = 13, max_icon: int = MAX_ICON):
        self.left = self.MARGIN
        self.right = screen_width - self.MARGIN
        self.bottom = self.MARGIN
        self.top = screen_height - self.MARGIN
        self.center_x = screen_width // 2
        self.title_y = self.top - 45
        self.line_y = self.top - 80

        self.texts: List[arcade.Text] = [
            arcade.Text(title, self.center_x, self.title_y, self.TITLE_COLOR, 32,
                        anchor_x="center", anchor_y="center", bold=True),
            arcade.Text("ESC, Enter nebo kliknutí: zpět do menu", self.center_x, self.bottom + 25,
                        self.HINT_COLOR, 14, anchor_x="center", anchor_y="center"),
        ]
        self.icons: List[Tuple[arcade.Texture, arcade.types.Rect]] = []

        # Rozložení do mřížky
        content_top = self.line_y - 20
        content_bottom = self.bottom + 50
        rows = max(1, math.ceil(len(entries) / columns))
        row_height = (content_top - content_bottom) / rows
        col_width = (self.right - self.left - 2 * self.PADDING) / columns
        icon_size = min(max_icon, row_height - 25)
        line_height = int(text_size * 1.6)

        for i, entry in enumerate(entries):
            col, row = i % columns, i // columns
            # Celé pixely - text na půl pixelu se vykresluje rozmazaně
            cell_left = round(self.left + self.PADDING + col * col_width)
            cell_top = round(content_top - row * row_height)

            # Obrázek - zachovej poměr stran, vycentruj do čtverce icon_size
            texture = entry.get("texture")
            if texture is not None:
                scale = icon_size / max(texture.width, texture.height)
                self.icons.append((texture, arcade.XYWH(
                    cell_left + icon_size / 2, cell_top - 5 - icon_size / 2,
                    texture.width * scale, texture.height * scale)))

            text_x = cell_left + icon_size + 25
            text_width = int(col_width - icon_size - 50)
            text_y = cell_top
            self.texts.append(arcade.Text(entry["name"], text_x, text_y, self.NAME_COLOR, 20,
                                          anchor_x="left", anchor_y="top", bold=True))
            text_y -= 30
            if entry.get("tag"):
                self.texts.append(arcade.Text(entry["tag"], text_x, text_y,
                                              entry.get("tag_color", self.TITLE_COLOR), 12,
                                              anchor_x="left", anchor_y="top", bold=True))
                text_y -= 20
            for line in self._wrap_text(entry["text"], text_width, text_size):
                self.texts.append(arcade.Text(line, text_x, text_y, self.TEXT_COLOR, text_size,
                                              anchor_x="left", anchor_y="top"))
                text_y -= line_height

    def draw(self):
        arcade.draw_lrbt_rectangle_filled(self.left, self.right, self.bottom, self.top,
                                          self.BACKGROUND_COLOR)
        arcade.draw_lrbt_rectangle_outline(self.left, self.right, self.bottom, self.top,
                                           self.TITLE_COLOR, 3)
        arcade.draw_line(self.left + self.PADDING, self.line_y, self.right - self.PADDING,
                         self.line_y, self.TITLE_COLOR, 2)
        for texture, rect in self.icons:
            arcade.draw_texture_rect(texture, rect)
        for text in self.texts:
            text.draw()


class MenuItem:
    """Parametrizovaná položka menu - snadno rozšiřitelná"""
    
    def __init__(
        self,
        label: str,
        item_type: str = "action",  # "action", "toggle", "submenu"
        value: str = None,  # Aktuální hodnota pro toggle
        options: List[str] = None,  # Možné hodnoty pro toggle
        action: Callable = None,  # Callback pro action
        submenu_items: List['MenuItem'] = None,  # Položky submenu
        enabled: bool = True
    ):
        self.label = label
        self.item_type = item_type
        self.value = value
        self.options = options or []
        self.action = action
        self.submenu_items = submenu_items or []
        self.enabled = enabled
    
    def toggle_value(self):
        """Přepne hodnotu na další v seznamu options"""
        if self.item_type == "toggle" and self.options:
            current_idx = self.options.index(self.value) if self.value in self.options else 0
            next_idx = (current_idx + 1) % len(self.options)
            self.value = self.options[next_idx]
    
    def get_display_text(self) -> str:
        """Vrátí text pro zobrazení v menu"""
        if self.item_type == "toggle" and self.value:
            return f"{self.label}: {self.value}"
        return self.label


class GameMenu:
    """Hlavní herní menu - parametrizované a snadno rozšiřitelné"""
    
    # Barvy menu (lze snadno změnit)
    BACKGROUND_COLOR = (20, 20, 40, 230)  # Tmavě modrá s průhledností
    TITLE_COLOR = (255, 215, 0)  # Zlatá
    ITEM_COLOR = (200, 200, 200)  # Světle šedá
    SELECTED_COLOR = (100, 255, 100)  # Zelená pro vybranou položku
    DISABLED_COLOR = (80, 80, 80)  # Tmavě šedá pro neaktivní
    TOGGLE_VALUE_COLOR = (150, 200, 255)  # Světle modrá pro hodnoty toggle
    
    # Rozměry a pozice
    MENU_WIDTH = 500
    MENU_PADDING = 40
    TITLE_FONT_SIZE = 32
    ITEM_FONT_SIZE = 24
    ITEM_HEIGHT = 45
    
    def __init__(self, screen_width: int, screen_height: int):
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.visible = False
        self.selected_index = 0
        self.items: List[MenuItem] = []
        self.title = "MENU"
        
        # Submenu stack (pro navigaci zpět)
        self.menu_stack: List[Tuple[str, List[MenuItem], int]] = []

        # Informační stránky (label položky -> InfoPage) a právě otevřená stránka
        self.pages: Dict[str, InfoPage] = {}
        self.active_page: Optional[InfoPage] = None

        # Inicializuj položky menu
        self._init_menu_items()
    
    def _init_menu_items(self):
        """Inicializace položek menu - snadno upravitelné"""
        self.items = [
            MenuItem(
                label="Princip hry",
                item_type="submenu"
            ),
            MenuItem(
                label="Obtížnost",
                item_type="toggle",
                value="normal",
                options=["normal", "pro děti"]
            ),
            MenuItem(
                label="Ovládání",
                item_type="submenu"
            ),
            MenuItem(
                label="Popis nepřátel",
                item_type="submenu"
            ),
            MenuItem(
                label="Popis bonusů",
                item_type="submenu"
            ),
            MenuItem(
                label="High score",
                item_type="submenu"
            ),
            MenuItem(
                label="Konec hry",
                item_type="action"
            ),
        ]
    
    def show(self):
        """Zobrazí menu"""
        self.visible = True
        self.selected_index = 0
    
    def set_page(self, label: str, page: InfoPage):
        """Přiřadí informační stránku k položce menu typu submenu"""
        self.pages[label] = page

    def close_page(self):
        """Zavře informační stránku a vrátí se do menu"""
        self.active_page = None

    def hide(self):
        """Skryje menu"""
        self.visible = False
        self.active_page = None
        # Reset menu stack při zavření. Položky se znovu nevytváří, aby menu
        # drželo aktuální stav (např. zvolenou obtížnost).
        self.menu_stack.clear()
    
    def toggle(self):
        """Přepne viditelnost menu"""
        if self.visible:
            self.hide()
        else:
            self.show()
    
    def move_selection(self, direction: int):
        """Posune výběr nahoru (-1) nebo dolů (+1)"""
        if not self.items:
            return
        
        new_index = self.selected_index + direction
        # Wrap around
        if new_index < 0:
            new_index = len(self.items) - 1
        elif new_index >= len(self.items):
            new_index = 0
        
        self.selected_index = new_index
    
    def item_by_label(self, label: str) -> Optional['MenuItem']:
        for item in self.items:
            if item.label == label:
                return item
        return None

    def _first_item_y(self) -> float:
        """Střed první položky - stejný výpočet pro kreslení i výběr myší"""
        menu_height = len(self.items) * self.ITEM_HEIGHT + 150  # +150 pro titulek a padding
        menu_y = (self.screen_height - menu_height) // 2
        title_y = menu_y + menu_height - 50
        return title_y - 30 - 40

    def select_by_number(self, number: int):
        """Vybere položku podle čísla (1 až počet položek)"""
        index = number - 1
        if 0 <= index < len(self.items):
            self.selected_index = index
            return self.activate_selected()
        return None
    
    def select_by_mouse(self, x: int, y: int) -> bool:
        """Zjistí, zda je myš nad některou položkou a vybere ji"""
        if not self.visible or self.active_page is not None:
            return False

        menu_x = (self.screen_width - self.MENU_WIDTH) // 2
        first_item_y = self._first_item_y()
        
        # Kontrola, zda je myš v oblasti menu
        if not (menu_x <= x <= menu_x + self.MENU_WIDTH):
            return False
        
        # Spočítej, nad kterou položkou je myš
        for i, item in enumerate(self.items):
            item_y = first_item_y - i * self.ITEM_HEIGHT
            item_top = item_y + self.ITEM_HEIGHT // 2
            item_bottom = item_y - self.ITEM_HEIGHT // 2
            
            if item_bottom <= y <= item_top:
                self.selected_index = i
                return True
        
        return False
    
    def activate_selected(self) -> Optional[str]:
        """Aktivuje vybranou položku, vrátí akci nebo None"""
        if not self.items or self.selected_index >= len(self.items):
            return None
        
        item = self.items[self.selected_index]
        
        if not item.enabled:
            return None
        
        if item.item_type == "toggle":
            item.toggle_value()
            return f"toggle_{item.label}"
        
        elif item.item_type == "action":
            if item.action:
                item.action()
            return f"action_{item.label}"
        
        elif item.item_type == "submenu":
            if item.label in self.pages:
                self.active_page = self.pages[item.label]
                return f"page_{item.label}"
            # TODO: Implementovat submenu navigaci (Ovládání, High score)
            return f"submenu_{item.label}"
        
        return None
    
    def draw(self):
        """Vykreslí menu"""
        if not self.visible:
            return

        if self.active_page is not None:
            self.active_page.draw()
            return

        # Pozice menu (na střed obrazovky)
        menu_x = (self.screen_width - self.MENU_WIDTH) // 2
        menu_height = len(self.items) * self.ITEM_HEIGHT + 150  # +150 pro titulek a padding
        menu_y = (self.screen_height - menu_height) // 2
        
        # Pozadí menu
        arcade.draw_lrbt_rectangle_filled(
            menu_x,
            menu_x + self.MENU_WIDTH,
            menu_y,
            menu_y + menu_height,
            self.BACKGROUND_COLOR
        )
        
        # Rámeček
        arcade.draw_lrbt_rectangle_outline(
            menu_x,
            menu_x + self.MENU_WIDTH,
            menu_y,
            menu_y + menu_height,
            self.TITLE_COLOR,
            3
        )
        
        # Titulek
        title_y = menu_y + menu_height - 50
        arcade.draw_text(
            self.title,
            self.screen_width // 2,
            title_y,
            self.TITLE_COLOR,
            self.TITLE_FONT_SIZE,
            anchor_x="center",
            anchor_y="center",
            bold=True
        )
        
        # Oddělovací čára pod titulkem
        line_y = title_y - 30
        arcade.draw_line(
            menu_x + self.MENU_PADDING,
            line_y,
            menu_x + self.MENU_WIDTH - self.MENU_PADDING,
            line_y,
            self.TITLE_COLOR,
            2
        )
        
        # Položky menu
        items_start_y = line_y - 40
        
        for i, item in enumerate(self.items):
            item_y = items_start_y - (i * self.ITEM_HEIGHT)
            
            # Určení barvy
            if not item.enabled:
                color = self.DISABLED_COLOR
            elif i == self.selected_index:
                color = self.SELECTED_COLOR
            else:
                color = self.ITEM_COLOR
            
            # Indikátor výběru (dvojitá šipka) - vlevo od čísla
            indicator_x = menu_x + 15
            if i == self.selected_index:
                arcade.draw_text(
                    ">>",
                    indicator_x,
                    item_y,
                    self.SELECTED_COLOR,
                    self.ITEM_FONT_SIZE,
                    anchor_x="left",
                    anchor_y="center",
                    bold=True
                )
            
            # Číslo položky (s mezerou za indikátorem)
            number_x = menu_x + self.MENU_PADDING + 20
            arcade.draw_text(
                f"{i + 1}. ",
                number_x,
                item_y,
                color,
                self.ITEM_FONT_SIZE,
                anchor_x="left",
                anchor_y="center"
            )
            
            # Text položky (s dostatečnou mezerou za číslem)
            text_x = number_x + 45
            display_text = item.get_display_text()
            
            # Pro toggle položky - rozděl label a hodnotu
            if item.item_type == "toggle" and item.value:
                # Label s dvojtečkou a mezerou
                label_text = f"{item.label}:   "
                arcade.draw_text(
                    label_text,
                    text_x,
                    item_y,
                    color,
                    self.ITEM_FONT_SIZE,
                    anchor_x="left",
                    anchor_y="center"
                )
                # Hodnota (jiná barva) - přibližně 14px na znak při fontu 24
                value_x = text_x + len(label_text) * 14
                value_color = self.SELECTED_COLOR if i == self.selected_index else self.TOGGLE_VALUE_COLOR
                arcade.draw_text(
                    item.value,
                    value_x,
                    item_y,
                    value_color,
                    self.ITEM_FONT_SIZE,
                    anchor_x="left",
                    anchor_y="center",
                    bold=True
                )
            else:
                arcade.draw_text(
                    display_text,
                    text_x,
                    item_y,
                    color,
                    self.ITEM_FONT_SIZE,
                    anchor_x="left",
                    anchor_y="center"
                )
        
        # Nápověda dole
        help_y = menu_y + 25
        help_text = f"Šipky nebo 1-{len(self.items)}: výběr | Enter: potvrdit | ESC: zpět"
        arcade.draw_text(
            help_text,
            self.screen_width // 2,
            help_y,
            (150, 150, 150),
            14,
            anchor_x="center",
            anchor_y="center"
        )
