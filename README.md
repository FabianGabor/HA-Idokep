# Időkép Home Assistant integráció

Ez a Home Assistant egyéni integráció az [idokep.hu](https://www.idokep.hu) adatait hozza be: aktuális időjárást, óránkénti (36 órás) és napi (30 napos) előrejelzést, valamint az Időkép időjárási figyelmeztetéseit. Az adatok egy időjárás entitásban, szenzorokban és bináris szenzorokban jelennek meg.

Az Időkép nem kínál nyilvános API-t, ezért az integráció a nyilvános weboldalakat olvassa be (HTML feldolgozás). Felhasználói fiók vagy API kulcs nem kell.

## Követelmények

- Home Assistant **2026.10.0** vagy újabb
- Önálló Home Assistant Core telepítésnél Python **3.14**
- Magyarországi település, amelyet az idokep.hu ismer

## Telepítés HACS-on keresztül

1. **Hozzáadás a HACS-hoz:**
   - Nyisd meg a Home Assistantot böngészőben, és navigálj a **HACS** menüponthoz.
   - Kattints a jobb felső sarokban a **⋮** gombra, és válaszd az **Egyedi repók** menüpontot.
   - Add hozzá ennek a tárolónak az URL-jét: `https://github.com/FabianGabor/HA-Idokep`
   - Típusnak válaszd az `Integráció` (Integration) lehetőséget.
2. **Telepítés:** a HACS-ban keresd meg az „Időkép” integrációt, kattints a **Letöltés** gombra, majd indítsd újra a Home Assistantot.

### Kézi telepítés

Másold a `custom_components/idokep` mappát a Home Assistant konfigurációs könyvtárának `custom_components` mappájába, majd indítsd újra a Home Assistantot.

## Beállítás

1. Menj a **Beállítások > Eszközök és szolgáltatások** oldalra.
2. Kattints a **+ Integráció hozzáadása** gombra, és keresd meg az „Időkép” integrációt.
3. Add meg a helyszínt.

| Paraméter | Leírás |
|---|---|
| **Helyszín** | A település neve úgy, ahogy az idokep.hu címében szerepel, pl. `Budapest`, `Győr`, `Szentendre` (a `https://www.idokep.hu/idojaras/Győr` oldal alapján). Ékezetekkel és anélkül is megadható. |

Mentéskor az integráció lekéri a helyszín oldalát. Ha a webhely nem érhető el, vagy az Időkép nem ismeri a települést, hibaüzenetet kapsz. Ilyenkor az Időkép ugyanis csendben Budapest adatait adná vissza.

Több helyszín is felvehető, mindegyik külön bejegyzésként. Ugyanaz a helyszín csak egyszer adható hozzá.

### Helyszín módosítása

A bejegyzés menüjében (**⋮ > Újrakonfigurálás**) a helyszín módosítható. Az entitások és az entitásazonosítók megmaradnak.

Az integrációnak nincsenek további beállításai.

## Entitások

Minden helyszínhez egy „Időkép” szolgáltatás-eszköz tartozik a következő entitásokkal. Az alábbi entitásazonosítók az új telepítések alapértelmezései; a korábban létrehozott entitások megtartják a saját azonosítójukat.

### Időjárás

| Entitás | Leírás |
|---|---|
| `weather.idokep_<helyszín>` | Aktuális állapot és hőmérséklet, óránkénti és napi előrejelzés (`weather.get_forecasts` akcióval kérhető le). Napsütéses állapot napnyugta után `clear-night`-ként jelenik meg. |

További attribútumok: `precipitation` (a mai napra várt csapadék, mm), `precipitation_probability` (az aktuális órára, %), `short_forecast` (rövid szöveges előrejelzés).

### Szenzorok

| Entitás | Leírás |
|---|---|
| Temperature | Aktuális hőmérséklet (°C) |
| Weather condition | Időjárási állapot (Home Assistant állapotkód, pl. `cloudy`) |
| Weather condition (Hungarian) | Az Időkép eredeti magyar szövege. **Alapértelmezetten kikapcsolva.** |
| Sunrise / Sunset | Napkelte és napnyugta időpontja |
| Short forecast | Rövid szöveges előrejelzés |

### Bináris szenzorok

| Entitás | Leírás |
|---|---|
| Weather alert | Bármilyen figyelmeztetés aktív. Attribútumok: `alert_count`, `yellow_alerts`, `orange_alerts`, `red_alerts`, `alerts` |
| Yellow / Orange / Red weather alert | Az adott szintű figyelmeztetés aktív. Attribútumok: `alert_count`, `alerts` |
| Storm expected in next hour | Zivatar várható a következő órában |
| Időkép connectivity | Diagnosztikai szenzor: sikeres volt-e az utolsó frissítés |

### Kapcsoló

| Entitás | Leírás |
|---|---|
| `switch.integration_switch` | Korábbi verziókból megtartott kapcsoló, hogy a rá hivatkozó automatizálások ne romoljanak el. Mindig kikapcsolt állapotú; be- vagy kikapcsolása csak egy adatfrissítést kér. |

A figyelmeztetésekről és az automatizálási példákról bővebben a [WEATHER_ALERTS.md](WEATHER_ALERTS.md) fájlban olvashatsz.

## Adatfrissítés

| Oldal | Tartalom | Frissítés |
|---|---|---|
| `/idojaras/<helyszín>` | Aktuális időjárás, napkelte és napnyugta, mai csapadék | 15 percenként |
| `/elorejelzes/<helyszín>` | Óránkénti előrejelzés és figyelmeztetések | 30 percenként |
| `/30napos/<helyszín>` | Napi előrejelzés | 60 percenként |

Indításkor egyszer mindhárom oldal letöltődik, utána rendszerint 15 percenként frissül az aktuális oldal; amikor esedékes, az előrejelzésoldalak is letöltődnek. Az Időkép saját frissítési gyakorisága nem ismert. A feldolgozás a Home Assistant eseményhurkán kívül fut, és csak a ténylegesen megváltozott adatok kerülnek az adatbázisba.

Ha az előrejelzés-oldalak egyike átmenetileg nem érhető el, az utolsó sikeresen letöltött előrejelzés marad meg; a már elmúlt órák és napok kiesnek belőle. Ha az aktuális időjárás oldala nem érhető el, az entitások „nem elérhető” állapotba kerülnek, és a következő sikeres frissítéskor maguktól helyreállnak.

## Felhasználási példák

- Értesítés narancs vagy piros figyelmeztetés esetén
- Redőny vagy napellenző behúzása, ha zivatar várható a következő órában
- Öntözés kihagyása, ha a mai napra csapadék várható
- Időjárás-kártya a műszerfalon óránkénti vagy napi előrejelzéssel

```yaml
automation:
  - alias: "Napellenző behúzása zivatar előtt"
    triggers:
      - trigger: state
        entity_id: binary_sensor.idokep_storm_expected_in_next_hour
        to: "on"
    actions:
      - action: cover.close_cover
        target:
          entity_id: cover.napellenzo

  - alias: "Öntözés kihagyása esős napon"
    triggers:
      - trigger: time
        at: "06:00:00"
    conditions:
      - condition: template
        value_template: "{{ (state_attr('weather.idokep_budapest', 'precipitation') or 0) < 2 }}"
    actions:
      - action: switch.turn_on
        target:
          entity_id: switch.ontozes
```

Az előrejelzés lekérése sablonhoz:

```yaml
actions:
  - action: weather.get_forecasts
    target:
      entity_id: weather.idokep_budapest
    data:
      type: daily
    response_variable: elorejelzes
  - action: notify.mobile_app
    data:
      message: >
        Holnap: {{ elorejelzes['weather.idokep_budapest'].forecast[1].temperature }} °C
```

## Ismert korlátok

- Az adatok weboldalról származnak. Ha az Időkép megváltoztatja az oldal felépítését, a feldolgozás elromolhat. Ilyenkor az entitások nem elérhetők lesznek, és a **Javítások** között hibajelzés jelenik meg.
- Csak magyarországi települések támogatottak. Ismeretlen helyszínnél az Időkép Budapest adatait adja; ezt az integráció felismeri, és javítási figyelmeztetést jelenít meg.
- A hőmérsékletek egész fokban érhetők el.
- Óránkénti csapadékmennyiség (mm) az oldalon általában nincs, ezért az óránkénti előrejelzésben többnyire csak a csapadék valószínűsége szerepel.
- A figyelmeztetések szövege magyar nyelvű, ahogy az Időképen megjelenik.
- Ha az Időkép olyan időjárási állapotot jelez, amelyet az integráció még nem ismer, az állapot üres lesz, és a naplóban egyszer figyelmeztetés jelenik meg. Kérlek, jelezd ezt egy issue-ban.

## Hibaelhárítás

- **Az entitások nem elérhetők:** nézd meg az *Időkép connectivity* szenzort és a Home Assistant naplót. Átmeneti hálózati hibánál az integráció magától helyreáll.
- **„Időkép data cannot be read” javítási figyelmeztetés:** az oldal többször egymás után nem volt feldolgozható, valószínűleg megváltozott a felépítése. Frissíts a legújabb verzióra, vagy nyiss egy issue-t.
- **„Időkép does not know the location” figyelmeztetés:** a helyszín neve nem egyezik az Időkép által ismerttel. Javítsd a bejegyzés újrakonfigurálásával.
- **A beállítás „cannot connect” hibával megáll:** ellenőrizd, hogy a Home Assistant eléri-e a `https://www.idokep.hu` címet.
- **Hibabejelentéshez:** töltsd le a diagnosztikai adatokat (bejegyzés menüje > **Diagnosztika letöltése**), és kapcsold be a részletes naplózást:

```yaml
logger:
  logs:
    custom_components.idokep: debug
```

## Eltávolítás

1. **Beállítások > Eszközök és szolgáltatások > Időkép**: minden bejegyzésnél válaszd a **⋮ > Törlés** lehetőséget.
2. HACS-ban az Időkép integrációnál válaszd az **Eltávolítás** lehetőséget (kézi telepítésnél töröld a `custom_components/idokep` mappát).
3. Indítsd újra a Home Assistantot.

## Frissítés korábbi verzióról

- Az entitásazonosítók és a beállítások megmaradnak.
- A korábban külön eszközön lévő időjárás entitás átkerül a helyszín fő „Időkép” eszközére; az üres régi eszköz törlődik.
- A korábbi „Integration Switch” kapcsoló megmarad `switch.integration_switch` azonosítóval (több helyszínnél `_2`, `_3` stb. utótaggal). Mostantól egyedi azonosítója is van, így a felületen átnevezhető vagy letiltható.
- Az időjárás entitás `temperature`, `temperature_unit` és `precipitation_unit` extra attribútumai megszűntek; ezek a szabványos attribútumokban érhetők el.
- A `precipitation` attribútum mostantól a mai napra várt csapadék. Az óránkénti csapadék csak akkor szerepel, ha az oldal ténylegesen mm értéket közöl.

## Hibák, fejlesztés

Hibát vagy javaslatot a [GitHub issue-k](https://github.com/FabianGabor/HA-Idokep/issues) között jelezhetsz. A fejlesztői tudnivalók a [CONTRIBUTING.md](CONTRIBUTING.md) fájlban találhatók.