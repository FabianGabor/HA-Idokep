<img alt="A következő 36 óra Budapesten egyetlen égbolt-panorámán: hőmérsékleti görbe, naplemente, holdas éjszaka, másnapi eső, sárga ködfigyelmeztetés, csapadékvalószínűség és szélsebesség" src="https://raw.githubusercontent.com/FabianGabor/HA-Idokep/main/docs/images/panorama-sotet.webp">

<h1 align="center">Időkép a Home Assistantban</h1>

<p align="center">
  <strong>Magyarország időjárása a saját okosotthonodban.</strong><br>
  Előrejelzés, riasztások, radar és valódi mérések egyetlen integrációban, ingyen, regisztráció nélkül.
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=FabianGabor&repository=HA-Idokep&category=integration"><img alt="Időkép hozzáadása a HACS-hoz" src="https://my.home-assistant.io/badges/hacs_repository.svg"></a>
</p>

<p align="center">
  <a href="#telepítés-hacs-on-keresztül">Telepítés</a> ·
  <a href="#beállítás">Beállítás</a> ·
  <a href="#kártyák">Kártyák</a> ·
  <a href="#entitások">Entitások</a> ·
  <a href="#felhasználási-példák">Automatizálási példák</a>
</p>

## Tervezz egy hónapra előre

A következő 36 órát óránként látod, a következő 30 napot naponta: hőmérséklet, csapadék, szél, és az is, mikor várható köd, hidegfront vagy szeles nap.

<img alt="Napi legmagasabb és legalacsonyabb hőmérséklet, csapadék és időjárási jelenségek a következő 30 napra" src="https://raw.githubusercontent.com/FabianGabor/HA-Idokep/main/docs/images/30-nap-sotet.webp">

## Tudd meg, mielőtt odaér

Zivatar, szél, eső, ónos eső, hófúvás, havazás, köd, fagy és hőség: mind a kilenc veszélyt külön figyelheted, a saját sárga, narancs vagy piros szintjével. Külön szenzor jelzi, ha a következő órában vihar várható.

<img alt="Az érvényes figyelmeztetések szintenként, a vihar-előrejelzés, és a kilenc riasztástípus, köztük a sárga ködriasztás" src="https://raw.githubusercontent.com/FabianGabor/HA-Idokep/main/docs/images/riasztasok-sotet.webp">

## Bízd az otthonodra

Az időjárásból automatizálás lesz, te pedig foglalkozhatsz mással.

| Ha… | …akkor az otthonod |
|---|---|
| zivatar várható a következő órában | behúzza a napellenzőt |
| mára eső várható | kihagyja az öntözést |
| narancs vagy piros riasztás lép életbe | értesítést küld a telefonodra |
| mára fagyriasztás van érvényben | emlékeztet, hogy vidd be a növényeket |

