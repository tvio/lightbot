# LightBot - Příručka hry

## Základní princip hry

**LightBot** je akční hra, kde ovládáš robota (LightBot) uprostřed obrazovky. Tvá mise je přežít co nejdéle a zničit všechny nepřátele, kteří se na tebe valí ze všech stran.

### ⚠️ Důležité pravidlo: Jeden náraz = smrt
- **Jakýkoliv kontakt s nepřítelem znamená okamžitou smrt**
- Hra je velmi náročná - vyžaduje přesnost a rychlé reakce
- Při ztrátě extra života se objevíš znovu uprostřed obrazovky s malou ochrannou bombou

### 🌓 Princip dne a noci

Hra se střídá mezi **dnem** a **nocí**, každá fáze trvá 30 sekund:

#### **Den** (žlutý robot)
- Můžeš střílet **laserem** (levé tlačítko myši)
- Laser okamžitě zničí nepřátele při zásahu
- Robot má zlatou barvu

#### **Noc** (bílý robot)
- Laser nefunguje
- Místo toho můžeš použít **shockwave** (levé tlačítko myši)
- Shockwave vytvoří vlnu, která zničí nepřátele v určitém poloměru
- Shockwave má omezený počet použití (baterie)
- Robot má bílou barvu
- Pozadí je tmavší


## Nepřátelé

### 1. ⭐ Star (Hvězda)

![Star](pict/animated_star_pingpong.gif)

- **Chování:** Přichází ve vlnách (wave patterns)
- **Popis:** Animovaná hvězda, která se pohybuje podle předem definovaných vzorů
- **Nebezpečí:** Střední - pohybuje se předvídatelně, ale ve vlnách může být jich hodně najednou
- **Jak zničit:** Laser ve dne, shockwave v noci

---

### 2. 🦀 Krab

![Krab](pict/crab-red.gif)

- **Chování:** Nic nedělá, chodí do strany, potuluje se u kraje obrazovky
- **Popis:** Pasivní nepřítel, který se pohybuje horizontálně podél okrajů obrazovky
- **Nebezpečí:** Nízké - nepřítel tě přímo neohrožuje, ale může tě překvapit u okraje
- **Jak zničit:** Laser ve dne, shockwave v noci

---

### 3. 🎯 Prudic

![Prudic](pict/prudicV4.png)

- **Chování:** Naváděný přímo na LightBota
- **Popis:** Agresivní nepřítel, který tě přímo pronásleduje
- **Životy:** **5 životů** - musíš ho zasáhnout 5x, než ho zničíš
- **Nebezpečí:** Vysoké - jde přímo na tebe a vydrží více zásahů
- **Jak zničit:** Laser ve dne (5x), shockwave v noci (5x)

---

### 4. 🚀 Torpeda

![Torpeda](pict/torpedo_thread.gif)

- **Chování:** Naváděná na minu, když není mina, tak na playera
- **Popis:** Inteligentní nepřítel, který preferuje zničení min před útokem na hráče
- **Nebezpečí:** Vysoké - rychle se pohybuje a mění cíl podle situace
- **Strategie:** Polož miny, aby torpeda útočila na ně místo na tebe
- **Jak zničit:** Laser ve dne, shockwave v noci

---

### 5. 🛸 UFO

![UFO](pict/ufo.gif)

- **Chování:** Padají z něj bonusy
- **Popis:** Speciální nepřítel, který nese cenné bonusy
- **Nebezpečí:** Střední - může tě zranit, ale hlavně je zdrojem bonusů
- **Strategie:** Znič UFO, aby vypustil bonus, ale pozor - může tě také zranit!
- **Jak zničit:** Laser ve dne, shockwave v noci
- **Speciální vlastnost:** Po zničení vypustí náhodný bonus, který ještě nemáš.

---

### 6. 🐍 Had

![Had](pict/snake_head.png) ![Článek hada](pict/snake_segment.png)

- **Chování:** Plazí se a vlní, pomalu se stáčí za LightBotem
- **Popis:** Hlava a 4 články za ní. Srážka s jakoukoli částí hada je smrt.
- **Jak zničit:** Vždy jde zničit jen **poslední článek (ocas)** - ostatní části zásah pohltí jako štít. Hlavu zničíš až po zničení všech článků.
- **Pozor na naváděné miny:** Dokud je had na obrazovce, přitáhne si všechny naváděné miny do hlavy a ty se o něj zničí bez efektu.
- **Strategie:** Obleť hada a střílej mu do ocasu. Světelná bomba ho rozloží celého, článek po článku.

---

## Bonusy

Bonusy padají z UFO po jejich zničení (kromě světelné bomby, ta se dobíjí sama). Každý bonus můžeš sebrat **pouze jednou za hru**. Po sebrání se zobrazí v statusu jako "ano/ne".

### 💣 Světelná bomba

![Světelná bomba](pict/bonus_bomba.png)

- **Efekt:** Aktivuje ultimátní zbraň - světelnou atomovou bombu
- **Použití:** Vyber ji kolečkem myši v bočním panelu a stiskni kolečko, **Q** nebo **Enter**
- **Co dělá:** Vytvoří obrovskou vlnu, která zničí všechny nepřátele na celé obrazovce
- **Dostupnost:** Z UFO nepadá - sama se dobíjí, další je nabitá minutu po použití (lišta s odpočtem nahoře nad dělem)
- **Poznámka:** Můžeš začít hru s bombou (podle konfigurace)

---

### 💚 Extra život

![Extra život](pict/bonus_extra_zivot.png)

