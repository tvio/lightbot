# Model obtížnosti

Jak hra určuje, kolik nepřátel na hráče pošle a kdy. Všechna čísla jsou v [game_config.yaml](game_config.yaml), kód je v [main.py](main.py).

Obtížnost skládají tři vrstvy:

1. **Průběžný spawn:** každý typ nepřítele chodí samostatně v pravidelném intervalu, dokud nedosáhne svého limitu.
2. **Vlny:** naplánované nájezdy větších skupin podle času hry.
3. **Pozdržení velkých vln:** reakce na aktuální situaci. Když je kolem robota těsno, velká vlna počká.

Nad tím stojí **škála obtížnosti** (dospělí / děti), která zmenšuje počty nepřátel.

## 1. Škála obtížnosti

```yaml
difficulty:
  normal: 1.0
  pro_deti: 0.2
```

Volí se v menu (F1). Škála násobí **počty** nepřátel: limit `max_count` u průběžného spawnu a `count` u každé skupiny ve vlně. Výsledek se zaokrouhluje nahoru a vždy přijde aspoň 1 nepřítel. Při škále 0.2 tedy z vlny 20 hvězd přijdou 4.

Škála nemění rychlost nepřátel, časy vln ani pravidla pozdržení. Děti dostávají stejný průběh hry, jen řidší.

High score se vede zvlášť pro dospělé a pro děti.

## 2. Průběžný spawn

Každý typ v `enemies_config` má:

| Klíč | Význam |
|---|---|
| `start_time` | od které sekundy hry se typ objevuje |
| `spawn_time` | po kolika sekundách přijde další kus |
| `max_count` | kolik kusů tohoto typu smí být na mapě najednou (× škála) |

Odpočet `spawn_time` běží jen tehdy, když je typ pod limitem. Když hráč nepřátele nestíhá ničit, průběžný spawn se sám zastaví. Je to tedy stálý podklad, který nikdy nepřeroste přes `max_count`.

Výjimka: UFO přestane létat, když už má hráč všechny bonusy.

## 3. Vlny

Vlny jsou v sekci `waves`. Každá vlna má:

| Klíč | Význam |
|---|---|
| `trigger_time` | kdy se vlna spustí poprvé (s od začátku hry) |
| `repeat_interval` | po kolika sekundách se opakuje (0 = jen jednou) |
| `hold` | `true` = velká vlna, kterou lze pozdržet (viz kap. 4) |
| `enemies` | skupiny: `type`, `count`, `spawn_pattern`, případně `passes` |

Vzory nástupu (`spawn_pattern`): `circle`, `left`, `right`, `top`, `bottom`, `corners`, `corners_charge` (jen beran: z rohů rovnou výpadem přes střed).

**Limit `max_count` pro vlny neplatí.** Vlny jsou hlavní zdroj tlaku a právě kvůli nim vzniká pozdržení.

**Hvězdy z formací odlétají.** Hvězdy ze vzorů `circle`, `left`, `right`, `top` a `bottom` přeletí obrazovku `formation_passes`krát (výchozí 1) a pak zmizí. Bez toho by se s každým opakováním vlny hromadily. U jednotlivé skupiny jde počet přeletů změnit klíčem `passes`.

**Další opakování se počítá od skutečného spuštění.** Když vlna kvůli pozdržení přijde později, posunou se i všechna její další opakování.

### Úvodní schéma

Na začátku hry (0 s) přijdou čtyři vlny naráz: torpéda v kruhu, hvězdy zleva, smíšený kruh a krabi zprava, celkem 84 nepřátel. Úvodní schéma je záměrně ostré a pozdržení se ho netýká.

## 4. Pozdržení velkých vln

Cíl: nepřidávat velkou vlnu ve chvíli, kdy je hráč zahnaný do kouta a nemá prostor ani čas reagovat.

### Měření tlaku

Hra desetkrát za sekundu změří situaci v okruhu `pressure_radius` (250 px) kolem robota:

