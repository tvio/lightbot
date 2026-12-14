"""
LightBot - texty pro stránky menu "Princip hry", "Ovládání", "Popis nepřátel" a "Popis bonusů"

Texty mohou obsahovat {zástupné_hodnoty}, které se doplní z game_config.yaml
(viz build_help_pages v main.py), aby popis vždy odpovídal aktuálnímu nastavení.
"""

# Princip hry: první stránka menu (bez obrázků, jeden sloupec)
GAME_PRINCIPLE_HELP = [
    {
        "name": "Jeden náraz = konec",
        "tag": "POZOR",
        "tag_color": (255, 90, 90),
        "text": "Zemřeš při nárazu do čehokoli, včetně srážky s UFO. Počítá se i dotek "
                "nepřítele s dělem robota.",
    },
    {
        "name": "Ve dne laserové dělo",
        "tag": "DEN",
        "tag_color": (255, 215, 0),
        "text": "Nepřátele sestřeluješ laserovým dělem. Dělo otáčíš klávesami A / D nebo šipkami, "
                "střílíš levým tlačítkem myši. Po výstřelu se dělo chvíli dobíjí.",
    },
    {
        "name": "V noci shockwave",
        "tag": "NOC",
        "tag_color": (150, 190, 255),
        "text": "V noci dělo nefunguje. Místo něj máš shockwave, vlnu na 360° kolem robota, "
                "která zasáhne všechno, na co narazí (odolnější nepřátelé potřebují víc zásahů). "
                "Počet vln za noc je omezený baterií: {battery_base}, s bonusem Extra baterie "
                "{battery_double}.",
    },
    {
        "name": "Miny",
        "tag": "DEN I NOC",
        "tag_color": (255, 140, 60),
        "text": "Pravým tlačítkem myši položíš minu na místo robota, ve dne i v noci. Nepřítel, "
                "který do ní vjede, dostane zásah. Najednou můžeš mít jen {mines_max} min, "
                "s bonusem Extra miny {mines_double}.",
    },
    {
        "name": "Světelná bomba",
        "tag": "KLÍČOVÁ ZBRAŇ",
        "tag_color": (255, 255, 0),
        "text": "Zničí všechny nepřátele na obrazovce. Nesbírá se z bonusů, sama se dobíjí: "
                "nová je připravená {bomb_recharge} s po použití (lišta nahoře). Vyber ji "
                "kolečkem myši a odpal stiskem kolečka, Q nebo Enter.",
    },
    {
        "name": "Přežij",
        "tag": "CÍL",
        "tag_color": (100, 255, 100),
        "text": "Snaž se přežít co nejdéle, pomůžou ti bonusy ze sestřeleného UFO. "
                "Další strategie je na tobě. Světlu zdar!",
    },
    {
        "name": "Obtížnost pro děti",
        "tag": "MENU - OBTÍŽNOST",
        "tag_color": (255, 160, 220),
        "text": "V menu přepni Obtížnost na \"pro děti\": nepřátel je jen {kids_enemy_percent} % "
                "a robot se hýbe pomaleji než myš ({kids_mouse_percent} % jejího pohybu), "
                "takže se dá přesněji uhýbat.",
    },
]

