# Időjárási riasztások

## Áttekintés

Az integráció az Időkép időjárási riasztásait bináris szenzorokként jeleníti meg. A szenzorok állapota jelzi, hogy van-e aktív riasztás; az attribútumaik a riasztások részleteit tartalmazzák. A riasztásokat az óránkénti előrejelzés oldaláról olvassa be, amely 30 percenként frissül. A riasztások szintjét típusonként külön szenzorok is mutatják, lásd: [Riasztások típusonként](#riasztások-típusonként).

Az alábbi entitásazonosítók az új helyszínek alapértelmezései magyar nyelvű Home Assistantban; a `<település>` a helyszín neve ékezet nélkül. A korábbi verziók által létrehozott entitások megtartják az azonosítójukat. Ezeket a **Beállítások > Eszközök és szolgáltatások > Időkép** alatt találod.

## Bináris szenzorok

Az integráció az alábbi bináris szenzorokat hozza létre az időjárási riasztásokhoz:

### 1. Összesített időjárási riasztás (`binary_sensor.idokep_<település>_idojarasi_riasztas`)

**Célja:** jelzi, ha bármilyen időjárási riasztás aktív.

**Állapota:**
- `on` – legalább egy riasztás aktív
- `off` – nincs aktív riasztás

**Attribútumai:**
```yaml
alert_count: 2              # Az aktív riasztások száma
yellow_alerts: 1            # A sárga riasztások száma
orange_alerts: 1            # A narancs riasztások száma
red_alerts: 0               # A piros riasztások száma
alerts:                     # Az összes riasztás részletes listája
  - level: "yellow"
    type: "wind"
    description: "Sárga riasztás szélre"
    icon_url: "https://www.idokep.hu/images/..."
  - level: "orange"
    type: "thunderstorm"
    description: "Narancs riasztás zivatar"
    icon_url: "https://www.idokep.hu/images/..."
```

### 2. Sárga riasztás szenzor (`binary_sensor.idokep_<település>_sarga_idojarasi_riasztas`)

**Célja:** jelzi, ha aktív sárga riasztás.

**Állapota:**
- `on` – legalább egy sárga riasztás aktív
- `off` – nincs sárga riasztás

**Attribútumai:**
```yaml
alert_count: 2              # A sárga riasztások száma
alerts:                     # A sárga riasztások listája
  - type: "wind"
    description: "Sárga riasztás szélre"
    icon_url: "https://www.idokep.hu/images/..."
  - type: "freezing_rain"
    description: "Sárga riasztás ónos esőre"
    icon_url: "https://www.idokep.hu/images/..."
```

### 3. Narancs riasztás szenzor (`binary_sensor.idokep_<település>_narancs_idojarasi_riasztas`)

**Célja:** jelzi, ha aktív narancs riasztás.

**Állapota:**
- `on` – legalább egy narancs riasztás aktív
- `off` – nincs narancs riasztás

**Attribútumai:**
```yaml
alert_count: 1              # A narancs riasztások száma
alerts:                     # A narancs riasztások listája
  - type: "thunderstorm"
    description: "Narancs riasztás zivatar"
    icon_url: "https://www.idokep.hu/images/..."
```

### 4. Piros riasztás szenzor (`binary_sensor.idokep_<település>_piros_idojarasi_riasztas`)

**Célja:** jelzi, ha aktív piros riasztás.

**Állapota:**
- `on` – legalább egy piros riasztás aktív
- `off` – nincs piros riasztás

**Attribútumai:**
```yaml
alert_count: 1              # A piros riasztások száma
alerts:                     # A piros riasztások listája
  - type: "storm"
    description: "Piros riasztás vihar"
    icon_url: "https://www.idokep.hu/images/..."
```

## Riasztások típusonként

Minden riasztástípusnak saját szenzora van, amelynek állapota a riasztás szintje. Az adatok az Időkép mobilalkalmazásának nem hivatalos API-jából származnak, és 15 percenként frissülnek.

| Entitás | Riasztás |
|---|---|
| `sensor.idokep_<település>_zivatarriasztas` | Zivatar |
| `sensor.idokep_<település>_szelriasztas` | Szél |
| `sensor.idokep_<település>_esoriasztas` | Eső |
| `sensor.idokep_<település>_onoseso_riasztas` | Ónos eső |
| `sensor.idokep_<település>_hofuvas_riasztas` | Hófúvás |
| `sensor.idokep_<település>_havazasriasztas` | Havazás |
| `sensor.idokep_<település>_kodriasztas` | Köd |
| `sensor.idokep_<település>_fagyriasztas` | Fagy |
| `sensor.idokep_<település>_hosegriasztas` | Hőség |

**Állapota:** „Nincs” (`none`), „Sárga” (`yellow`), „Narancs” (`orange`) vagy „Piros” (`red`); automatizálásban a zárójelben lévő értéket használd. Az állapot a pillanatnyi és a mai szint közül a magasabb.

**Attribútumai:**
```yaml
now: "yellow"               # A pillanatnyi szint
today: "orange"             # A mai napra kiadott szint
```

A havazásra, a ködre, a fagyra és a hőségre az Időkép csak mai szintet ad, ezért ezeknél a `now` üres. Ha egy várt szint hiányzik vagy nem olvasható, a másik szint pedig „Nincs”, az állapot ismeretlen lesz, nem „Nincs”.

Ha az API nem érhető el, legfeljebb 1 óráig, de éjfél után már nem az utolsó ismert szint látszik.

A bináris szenzorok továbbra is az óránkénti oldal riasztásait mutatják, ezért a két forrás között átmenetileg eltérés lehet.

## Napi időjárási jelenségek

A napi előrejelzés ikonjai (pl. „Köd”, „Hidegfront”, „Szeles nap”) nem hivatalos riasztások, és nincs színfokozatuk, ezért külön szenzorokban jelennek meg, és a fenti riasztásokat nem kapcsolják be. 15 percenként frissülnek, ezért éjfél után legfeljebb negyed óráig még az előző napot mutathatják.

Az Időkép este már nem mutatja az aznapi oszlopot. Az integráció ilyenkor éjfélig megőrzi a korábban látott mai jelenségeket. Ha a Home Assistant este indul újra, a mai jelenség állapota éjfélig ismeretlen.

- `sensor.idokep_<település>_mai_idojarasi_jelenseg`: a mára jelzett jelenség
- `sensor.idokep_<település>_holnapi_idojarasi_jelenseg`: a holnapra jelzett jelenség
- `sensor.idokep_<település>_kovetkezo_idojarasi_jelenseg`: a legközelebbi (akár mai) jelenség, a napja a `date` attribútumban van

Az állapot az Időkép saját szövege, pl. „Köd”; ha egy napra több jelenség is van, vesszővel elválasztva. Ha nincs jelenség, a felületen „Nincs” látszik, automatizálásban ennek az értéke `none`.

Mindhárom szenzor `phenomena` attribútuma felsorolja a jelenségeket:

```yaml
phenomena:
  - date: "2026-12-21"
    type: "cold_front"
    description: "Hidegfront"
```

A `type` értéke a lenti táblázat szerinti, vagy `cold_front` (hidegfront), illetve `warm_front` (melegfront). Az ismeretlen jelenségek típusa `general`.

## Riasztástípusok

Az integráció az alábbi riasztástípusokat ismeri fel és alakítja egységes értékekké:

| Magyar kifejezés | Típus értéke | Leírás |
|---------------|--------------|-------------|
| ónos eső | freezing_rain | Ónos eső miatti riasztás |
| vihar | storm | Vihar miatti riasztás |
| zivatar | thunderstorm | Zivatar miatti riasztás |
| szél | wind | Szél miatti riasztás |
| hó | snow | Havazás miatti riasztás |
| eső | rain | Eső miatti riasztás |
| köd | fog | Köd miatti riasztás |
| hőség | heat | Hőség miatti riasztás |
| hideg | cold | Hideg miatti riasztás |
| fagy | frost | Fagy miatti riasztás |

## Adatforrások

A típusonkénti szintek a mobil API `current_weather` válaszából származnak. A bináris szenzorokhoz az integráció az Időkép weboldalának három részéből olvassa ki a riasztásokat:

### 1. Általános riasztási sáv (az oldal tetején)
```html
<div class="container ik alert-bar yellow p-0" id="topalertbar">
    <a href="/radar#riasztas">
        <i class="fas fa-fw fa-exclamation-triangle"></i>
        Sárga riasztás ónos esőre
    </a>
</div>
```

### 2. Figyelmeztetés az előrejelzés fölött
```html
<div class="background selectiveYellow inlineWeatherAlert">
    <i class="fas fa-fw fa-exclamation-triangle"></i>
    Sárga figyelmeztetés sűrű ködre
</div>
```

Az első két helyről származó riasztásokhoz nem tartozik ikon, ezért náluk az `icon_url` értéke `null`.

### 3. Az óránkénti előrejelzés riasztásai
```html
<div class="ik genericHourlyAlert">
    <a class="ik d-block w-100 hover-over"
       data-bs-content="Sárga riasztás ónos esőre">
        <img class="ik forecast-alert-icon"
             src="/images/elore3/figyikonok2/onoseso.png">
    </a>
</div>
```

## Automatizálási példák

### 1. példa: Értesítés bármilyen riasztásról
```yaml
automation:
  - alias: "Időjárási riasztás értesítés"
    triggers:
      - trigger: state
        entity_id: binary_sensor.idokep_budapest_idojarasi_riasztas
        to: 'on'
    actions:
      - action: notify.mobile_app
        data:
          title: "Időjárási riasztás!"
          message: >
            {{ state_attr('binary_sensor.idokep_budapest_idojarasi_riasztas', 'alert_count') }}
            aktív riasztás
```

### 2. példa: Súlyos piros riasztás
```yaml
automation:
  - alias: "Súlyos időjárási riasztás"
    triggers:
      - trigger: state
        entity_id: binary_sensor.idokep_budapest_piros_idojarasi_riasztas
        to: 'on'
    actions:
      - action: notify.mobile_app
        data:
          title: "🚨 SÚLYOS IDŐJÁRÁSI RIASZTÁS"
          message: >
            {% for alert in state_attr('binary_sensor.idokep_budapest_piros_idojarasi_riasztas', 'alerts') %}
            {{ alert.description }}
            {% endfor %}
          data:
            priority: high
            sound: alarm.mp3
```

### 3. példa: Többféle riasztás
```yaml
automation:
  - alias: "Szél- és zivatariasztás"
    triggers:
      - trigger: state
        entity_id: binary_sensor.idokep_budapest_sarga_idojarasi_riasztas
        to: 'on'
      - trigger: state
        entity_id: binary_sensor.idokep_budapest_narancs_idojarasi_riasztas
        to: 'on'
    conditions:
      - condition: template
        value_template: >
          {% set yellow = state_attr('binary_sensor.idokep_budapest_sarga_idojarasi_riasztas', 'alerts') or [] %}
          {% set orange = state_attr('binary_sensor.idokep_budapest_narancs_idojarasi_riasztas', 'alerts') or [] %}
          {% set all_alerts = yellow + orange %}
          {{ all_alerts | selectattr('type', 'eq', 'wind') | list | length > 0
             and all_alerts | selectattr('type', 'eq', 'thunderstorm') | list | length > 0 }}
    actions:
      - action: notify.mobile_app
        data:
          message: "Figyelem: szél- és zivatariasztás is aktív!"
```

### 4. példa: Narancs vagy piros szélriasztás
```yaml
automation:
  - alias: "Napellenző behúzása szélriasztáskor"
    triggers:
      - trigger: state
        entity_id: sensor.idokep_budapest_szelriasztas
        to:
          - 'orange'
          - 'red'
    actions:
      - action: cover.close_cover
        target:
          entity_id: cover.napellenzo
```

### 5. példa: Irányítópultkártya
```yaml
type: entities
title: Időjárási riasztások
entities:
  - entity: binary_sensor.idokep_budapest_idojarasi_riasztas
    name: Van aktív riasztás
  - type: attribute
    entity: binary_sensor.idokep_budapest_idojarasi_riasztas
    attribute: alert_count
    name: Riasztások száma
  - entity: binary_sensor.idokep_budapest_sarga_idojarasi_riasztas
    name: Sárga riasztások
  - entity: binary_sensor.idokep_budapest_narancs_idojarasi_riasztas
    name: Narancs riasztások
  - entity: binary_sensor.idokep_budapest_piros_idojarasi_riasztas
    name: Piros riasztások
```

Azok a riasztások, amelyek szövege egyik fenti kifejezésre sem illeszkedik, a `general` típust kapják.

## Technikai megvalósítás

- A `parser.py` tiszta függvényekkel dolgozza fel a riasztási sávot, az előrejelzés fölötti figyelmeztetést és az óránkénti riasztásokat, Home Assistant-importok nélkül. Kiszűri az ismétlődéseket, és szint szerint csoportosítja a riasztásokat.
- A koordinátor 30 percenként tölti le az óránkénti oldalt. Ha ez nem sikerül, a korábbi riasztások maradnak érvényben.
- A `binary_sensor.py` az `EntityDescription` segítségével írja le a riasztási szenzorokat. Az adatbázis méretének csökkentése érdekében a riasztások `alerts` attribútuma (`binary_sensor.py`) és a jelenségszenzorok `phenomena` attribútuma (`sensor.py`) nem kerül a recorderbe (`_unrecorded_attributes`).
- Tesztek: `tests/test_parser.py` (feldolgozás, ismétlődések kiszűrése, csoportosítás) és `tests/test_binary_sensor.py` (entitásállapotok és attribútumok).