- **Volné směry:** kruh kolem robota se dělí na 8 výsečí. Výseč je zavřená, když v ní leží nepřítel tak blízko, že by tudy robot neprošel (počítá se s velikostí nepřítele i robota). Robot se pohybuje okamžitě za myší, takže pro přežití rozhoduje hlavně to, jestli zbývá nějaká mezera.
- **Velcí nepřátelé blízko:** počet nepřátel v okruhu, kteří nejsou hvězda ani krab (torpédo, průdič, had, pancéřník, beran…).

Z toho vznikne jedno číslo:

```
tlak = zavřené směry (0–8) + velcí nepřátelé blízko × hold_big_weight
```

Velcí nepřátelé mají větší váhu. Když se u robota objeví, hráč nemá čas na hvězdice, i když jsou směry ještě volné.

### Pravidla

```yaml
wave_rules:
  hold_pressure: 6      # od jakého tlaku velká vlna čeká
  hold_big_weight: 2    # váha jednoho velkého nepřítele blízko robota
  hold_max: 10          # nejdéle kolik sekund může vlna čekat
  hold_release_gap: 3   # rozestup mezi uvolněnými pozdrženými vlnami
```

1. Vlna s `hold: true`, která má přijít, se nespustí, dokud je tlak ≥ `hold_pressure`.
2. Po `hold_max` sekundách přijde i pod tlakem. Hráč tak nemůže vlny zastavit tím, že se nechá zavřít.
3. Pozdržené vlny chodí nejméně `hold_release_gap` sekund po sobě, aby po uvolnění tlaku nespadly všechny najednou.
4. Vlna s `trigger_time: 0` se poprvé spustí vždy (úvodní schéma zůstává).
5. Vlny bez `hold` (malé vlny hvězd, torpéd a krabů) chodí vždy načas.

Příklady s výchozími hodnotami (práh 6):

| Situace | Tlak | Vlna čeká? |
|---|---|---|
| 2 volné směry, nikdo velký blízko | 6 + 0 = 6 | ano |
| 5 volných směrů, 2 velcí blízko | 3 + 4 = 7 | ano |
| 7 volných směrů, 1 velký blízko | 1 + 2 = 3 | ne |

Teď mají `hold: true` vlny Prudic, Torpedo corners, Snake Corners, Bomba, Snake, Pancernik a Beran.

## Ladění

`debug_hud: true` v configu zapne vpravo nahoře výpis:

- počet nepřátel (z toho hvězd),
- nepřátelé blízko robota (z toho velcí),
- volné směry: zelená > 3, oranžová 2–3, červená ≤ 1,
- aktuální tlak a práh pozdržení,
- které vlny právě čekají a jak dlouho.

V konzoli:

- `DEBUG: Pozdržuji vlnu …` a `DEBUG: Pouštím pozdrženou vlnu …` s důvodem uvolnění (pokles tlaku, nebo vypršel limit),
- na konci hry souhrn: nejvíc nepřátel naráz a kdy, nejméně volných směrů, kolik sekund strávil hráč v pasti (≤ 1 volný směr) a jaká byla situace v okamžiku smrti.

Kterým knoflíkem co měnit:

| Chci | Změním |
|---|---|
| vlny čekají moc často | zvýšit `hold_pressure` nebo snížit `hold_big_weight` |
| hráč je v pasti, a stejně přijde další vlna | snížit `hold_pressure`, zvýšit `hold_max` |
| po uvolnění tlaku přijde moc najednou | zvýšit `hold_release_gap` |
| vlna má jít vždy načas | odebrat jí `hold: true` |
| celkově lehčí nebo těžší hra pro děti | `difficulty.pro_deti` |

## Co ještě chybí

- **Rozestup vln v čase.** V 0 s i ve 30 s (a pak každých 30 s) přijde naráz 84 nepřátel z malých vln, které se nepozdržují.
- **Krabi:** další bod z todo, zatím nerozpracovaný.
- **Bomba nabíjená za sestřely.** Odměna za aktivní hru místo jediné bomby na začátku.