# Nepřátelé: klíč = typ v ENEMY_TYPES (obrázek se vezme z jeho animace)
ENEMY_HELP = [
    {
        "key": "crab",
        "name": "Krab",
        "text": "Chodí bokem a co pár sekund obrátí směr. Sám na tebe neútočí, "
                "ale přes okraj obrazovky se přenese na druhou stranu, takže se může "
                "objevit nečekaně. Zničí ho jeden zásah: laser (den), shockwave (noc) nebo mina.",
    },
    {
        "key": "star",
        "name": "Hvězda",
        "text": "Letí rovně jedním směrem, často ve vlnách po mnoha kusech. Pohyb je "
                "předvídatelný, nebezpečná je hlavně počtem. Zničí ji jeden zásah. "
                "Průrazný laser sejme několik hvězd v řadě najednou.",
    },
    {
        "key": "torpedo",
        "name": "Torpédo",
        "text": "Naváděná střela. Míří na nejbližší minu, a když žádná není, jde po tobě "
                "(nebo po světelné návnadě). Tip: polož minu, torpédo do ní vletí a zničí se. "
                "Jinak stačí jeden zásah laserem nebo shockwave.",
    },
    {
        "key": "prudic",
        "name": "Prudič",
        "text": "Pomalu, ale neúnavně tě pronásleduje a stále si opravuje směr. "
                "Musíš ho zasáhnout {prudic_health}×, než se rozpadne. "
                "Každá mina mu ubere jeden život, světelná bomba ho zničí naráz.",
    },
    {
        "key": "ufo",
        "name": "UFO",
        "text": "Objevuje se od {ufo_start}. sekundy, rychle prolétne obrazovkou a zmizí. "
                "Když ho sestřelíš, vypadne z něj bonus. Trvalé bonusy padají jen ty, "
                "které ještě nemáš. Až máš všechny, UFO už nepřilétá.",
    },
    {
        "key": "snake",
        "name": "Had",
        "text": "Hlava a řada článků (počet: {snake_segments}), vlní se a stáčí se za tebou. Zranitelný je jen "
                "poslední článek (ocas), ostatní části zásah pohltí. Hlavu zničíš až nakonec. "
                "Přitahuje naváděné miny a ty se o něj zničí bez efektu.",
    },
    {
        "key": "pancernik",
        "name": "Pancéřník",
        "text": "Klidně bloudí po mapě, zničíš ho {pancernik_health}× zásahem. Světelná bomba ho "
                "nezničí, jen naštve: zbarví se, zesílí pancíř (pak ho musíš zasáhnout "
                "{pancernik_angry_health}×) a vyrazí rychle přímo na tebe. "
                "Znič ho raději dřív, než odpálíš bombu.",
    },
    {
        "key": "beran",
        "name": "Beran",
        "text": "Chvíli bloudí, pak se zastaví a {beran_aim_time} s předem ukáže svítící "
                "dráhu >>>>. Potom po ní vyrazí obrovskou rychlostí skoro přes celou obrazovku. "
                "Uhni z dráhy, nebo ho sestřel, dokud stojí (zničíš ho {beran_health}× zásahem).",
    },
]

