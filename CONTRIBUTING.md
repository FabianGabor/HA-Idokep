# Közreműködési útmutató

A projekthez való hozzájárulás lehetőleg legyen egyszerű és átlátható, akár:

- hibát jelentesz,
- a kód jelenlegi állapotáról beszélgetnél,
- javítást küldenél be,
- új funkciót javasolnál.

## A GitHub használata

A GitHubon tároljuk a kódot, követjük a hibákat és a funkciójavaslatokat, valamint fogadjuk a pull requesteket.

A kód módosítását pull requesttel javasolhatod:

1. Készíts forkot a tárolóról, és hozz létre egy ágat a `dev` ágból.
2. A módosításokhoz tartozó dokumentációt is frissítsd.
3. Ellenőrizd a kódot a `scripts/lint` használatával.
4. Teszteld a módosításodat.
5. Nyisd meg a pull requestet a `dev` ágra.

A commitok és a pull request címe kövesse a [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) formátumot, például `fix: handle missing rain data`. Ezt a CI is ellenőrzi. Összevonás előtt hozd az ágadat rebase-zel a friss `dev` állapotára. A pull requesteket squash módban vonjuk össze, így mindegyik egyetlen commitként kerül a `dev` ágra, a pull request címével. Helyben a `make install` vagy a `git config core.hooksPath .githooks` parancs kapcsolja be az ellenőrzést.

## A hozzájárulások licence

A beküldött kódra ugyanaz az [MIT licenc](http://choosealicense.com/licenses/mit/) vonatkozik, mint a projektre. Ha ezzel kapcsolatban kérdésed van, keresd meg a karbantartókat.

## Hibabejelentés a GitHub [issue-k között](../../issues)

A nyilvános hibákat GitHub issue-kban követjük. Hibát [új issue nyitásával](../../issues/new/choose) jelenthetsz.

## Részletes hibabejelentés készítése

Egy jó hibabejelentés tartalmazza:

- a probléma rövid összefoglalását és körülményeit;
- a reprodukálás pontos lépéseit, lehetőség szerint példakóddal;
- az elvárt és a tényleges működést;
- egyéb megjegyzéseket, például a lehetséges okot vagy a már kipróbált, de sikertelen megoldásokat.

## Egységes kódstílus

A kód formázásához és ellenőrzéséhez használd a [ruff](https://docs.astral.sh/ruff/) eszközt (`make format`). A beállítások a `.ruff.toml` fájlban találhatók.

## A módosítások tesztelése

Az egyéni integráció az [integration_blueprint sablonra](https://github.com/ludeeus/integration_blueprint) épül.

A projekt konténeres fejlesztői környezetet tartalmaz, amely Visual Studio Code-ból könnyen elindítható. A konténer létrehozásakor a függőségek is települnek. A `scripts/develop` elindít egy önálló Home Assistant-példányt a mellékelt [`configuration.yaml`](./config/configuration.yaml) beállításaival.

## Tesztek

A tesztek a [pytest-homeassistant-custom-component](https://github.com/MatthewFlamm/pytest-homeassistant-custom-component) csomagot használják. Telepítsd az [uv](https://docs.astral.sh/uv/getting-started/installation/) eszközt, majd futtasd a `uv sync --locked` vagy a `make install` parancsot. Python 3.14.2 vagy újabb 3.14-es verzió szükséges; Windowson WSL-t vagy a fejlesztői konténert használd. A teljes ellenőrzést a `make all` paranccsal indíthatod. A feldolgozók tesztjei a `tests/fixtures` mappába mentett idokep.hu-oldalakkal futnak. Ha az Időkép megváltoztatja az oldalak szerkezetét, frissítsd ezeket és a tesztek elvárásait.

Az irányítópult-kártyák a `custom_components/idokep/www` mappában vannak, build lépés és npm-csomagok nélkül. A tesztjeikhez csak Node.js (22.7 vagy újabb) kell: `node --test tests/cards/*.test.js` vagy `make test-cards`. A fájlok módosítása után indítsd újra a Home Assistantot, mert a címük a tartalmukból, induláskor készül.

A HTML-feldolgozó verzióját a [`manifest.json`](./custom_components/idokep/manifest.json) és a [`pyproject.toml`](./pyproject.toml) fájlban együtt frissítsd. Függőség módosítása után futtasd a `uv lock` parancsot, és az így frissített `uv.lock` fájlt is tedd a commitba. Ellenőrizd az új verzió PyPI-kiadásának eredetét és azt, hogy a legkorábbi támogatott, valamint az aktuális stabil Home Assistant is telepíti.

## Kiadás

Minden pull request a `dev` ágba kerül, a sürgős javítás is. A `main` ág a stabil kiadásoké, oda csak a `dev` ág vonható össze. A kiadások automatikusan készülnek, ha a CI ellenőrzései sikeresek:

- **Béta:** minden összevonás után, amely a `dev` ágra kerül. Előzetes kiadás lesz belőle, amelyet a HACS csak akkor ajánl fel, ha az integráció HACS-eszközén a (alapból letiltott) „Pre-release” diagnosztikai kapcsoló be van kapcsolva. Teszteléshez a béta kiadást telepítsd, ne magát az ágat.
- **Stabil:** amikor a karbantartó a `dev` ágat összevonja a `main` ággal. Ez merge commit, nem squash, különben a két ág története elválna.

A „Kiadás” munkafolyamat kézzel is elindítható: `beta` csatornával bármely ágból, így egy fejlesztési ág összevonás előtt is kipróbálható, `stable` csatornával csak a `main` ágból, egy sikertelen kiadás megismétlésére.

A verziószámot a munkafolyamat számítja ki a meglévő címkékből (`év.hónap.sorszám`, például `2026.12.0`; a sorszám minden hónapban 0-ról indul, a béta pedig `2026.12.0-beta.1` alakú), és beírja a címkézett kiadás `manifest.json`, `pyproject.toml` és `uv.lock` fájljába. A Python a béta verziót `2026.12.0b1` alakban tárolja. A `manifest.json` `version` mezőjét ne módosítsd kézzel; a `main` ágon szereplő verziók elmaradhatnak a kiadástól.

A kiadási jegyzet magyar nyelvű, és csak a felhasználókat érintő változásokat sorolja fel. A commitüzenet angol marad, de ha a változást a felhasználók is észreveszik, írj a törzsébe egy magyar mondatot ebben a formában:

```text
Changelog: Az órás előrejelzés hőmérséklete most megegyezik az Időkép oldalán láthatóval.
```

Egy commitban több ilyen sor is lehet. A CI-t, a teszteket és a fejlesztői dokumentációt érintő commitokhoz ne írj ilyen sort.

## Home Assistant minőségi skála

A [`quality_scale.yaml`](./custom_components/idokep/quality_scale.yaml) a HACS-integráció önértékelése, nem hivatalos Gold minősítés. A Core-ba kerüléshez az Időkép-kliensnek külön PyPI-csomagként is elérhetőnek kell lennie, a dokumentációnak a home-assistant.io oldalon, az ikonnak pedig a Brands tároló Core-integrációi között kell megjelennie. A minősítést a Home Assistant csapata hagyja jóvá.

## Licenc

Hozzájárulásod beküldésével elfogadod, hogy arra az MIT licenc vonatkozik.