- **Efekt:** Přidá ti jeden extra život
- **Co se stane při ztrátě života:**
  - Objevíš se znovu uprostřed obrazovky
  - Aktivuje se malá ochranná bomba (polovina obrazovky)
  - Všechny ostatní bonusy se resetují
- **Dostupnost:** Můžeš mít pouze jeden za hru
- **Důležité:** Po použití extra života ztratíš všechny ostatní bonusy.

---

### 🔫 Druhé dělo

![Druhé dělo](pict/bonus_kanon.png)

- **Efekt:** Aktivuje druhé dělo, které střílí opačným směrem
- **Co dělá:** Máš nyní dvě děla - jedno střílí tam, kam míříš, druhé opačným směrem (180°)
- **Výhoda:** Dvojnásobná palebná síla
- **Dostupnost:** Můžeš mít pouze jeden za hru

---

### 💣 Extra miny

![Extra miny](pict/bonus_pocet_min.png)

- **Efekt:** Zdvojnásobí maximální počet min, které můžeš položit
- **Co dělá:** Můžeš položit více min najednou
- **Výhoda:** Více min = lepší obrana a více pastí pro nepřátele
- **Dostupnost:** Můžeš mít pouze jeden za hru

---

### ⚡ Shockwave bonus

![Shockwave bonus](pict/bonus_shockwave.png)

- **Efekt:** Zdvojnásobí poloměr shockwave vlny
- **Co dělá:** Tvá noční obrana (shockwave) má nyní větší dosah
- **Výhoda:** Zničíš více nepřátel najednou v noci
- **Dostupnost:** Můžeš mít pouze jeden za hru

---

### 🎯 Naváděné miny

![Naváděné miny](pict/bonus_navadene_miny.png)

- **Efekt:** Aktivuje naváděné miny místo statických
- **Co dělá:** Místo statických min, které zůstávají na místě, se miny nyní aktivně pohybují a navádějí na nejbližšího nepřítele
- **Výhoda:** Míny samy hledají a útočí na nepřátele
- **Chování:** Naváděné miny mají podobnou logiku jako torpeda - plynule se otáčí a pohybují k cíli
- **Dostupnost:** Můžeš mít pouze jeden za hru

---

### ⏳ Časová brzda

![Časová brzda](pict/bonus_casova_brzda.png)

- **Efekt:** Na **5 sekund** zpomalí všechny nepřátele na polovinu
- **Použití:** Vyber kolečkem myši a stiskni kolečko. Během brzdy svítí kolem obrazovky tyrkysový rámeček.
- **Tip:** Ve dne stihneš přemířit na ocas hada, v noci správně načasovat shockwave
- **Dostupnost:** Jedna aktivace. Po použití může z UFO padnout znovu.

---

### 🟣 Světelná návnada

![Světelná návnada](pict/bonus_navnada.png)

- **Efekt:** Na místě kurzoru se na **4 sekundy** objeví blikající fialový hologram LightBota
- **Co dělá:** Pronásledující nepřátelé (Prudič, had, torpéda bez min) se stočí k hologramu místo k tobě. Hologram je nehmotný.
- **Tip:** Odlákej hada stranou a odkryj si jeho ocas
- **Dostupnost:** Jedna aktivace. Po použití může z UFO padnout znovu.

---

### 🤖 Buddy

![Buddy](pict/bonus_buddy_v2.png)

- **Efekt:** Na druhé straně obrazovky se na **7 sekund** objeví oranžový AI parťák a bojuje za tebe
- **Den:** Střílí dělem - nejdřív na to, co je mu nebezpečně blízko, jinak hlavně na velké nepřátele (Beran, Prudič, torpéda)
- **Noc:** Pouští vlny, když má nepřítele v dosahu - s pauzami, na Prudiče jich pustí několik za sebou
- **Co dělá:** Pronásledující nepřátelé (Prudič, had, torpéda bez min, naštvaný Pancéřník) jdou po něm místo po tobě
- **Pozor:** Zabije ho dotek čehokoli. Pohybuje se jen v malém okruhu a drží si odstup. Hada ani pasivního Pancéřníka neřeší.
- **Tvůj laser a vlna mu neublíží.** Body za jeho zásahy dostáváš ty.
- **Použití:** Vyber ho kolečkem myši v bočním panelu a stiskni kolečko, **Q** nebo **Enter**. Nejde použít zároveň se Světelnou návnadou.
- **Dostupnost:** Jedna aktivace. Po použití může z UFO padnout znovu.

---

### 🔺 Průrazný laser

![Průrazný laser](pict/bonus_prurazny_laser.png)

- **Efekt:** Každý denní výstřel zasáhne až **3 nepřátele v řadě**
- **Použití:** Funguje automaticky, nic se neaktivuje
- **Tip:** Proti vlnám hvězd se vyplatí počkat, až se cíle srovnají do řady
- **Dostupnost:** Můžeš mít pouze jeden za hru

---

## Ovládání

- **A/D** nebo **Šipky doleva/doprava** - otáčení děla
- **Levé tlačítko myši** - výstřel laserem (den) nebo shockwave (noc)
- **Pravé tlačítko myši** - položení miny
- **Kolečko myši (otočení)** - výběr předmětu: návnada / brzda / světelná bomba. Vybraný předmět je vpravo na okraji obrazovky, šipky se ukážou, když máš víc předmětů.
- **Kolečko myši (stisk)**, **Q** nebo **Enter** - použití vybraného předmětu
- **P** - pauza (dalším stiskem P pokračuješ)

---

**Hodně štěstí, LightBot!** 🚀