# Bonusy: "item" = předmět (vybírá se kolečkem myši), jinak trvalý bonus.
# Všechny kromě světelné bomby padají z UFO. "tag" = vlastní štítek místo výchozího.
BONUS_HELP = [
    {
        "image": "pict/bonus_bomba.png",
        "name": "Světelná bomba",
        "item": True,
        "tag": "PŘEDMĚT - dobíjí se sám, z UFO nepadá",
        "text": "Vlna ze středu robota zničí všechny nepřátele, i Prudiče a celého hada. "
                "Pancéřníka jen naštve. Nesbírá se: na začátku ji máš a po použití se sama "
                "nabije za {bomb_recharge} s (lišta nahoře nad dělem).",
    },
    {
        "image": "pict/bonus_navnada.png",
        "name": "Světelná návnada",
        "item": True,
        "text": "Na místě robota se na {decoy_duration} s objeví fialový hologram. Prudič, had "
                "a torpéda bez min jdou po něm místo po tobě. Hologram je nehmotný. "
                "Po použití může padnout znovu.",
    },
    {
        "image": "pict/bonus_buddy_v2.png",
        "name": "Buddy",
        "item": True,
        "text": "Na {buddy_duration} s se naproti tobě objeví oranžový parťák: ve dne střílí "
                "dělem, v noci pouští vlny. Prudič, had a torpéda jdou po něm. Zabije ho "
                "dotek čehokoli. Nejde naráz s návnadou.",
    },
    {
        "image": "pict/bonus_casova_brzda.png",
        "name": "Časová brzda",
        "item": True,
        "text": "Na {brake_duration} s zpomalí všechny nepřátele na {brake_percent} % rychlosti, "
                "kolem obrazovky svítí tyrkysový rámeček. Po použití může padnout znovu.",
    },
    {
        "image": "pict/bonus_extra_zivot.png",
        "name": "Extra život",
        "item": False,
        "text": "Po zásahu se objevíš znovu uprostřed a malá ochranná vlna vyčistí okolí. "
                "Pozor: přijdeš přitom o všechny ostatní bonusy.",
    },
    {
        "image": "pict/bonus_kanon.png",
        "name": "Druhé dělo",
        "item": False,
        "text": "Přidá dělo na opačné straně robota. Každý výstřel jde dopředu i dozadu.",
    },
    {
        "image": "pict/bonus_prurazny_laser.png",
        "name": "Průrazný laser",
        "item": False,
        "text": "Každý denní výstřel projde až {pierce_targets} nepřáteli v řadě. "
                "Funguje automaticky.",
    },
    {
        "image": "pict/bonus_pocet_min.png",
        "name": "Extra miny",
        "item": False,
        "text": "Zdvojnásobí počet min, které můžeš mít položené najednou (pravé tlačítko myši).",
    },
    {
        "image": "pict/bonus_navadene_miny.png",
        "name": "Naváděné miny",
        "item": False,
        "text": "Položené miny se samy rozjedou za nejbližším nepřítelem. Pozor na hada: "
                "přitáhne si je a zničí bez efektu.",
    },
    {
        "image": "pict/bonus_shockwave.png",
        "name": "Shockwave bonus",
        "item": False,
        "text": "Zdvojnásobí dosah noční vlny (shockwave).",
    },
    {
        "image": "pict/bonus_extra_baterie.png",
        "name": "Extra baterie",
        "item": False,
        "text": "Dvojnásobná baterie: v noci máš {battery_double} vln místo {battery_base}. "
                "Sebraná v noci přidá vlny hned.",
    },
]


# Ovládání: položky stránky menu "Ovládání" (bez obrázků, text je přesně podle kláves v main.py)
CONTROLS_HELP = [
    {
        "name": "Pohyb robota",
        "text": "Robot se pohybuje za myší (kurzor se přesouvá po obrazovce).",
    },
    {
        "name": "Natočení děla",
        "text": "Klávesy A / D nebo šipky doleva / doprava.",
    },
    {
        "name": "Levé tlačítko myši",
        "tag": "DEN / NOC",
        "text": "Ve dne výstřel laserem (dobíjí se). V noci shockwave (vlna kolem robota).",
    },
    {
        "name": "Pravé tlačítko myši",
        "text": "Položí minu na místo robota (počet min je omezený).",
    },
    {
        "name": "Výběr předmětu",
        "text": "Kolečko myši nahoru / dolů přepíná předměty v bočním panelu.",
    },
    {
        "name": "Použití předmětu",
        "tag": "Q / ENTER / STŘEDNÍ TLAČÍTKO",
        "text": "Použije vybraný předmět z bočního panelu. Klávesa Q nebo Enter, "
                "případně stisk kolečka myši.",
    },
    {
        "name": "Pauza",
        "tag": "P",
        "text": "Zastaví hru, dalším stiskem P pokračuješ.",
    },
    {
        "name": "Hudba",
        "text": "W = další píseň. E = začít píseň znovu. EE (dvakrát rychle) = předchozí píseň.",
    },
    {
        "name": "Menu",
        "tag": "F1",
        "text": "Otevře a zavře menu. V menu šipkami nahoru / dolů nebo myší, "
                "Enter potvrdí, ESC zavře menu, čísla 1-7 vyberou položku přímo.",
    },
]