Az első kettőt készen kimásolhatod a [felhasználási példák](#felhasználási-példák) közül, a riasztásokhoz pedig a [WEATHER_ALERTS.md](WEATHER_ALERTS.md) ad mintákat.

## Mérés a szomszédból

Az Időkép felhasználóinak időjárás-állomásai helyben mért adatokat adnak a környékedről. Vedd fel a sajátodat vagy a legközelebbit, és adj mellé tartalékot: ha az egyik leáll, a tartalék automatikusan átveszi a helyét.

<img alt="Két budapesti időjárás-állomás mérései: hőmérséklet, páratartalom, légnyomás, szél és csapadék, a tartalék állomás jelölésével" src="https://raw.githubusercontent.com/FabianGabor/HA-Idokep/main/docs/images/allomasok-sotet.webp">

## Nézd, merre tart az eső

A radarkép az ország pillanatnyi csapadékát mutatja, a radarvideó pedig az elmúlt másfél órát és a következő másfél óra előrejelzését.

<img alt="Az Időkép országos radarképe és mellette a radarvideó" src="https://raw.githubusercontent.com/FabianGabor/HA-Idokep/main/docs/images/radar-sotet.webp">

## Lásd, amit az észlelők látnak

Az Időkép észlelőinek friss jelentései a Home Assistant saját Térkép kártyáján jelennek meg, a választott területen.

<img alt="Budapest környéki Időkép-észlelések a Térkép kártyán" src="https://raw.githubusercontent.com/FabianGabor/HA-Idokep/main/docs/images/terkep-sotet.webp">

## Otthon, nyaraló, nagyszülők

Annyi települést veszel fel, amennyit szeretnél, a budapesti kerületeket is külön. Mindegyik saját előrejelzést, riasztásokat és állomásokat kap.

<img alt="Győr és Debrecen aktuális időjárása egymás mellett, a helyi állomásokon mért hőmérséklettel" src="https://raw.githubusercontent.com/FabianGabor/HA-Idokep/main/docs/images/helyszinek-sotet.webp">

<details>
<summary><strong>Így néz ki telefonon</strong></summary>

<img alt="A bemutató irányítópult telefonon, sötét módban" src="https://raw.githubusercontent.com/FabianGabor/HA-Idokep/main/docs/images/mobil.webp" width="390">

</details>

## Kezdd el most

1. Add hozzá a HACS-hoz az alábbi gombbal, és töltsd le.
2. Indítsd újra a Home Assistantot.
3. Vedd fel az Időkép integrációt, és írd be a településed nevét.

Nem kell hozzá felhasználói fiók, API-kulcs vagy YAML. Ha az Időkép tartósan nem érhető el, a riasztások „nem elérhető” állapotba kerülnek, és nem jeleznek tévesen.

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=FabianGabor&repository=HA-Idokep&category=integration"><img alt="Időkép hozzáadása a HACS-hoz" src="https://my.home-assistant.io/badges/hacs_repository.svg"></a>
</p>

<sub>A képek egy bemutató irányítópultról készültek, valódi Időkép-adatokkal. A rajtuk látható kártyák nagy részét az integrációval együtt megkapod, lásd: [Kártyák](#kártyák). Az integráció közösségi fejlesztés, nem az Időkép hivatalos terméke.</sub>

---

## Követelmények

- Home Assistant **2026.10.0** vagy újabb
- A Python-függőségeket a Home Assistant kezeli; külön telepítésük nem szükséges
- Magyarországi település, amelyet az idokep.hu ismer

## Telepítés HACS-on keresztül

[![Időkép hozzáadása a HACS-hoz](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=FabianGabor&repository=HA-Idokep&category=integration)

1. **Hozzáadás a HACS-hoz:** kattints a fenti gombra, vagy:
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
| **Helyszín** | A település neve úgy, ahogy az idokep.hu címében szerepel, pl. `Budapest`, `Győr`, `Szentendre` (a `https://www.idokep.hu/idojaras/Győr` oldal alapján). Ékezetekkel és anélkül is megadható. Budapesti kerület: `Budapest XI. ker`; a `Budapest XI. kerület`, `Budapest 11. kerület` és `XI. kerület` alak is jó. |

Mentéskor az integráció lekéri a helyszín oldalát. Ha a webhely nem érhető el, vagy az Időkép nem ismeri a települést, hibaüzenetet kapsz. Ilyenkor az Időkép ugyanis csendben Budapest adatait adná vissza. Sikeres beállításkor az integráció kiírja a felismert helyszínt, és a bejegyzés is ezt a nevet kapja.

Több helyszín is felvehető, mindegyik külön bejegyzésként. Ugyanaz a helyszín csak egyszer adható hozzá. A budapesti kerületek külön helyszínek, saját adatokkal.

### Helyszín módosítása

A bejegyzés menüjében (**⋮ > Újrakonfigurálás**) a helyszín módosítható. Az entitások és az entitásazonosítók megmaradnak, az eszköz neve az új helyszínre változik.

### Időjárás-állomás hozzáadása

Egy helyszínhez az Időkép felhasználóinak időjárás-állomásait is felveheted, a sajátodat vagy bárki másét:

1. Keresd meg az állomást az idokep.hu oldalon, és nyisd meg az oldalát, pl. `https://www.idokep.hu/automata/felhasznalonev`.
2. A **Beállítások > Eszközök és szolgáltatások > Időkép** oldalon a helyszín **⋮** menüjében válaszd az **Időjárás-állomás hozzáadása** lehetőséget.
3. Add meg a felhasználónevet (a cím `automata/` utáni részét), vagy másold be a teljes címet.

Egy helyszínhez több állomás is tartozhat, és az állomásnak nem kell a településen lennie. Törölni ugyanitt, az állomás **⋮** menüjében tudod.

Ha több állomást adsz hozzá, a helyszín *Mért…* szenzorai automatikusan átváltanak a következőre, amikor egy állomásnak már nincs 1 óránál frissebb adata. Alapból a hozzáadás sorrendje számít. Ha mást szeretnél, az állomásnál válaszd a **Sorrend módosítása** lehetőséget, és add meg, hányadik legyen az állomás.

### Észlelések területe

A bejegyzés **Beállítás** (fogaskerék) gombjával térképen megadhatod, melyik terület észleléseit mutassa az integráció. Alapból ez a Home Assistantban beállított otthon 80 km-es környezete. Ha a helyszín máshol van, vagy több helyszínt használsz, mozgasd a középpontot a településre.

## Entitások

Minden helyszínhez egy „Időkép <település>” szolgáltatás-eszköz tartozik a következő entitásokkal.

### Entitásazonosítók

Az új helyszínek entitásainak azonosítója `<típus>.idokep_<település>_<entitás neve>`, például `sensor.idokep_nyiregyhaza_homerseklet`. Az entitások neve magyar nyelvű Home Assistantban magyar, más nyelven angol; a leírás a magyar neveket használja. Ha az eszköz helyiséghez van rendelve, a Home Assistant alapból a helyiség nevét is az azonosító elejére teszi (például `sensor.nappali_idokep_nyiregyhaza_homerseklet`). Ez a később létrejövő entitásokra és az azonosítók újragenerálására is igaz. Ha átnevezted az eszközt, az „Időkép <település>” helyett a saját neved kerül az azonosítóba.

A korábban létrehozott entitások megtartják az azonosítójukat, ezért a kártyák és az automatizálások frissítés után is működnek. Ha a régieket is az új formára állítanád, nyisd meg az „Időkép <település>” eszközt, és a **⋮** menüben válaszd az **Entitásazonosítók újragenerálása** (angolul *Recreate entity IDs*) lehetőséget. A Home Assistant előbb megmutatja a régi és az új azonosítókat. A kártyákban, automatizálásokban és sablonokban használt azonosítókat ezután kézzel kell átírni.

### Időjárás

| Entitás | Leírás |
|---|---|
| `weather.idokep_<település>` | Aktuális állapot és hőmérséklet, óránkénti és napi előrejelzés (`weather.get_forecasts` akcióval kérhető le). Napsütéses állapot napnyugta után `clear-night`-ként jelenik meg. |

Az óránkénti előrejelzés a szelet is tartalmazza: `wind_bearing` az irány fokban (ahonnan a szél fúj), `wind_description` az Időkép saját szövege, pl. „Mérsékelt déli szél”. A `wind_speed` a szélsebesség km/h-ban, az Időkép mobilalkalmazásának nem hivatalos API-jából. Ha az API egy óránál tovább nem érhető el, a `wind_speed` hiányzik, a többi adat megmarad.

További attribútumok: `precipitation` (a mai napra várt csapadék, mm; esti újraindítás után éjfélig üres), `precipitation_probability` (az aktuális órára, %), `short_forecast` (rövid szöveges előrejelzés).

### Szenzorok

| Entitás | Leírás |
|---|---|
| Hőmérséklet | Aktuális hőmérséklet (°C) |
| Időjárási állapot | Időjárási állapot (Home Assistant állapotkód, pl. `cloudy`) |
| Időjárás leírása | Az Időkép eredeti magyar szövege. **Alapértelmezetten kikapcsolva.** |
| Napkelte / Napnyugta | Napkelte és napnyugta időpontja |
| Rövid előrejelzés | Rövid szöveges előrejelzés |
| Mai / Holnapi időjárási jelenség | A napi előrejelzésben mára, illetve holnapra jelzett időjárási jelenség az Időkép saját szövegével, pl. „Köd” vagy „Szeles nap”. Ha nincs ilyen, „Nincs” (`none`). A `phenomena` attribútumban a jelenségek dátuma (`date`), típusa (`type`) és szövege (`description`) szerepel |
| Következő időjárási jelenség | A legközelebbi (akár mai) jelzett jelenség. A napja a `date` attribútumban van, a `phenomena` attribútum a következő kb. két hét összes jelenségét felsorolja |
| Zivatar-, Szél-, Eső-, Ónoseső-, Hófúvás-, Havazás-, Köd-, Fagy- és Hőségriasztás | Típusonként egy szenzor, állapota az adott riasztás szintje: „Nincs” (`none`), „Sárga” (`yellow`), „Narancs” (`orange`) vagy „Piros” (`red`). A `now` attribútum a pillanatnyi, a `today` a mai szint, az állapot a kettő közül a magasabb. Részletek: [WEATHER_ALERTS.md](WEATHER_ALERTS.md) |

### Radar (kamera)

| Entitás | Leírás |
|---|---|
| Radarkép | Az Időkép aktuális országos radarképe |
| Radarvideó | Az Időkép radarvideója: az elmúlt kb. másfél óra csapadékmozgása és a következő kb. másfél óra előrejelzése, folyamatosan ismételve |

A radar az egész országot mutatja, ezért minden helyszínnél ugyanaz. A képet és a videót a Home Assistant csak akkor tölti le, amikor valaki megnézi (legfeljebb 5 percenként), és több helyszín esetén is csak egyszer. A videó az entitás részletes nézetében vagy élő nézetre állított kártyán indul el, máshol az állókép látszik:

```yaml
type: picture-entity
entity: camera.idokep_budapest_radarvideo
camera_view: live
show_state: false
```

### Időjárás-állomások

Minden hozzáadott állomás külön „Időkép <hely> (<felhasználónév>)” eszköz. Csak azokhoz az értékekhez jön létre szenzor, amelyeket az állomás ténylegesen mér.

| Entitás | Leírás |
|---|---|
| Hőmérséklet | °C |
| Páratartalom | % |
| Légnyomás | hPa |
| Szélirány | Fokban, ahonnan a szél fúj |
| Szélerő / Széllökés | Alapból km/h-ban, az entitás beállításainál átváltható |
| Csapadékintenzitás | mm/h |
| 24 órás csapadék | Az elmúlt 24 óra csapadéka (mm) |
| Utolsó mérés | Diagnosztikai szenzor: az állomás legutóbbi mérésének időpontja |

Az 1 óránál régebbi mérés nem jelenik meg: ha az állomás leáll, a szenzorai „nem elérhető” állapotba kerülnek, az *Utolsó mérés* pedig mutatja, mikor küldött adatot utoljára (legfeljebb egy napra visszamenőleg).

Legalább két állomásnál a helyszín „Időkép <település>” eszközén közös szenzorok is létrejönnek: *Mért hőmérséklet*, *Mért páratartalom*, *Mért légnyomás*, *Mért szélirány*, *Mért szélerő*, *Mért széllökés*, *Mért csapadékintenzitás* és *Mért 24 órás csapadék*. Mindegyik a sorrendben az első olyan állomás értékét mutatja, amelyiknek 1 óránál frissebb mérése van, ezért a különböző értékek más-más állomásról is származhatnak. A `station` attribútum mutatja, melyikről. Ha az előrébb álló állomás újra küld adatot, a szenzor visszavált rá. Egy-egy sikertelen lekérdezés miatt nem vált. Ha csak egy állomás marad, a közös szenzorok törlődnek.

### Észlelések (térkép)

Az [Időkép-térkép](https://www.idokep.hu/idokep) nagyjából az elmúlt egy órában beküldött észlelései. Csak a beállított területen belüliek jelennek meg.

| Entitás | Leírás |
|---|---|
| `geo_location.idokep_<település>_<észlelés helye>` | Egy-egy észlelés a térképen. Neve az észlelés helye, állapota a távolság (km), mert a Home Assistant ennél a típusnál mást nem enged. Az időjárás az ikonon és az attribútumokban látszik: `place`, `description`, `temperature` (ha van), `observed_at` |
| Legközelebbi észlelés (szenzor) | A legközelebbi észlelés időjárási állapota. Attribútumai: `place`, `distance` (km), `observed_at`, `description`, `temperature` |

Az észlelések az Időkép ikonjaival jelennek meg a **Térkép** kártyán, amely mozgatható és nagyítható. A forrás neve `idokep_` és a helyszín neve ékezet nélkül:

```yaml
type: map
geo_location_sources:
  - idokep_budapest
entities:
  - zone.home
```

Az ikonokat a böngésző közvetlenül az idokep.hu-ról tölti be. Az észlelések folyamatosan cserélődnek, ezért automatizáláshoz a szenzort használd, ne az egyes `geo_location` entitásokat.

### Bináris szenzorok

| Entitás | Leírás |
|---|---|
| Időjárási riasztás | Bármilyen figyelmeztetés aktív. Attribútumok: `alert_count`, `yellow_alerts`, `orange_alerts`, `red_alerts`, `alerts` |
| Sárga / Narancs / Piros időjárási riasztás | Az adott szintű figyelmeztetés aktív. Attribútumok: `alert_count`, `alerts` |
| Vihar várható az elkövetkező órában | Zivatar várható a következő órában |
| Elérhetőség | Diagnosztikai szenzor: sikeres volt-e az utolsó frissítés |

A figyelmeztetésekről és az automatizálási példákról bővebben a [WEATHER_ALERTS.md](WEATHER_ALERTS.md) fájlban olvashatsz.

## Kártyák

Az integrációval együtt hat irányítópult-kártya is települ. Nem kell hozzájuk külön HACS-letöltés vagy erőforrás, és mindegyik grafikus felületen állítható be.

1. Nyisd meg az irányítópultot, válaszd az **Irányítópult szerkesztése** (ceruza), majd a **Kártya hozzáadása** gombot.
2. A **Kártya szerint** lapon keress rá az „Időkép” szóra. Az **Entitás szerint** lapon egy Időkép entitást kiválasztva a hozzá illő kártyákat is felajánlja a Home Assistant.
3. Válaszd ki a helyszínt, és állítsd be a kártyát.

| Kártya | Mit mutat | Beállítások a helyszínen kívül |
|---|---|---|
| **Időkép panoráma** (`custom:idokep-panorama-card`) | A következő órák egyetlen égbolton: hőmérsékleti görbe, felhőzet, köd, csapadék, szél, napkelte és napnyugta, valamint az aktuális idő és figyelmeztetés | `hours`: órák száma (6–36, alapból 36) |
| **Időkép napi előrejelzés** (`custom:idokep-daily-card`) | Napi hőmérséklet, csapadék és időjárási jelenségek | `days`: napok száma (1–30, alapból 30), `hide_phenomena`, `hide_precipitation` |
| **Időkép mai áttekintés** (`custom:idokep-summary-card`) | Mai csapadék, mai és holnapi jelenség, legközelebbi észlelés, vihar a következő órában | `items`: a megjelenített adatok és a sorrendjük, alapból mindegyik (`precipitation`, `phenomenon_today`, `phenomenon_tomorrow`, `observation`, `storm`) |
| **Időkép riasztások** (`custom:idokep-alerts-card`) | Sárga, narancs és piros figyelmeztetések, és a riasztások típusonként | `hide_levels`, `hide_types`, `only_active`: csak az érvényben lévők |
| **Időkép időjárás-állomások** (`custom:idokep-stations-card`) | Az állomások mérései iránytűvel. Több állomásnál azé, amelyiknek friss adata van | `station`: egy kiválasztott állomás eszközazonosítója (a grafikus szerkesztő kitölti), `hide_stations`: az állomáslista elrejtése |
| **Időkép helyszínek** (`custom:idokep-locations-card`) | Több település aktuális időjárása egymás mellett | `entities`: a helyszínek listája (az `entity` helyett) |

A panorámán kívül mindegyiknek saját címet is adhatsz (`title`), vagy elrejtheted a címét (`hide_title`). A legtöbb adatra kattintva megnyílnak az entitás részletei; a panorámán egy órára mutatva vagy koppintva az adott óra adatai látszanak. A keskeny kártyákon a panoráma és a napi előrejelzés oldalra görgethető.

YAML-ben is megadhatók:

```yaml
type: custom:idokep-panorama-card
entity: weather.idokep_budapest
hours: 24
```

A kártyák a Home Assistant témájának színeit követik, világos és sötét módban is. A témában felülírható színek: `idokep-ground-color` (a panoráma talaja), `idokep-rain-color` (csapadék), `idokep-accent-color` (ikonok, szélirány) és `idokep-phenomenon-color` (időjárási jelenségek).

A radarhoz és az észlelések térképéhez a Home Assistant saját **Kép entitás** és **Térkép** kártyáját használd, ezek is grafikusan szerkeszthetők. A beállításuk a [Radar](#radar-kamera) és az [Észlelések](#észlelések-térkép) résznél található.

## Honnan származnak az adatok?

Az Időkép nem kínál hivatalos, nyilvános API-t. Az integráció ezért elsősorban a nyilvános weboldalakat olvassa be (HTML feldolgozás), a típusonkénti riasztásokat, az óránkénti szélsebességet és az időjárás-állomások méréseit pedig az Időkép mobilalkalmazásának nem hivatalos API-jából kéri le. Hogy ez mivel jár, az [Ismert korlátok](#ismert-korlátok) között olvasható.

## Adatfrissítés

| Oldal | Tartalom | Frissítés |
|---|---|---|
| `/idojaras/<helyszín>` | Aktuális időjárás, napkelte és napnyugta, mai csapadék, napi időjárási jelenségek | 15 percenként |
| `/elorejelzes/<helyszín>` | Óránkénti előrejelzés és figyelmeztetések | 30 percenként |
| Mobil API (`current_weather`) | Riasztási szintek típusonként | 15 percenként |
| `/30napos/<helyszín>` | Napi előrejelzés | 60 percenként |
| Mobil API (`weather`) | Óránkénti szélsebesség | 30 percenként |
| Mobil API (`station_measurements`) | Az időjárás-állomások mérései | 10 percenként, állomásonként |
| Időkép-térkép | Észlelések | 5 percenként, minden helyszínhez együtt egyszer |
| Radarkép és radarvideó | Országos radar | Csak megtekintéskor, legfeljebb 5 percenként |

Indításkor egyszer minden oldal letöltődik, utána rendszerint 15 percenként frissül az aktuális oldal és a riasztási szintek; amikor esedékes, az előrejelzésoldalak is letöltődnek. Az Időkép saját frissítési gyakorisága nem ismert. A feldolgozás a Home Assistant eseményhurkán kívül fut, és csak a ténylegesen megváltozott adatok kerülnek az adatbázisba.

Ha valamelyik előrejelzés-oldal átmenetileg nem érhető el, az utolsó sikeres adat legfeljebb 1 óráig (órás oldal) vagy 26 óráig (napi oldal) használható; ezután az elavult előrejelzés kimarad. Friss órás adatok nélkül a riasztást és zivatar-előrejelzést jelző bináris szenzorok „nem elérhető” állapotba kerülnek, nem jeleznek tévesen. A mobil API kiesése csak a típusonkénti riasztásszenzorokat, az állomásokat és a szélsebességet érinti: legfeljebb 1 óráig (a riasztási szint legkésőbb éjfélig) az utolsó ismert érték, utána a riasztásszenzorok „nem elérhető” állapotba kerülnek, a szélsebesség pedig kimarad az előrejelzésből. Ha az aktuális időjárás oldala nem érhető el, az időjárási entitás is „nem elérhető” lesz, és a következő sikeres frissítéskor magától helyreáll.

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
        entity_id: binary_sensor.idokep_budapest_vihar_varhato_az_elkovetkezo_oraban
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
        value_template: >
          {% set precipitation = state_attr('weather.idokep_budapest', 'precipitation') %}
          {{ precipitation is number and precipitation < 2 }}
    actions:
      - action: switch.turn_on
        target:
          entity_id: switch.ontozes
```

Az előrejelzés lekérése sablonhoz (a példa magyarországi időzónára állított Home Assistantot feltételez):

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
        {% set forecast = elorejelzes.get('weather.idokep_budapest', {}).get('forecast') or [] %}
        {% set holnap = (now().date() + timedelta(days=1)).isoformat() %}
        {% set nap = forecast | selectattr('datetime', 'eq', holnap) | first | default({}) %}
        {% if nap.get('temperature') is number %}
          Holnap: {{ nap.temperature }} °C
        {% else %}
          A holnapi előrejelzés nem érhető el.
        {% endif %}
```

## Ismert korlátok

- Az adatok weboldalról származnak. Ha az Időkép megváltoztatja az oldal felépítését, a feldolgozás elromolhat. Ha az aktuális oldal nem olvasható, az időjárási adatok nem érhetők el, és a Home Assistant naplója jelzi a hibát.
- A típusonkénti riasztások, az óránkénti szélsebesség és az állomások mérései az Időkép mobilalkalmazásának nem hivatalos API-jából származnak, amely bármikor megváltozhat vagy megszűnhet. A többi entitás ettől függetlenül működik.
- Az állomások magánszemélyek műszerei, a méréseiket az integráció csak a nyilvánvalóan hibás értékek kiszűrésével adja tovább.
- Csak magyarországi települések támogatottak. Ismeretlen helyszínnél az Időkép más település (gyakran Budapest) adatait adhatja; az integráció ezt felismeri, elutasítja a hibás adatot, és javítási figyelmeztetést jelenít meg.
- A helyszín hőmérsékletei egész fokban érhetők el (az állomások mérései tizedesekkel).
- Óránkénti csapadékmennyiség (mm) az oldalon általában nincs, ezért az óránkénti előrejelzésben többnyire csak a csapadék valószínűsége szerepel.
- Az óránkénti előrejelzésben nincs széllökés. A szélsebesség mértékegységét az Időkép nem közli; az értékek nagyságrendje és a szöveges leírások alapján km/h. A szöveges leírást a Home Assistant beépített időjárás-kártyája nem jeleníti meg.
- A figyelmeztetések szövege magyar nyelvű, ahogy az Időképen megjelenik.
- Ha az Időkép olyan időjárási állapotot jelez, amelyet az integráció még nem ismer, az állapot üres lesz, és a naplóban egyszer figyelmeztetés jelenik meg. Kérlek, jelezd ezt egy issue-ban.

## Hibaelhárítás

- **Az entitások nem elérhetők:** nézd meg az *Elérhetőség* szenzort és a Home Assistant naplót. Átmeneti hálózati hibánál az integráció magától helyreáll.
- **„Az Időkép adatai nem olvashatók” hiba beállításkor vagy feldolgozási hiba a naplóban:** próbáld újra később. Ha a hiba tartós és már a legújabb verziót használod, jelentsd a problémát a GitHubon.
- **„Az Időkép nem ismeri a helyszínt” figyelmeztetés:** a helyszín neve nem egyezik az Időkép által ismerttel. Javítsd a bejegyzés újrakonfigurálásával.
- **A weboldalon frissebb az előrejelzés:** a Home Assistant a következő ütemezett lekérésig a korábbi előrejelzést mutatja. Ellenőrzéshez töltsd újra az Időkép bejegyzést, majd kérd le újra a napi vagy órás adatokat a `weather.get_forecasts` akcióval.
- **A beállítás kapcsolódási hibával megáll:** ellenőrizd, hogy a Home Assistant eléri-e a `https://www.idokep.hu` címet.
- **Csak a típusonkénti riasztások vagy az állomások nem elérhetők:** ezekhez a Home Assistantnak a `https://androidapi.idokep.hu` címet is el kell érnie.
- **Az Időkép kártyák nem jelennek meg a kártyaválasztóban, vagy „Custom element doesn't exist” hiba látszik:** indítsd újra a Home Assistantot, majd töltsd újra az oldalt (a mobilalkalmazásban zárd be és nyisd meg újra). A Home Assistant csökkentett módjában az egyéni kártyák nem töltődnek be.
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

- Az integráció hat saját, grafikusan beállítható [kártyát](#kártyák) ad az irányítópultokhoz.
- Az óránkénti előrejelzésben megjelent a szélirány, a szélsebesség (km/h) és a szél szöveges leírása.
- Időkép-felhasználók időjárás-állomásai is hozzáadhatók, saját szenzorokkal. Több állomásnál a helyszín közös szenzorai automatikusan átváltanak arra, amelyik friss adatot küld.
- Új szenzorok mutatják riasztástípusonként (zivatar, szél, eső, ónos eső, hófúvás, havazás, köd, fagy, hőség) az aktuális és a mai szintet. A meglévő riasztásszenzorok az előrejelzés fölött kiírt, egész napra szóló figyelmeztetést (pl. „Sárga figyelmeztetés sűrű ködre”) is jelzik.
- Új szenzorok mutatják a napi előrejelzésben jelzett időjárási jelenségeket (mai, holnapi és következő), pl. „Köd”. A 2026.12.1 béta verzióiban lévő veszélyjelzés entitások megszűntek, a rájuk épülő kártyákat és automatizálásokat állítsd át az új szenzorokra.
- Az Időkép-térkép közeli észlelései megjeleníthetők a Térkép kártyán, és új szenzor mutatja a legközelebbit.
- Két új kamera entitás mutatja az Időkép radarképét és radarvideóját.
- Az eszközök neve tartalmazza a települést („Időkép Budapest”), ezért több helyszín entitásai a nevükről is megkülönböztethetők. Az új entitások azonosítójába is bekerül a település.
- A megmaradó entitások azonosítói és a beállítások megmaradnak. Átnevezésük: [Entitásazonosítók](#entitásazonosítók).
- Ha magát az időjárás entitást rendelted helyiséghez, a Home Assistant javítási figyelmeztetést adhat, mert az eszköz fő entitásának nincs saját neve. Ilyenkor az eszközt rendeld a helyiséghez, az entitásnál pedig töröld a beállítást.
- A korábban külön eszközön lévő időjárás entitás átkerül a helyszín fő eszközére; az üres régi eszköz törlődik.
- Az időjárás entitás `temperature`, `temperature_unit` és `precipitation_unit` extra attribútumai megszűntek; ezek a szabványos attribútumokban érhetők el.
- A `precipitation` attribútum mostantól a mai napra várt csapadék. Az óránkénti csapadék csak akkor szerepel, ha az oldal ténylegesen mm értéket közöl.
- A `Budapest XI. kerület` alakban felvett kerületek eddig Budapest általános adatait mutatták. Frissítés után automatikusan a kerület saját adatai jelennek meg, az entitások megmaradnak.

## Hibák, fejlesztés

Hibát vagy javaslatot a [GitHub issue-k](https://github.com/FabianGabor/HA-Idokep/issues) között jelezhetsz. A fejlesztői tudnivalók a [CONTRIBUTING.md](CONTRIBUTING.md) fájlban találhatók.