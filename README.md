# Okoshűtő

Python-beadandó

- Felület: https://okoshuto.streamlit.app
- Backend: https://okoshuto.onrender.com (API-dokumentáció: `/docs`)

## Az alkalmazásról

Az Okoshűtő egy egyszerű nyilvántartás arról, mi van a hűtőben. Minden terméknél
tárolom a mennyiséget és a lejárati dátumot, és rögzíthető, mennyi fogyott belőle.
Ebből az alkalmazás megmutatja, mi járt le vagy jár le hamarosan, és bevásárlólistát
készít arról, mit kellene megvenni.

A felületen lehet terméket felvenni, fogyasztást rögzíteni, a lejárt vagy elfogyott
termékeket kidobni, a listát kategóriára és lejárati állapotra szűrni, és van egy
diagram a termékek számáról kategóriánként. Az elfogyott termékek alapból rejtve
vannak, és ha megjelenítem őket, pirossal látszanak.

Az adatokat a felületen viszem fel, ezek kitalált mintaadatok. A kategóriákat
(tejtermék, zöldség, hús, felvágott, tojás, üdítő) a backend indításkor tölti be
a `backend/seed.py`-ból.

### A feldolgozási szabály (`backend/rules.py`)

A szabály két dolgot számol:

- **Lejárati állapot:** egy termék `LEJÁRT`, ha a lejárati dátuma a vizsgált nap
  előtt van, `HAMAROSAN_LEJÁR`, ha legfeljebb 3 napon belül lejár (a mai nap is ide
  tartozik), egyébként `RENDBEN`. Ha nincs lejárati dátum (pl. só), mindig `RENDBEN`.
- **Bevásárlólista:** az utolsó 14 nap fogyasztásából napi átlagot számolok. Egy termék
  akkor kerül a listára, ha az átlag alapján 3 napon belül kifogy, vagy ha a mennyisége
  a beállított minimum alá esett. A javasolt mennyiség 7 napra elegendő fogyasztás
  (de legalább a minimum), mínusz ami még megvan.

A lejárt termék nem számít készletnek, így az is felkerülhet a listára. Ha nincs
fogyasztási adat, csak a minimum számít. Negatív mennyiségre a szabály hibát ad.

### Felépítés

- `backend/`: FastAPI backend, SQLAlchemy ORM-mel. Helyben SQLite-ot, a felhőben
  PostgreSQL-t használ.
- `frontend/`: Streamlit felület. Csak a saját API-t hívja, az adatbázishoz nem nyúl.
- `maintenance/`: a karbantartó program, amely a backendtől külön, a saját gépemen fut.

Egy kérés útja például a bevásárlólistánál: a Streamlit `page_shopping_list` függvénye
az `ApiClient`-en keresztül meghívja a `GET /shopping-list` végpontot. A végpont a
`FridgeService.shopping_list()` metódust hívja, ez betölti az adatokat az adatbázisból,
és átadja a `rules.shopping_list()` függvénynek. Az eredmény JSON-ként megy vissza,
a felület pedig táblázatban mutatja.

### Paradigmák

- **Funkcionális:** a `rules.py` függvényei (`expiry_status`, `daily_usage`,
  `usable_quantity`, `evaluate_product`, `shopping_list`) és a karbantartás döntését
  hozó `decisions.decide()` tiszta függvények: nem írnak adatbázisba vagy fájlba, és
  nem módosítják a bemenetüket (a bemeneti adatok `frozen` dataclassok). A „mai napot”
  is paraméterként kapják, ezért könnyű őket tesztelni.
- **Objektumorientált:** a `FridgeService` osztály (`backend/services.py`) kezeli a
  lekérdezéseket, a módosításokat és a tranzakciókat. Az `ApiClient`
  (`frontend/api_client.py`) a felület HTTP-kéréseit fogja össze, a `RenderClient`
  (`maintenance/render_api.py`) pedig a Render API aszinkron hívásait.
- **Procedurális:** a karbantartó program munkafolyamatai lépésenként futnak, például
  a csere a `replace.py` `run_replace()` függvényében, vagy a mentés és ellenőrzés a
  `backup.backup_and_verify()`-ban.

## Használat

Python 3.12.16 kell hozzá, a csomagok pontos verziói a `requirements.txt`-ben vannak.

Telepítés Windowson (PowerShell):

```
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Nálam a Windows 11 Intelligens alkalmazásvezérlése letiltotta a `pip.exe` és a
`uvicorn.exe` indítófájlokat, ezért minden parancsot `python -m ...` formában futtatok.
Ugyanez a funkció a pyarrow egyik DLL-jét is letiltotta, ami miatt a Streamlit nem
indult (`DLL load failed while importing _compute`). Ezt az alkalmazásvezérlés
kikapcsolásával oldottam meg. A felhős (linuxos) telepítést ez nem érinti.

A beállítások a `.env` fájlban vannak (minta: `.env.example`). A `DATABASE_URL` az
adatbázis címe, alapból a helyi `okoshuto.db` SQLite-fájl. Az `API_BASE_URL` a
backend címe a felület számára. A helyi és a felhős környezet külön adatbázist
használ, ezért a helyben felvett adatok a felhőben nem látszanak.

A táblákat és a kategóriákat a backend induláskor magától létrehozza
(külön is futtatható: `python -m backend.seed`).

Az egészet egy paranccsal lehet indítani:

```
python start.py
```

Ez elindítja a backendet (http://127.0.0.1:8000/docs) és a felületet
(http://localhost:8501), utána lefuttat egy karbantartási ellenőrzést. Az ellenőrzés
csak olvas, cserét nem indít. Ctrl+C mindent leállít. A két rész külön is indítható:
`python -m uvicorn backend.main:app --reload` és `python -m streamlit run frontend/app.py`.

### Végpontok

| Metódus | Útvonal | Mit csinál |
|---|---|---|
| GET | `/categories` | kategóriák |
| GET | `/products` | termékek, szűrhető `category_id` és `status` szerint |
| GET | `/products/{id}` | egy termék (404, ha nincs) |
| POST | `/products` | új termék (422 hibás adatra, 404 nem létező kategóriára) |
| DELETE | `/products/{id}` | termék kidobása a fogyasztásaival együtt |
| POST | `/products/{id}/consumptions` | fogyasztás (409, ha több fogyna, mint amennyi van) |
| GET | `/shopping-list` | bevásárlólista |
| GET | `/health` | állapot és karbantartási mód |

Karbantartási módban az író végpontok 503-at adnak, az olvasás működik.

### Felhő és korlátok

A felület a Streamlit Community Cloudon, a backend és a PostgreSQL 18 adatbázis a
Renderen fut, mindkettő ingyenes csomagban, Frankfurtban. A felület a backend címét
a Streamlit Secrets-ből, a backend az adatbázis címét a Render környezeti változójából
olvassa, ezek nincsenek a kódban.

Az ingyenes Render-szolgáltatás 15 perc inaktivitás után elalszik, utána az első kérés
kb. egy percig tart, ezért a bemutató előtt érdemes megnyitni. Az ingyenes adatbázis
30 nap után lejár, és egyszerre csak egy lehet belőle. Ezt kezeli a karbantartó program.
A mostani adatbázis 2026. december 25-én jár le.

## Karbantartás

A karbantartó program a Render API-n keresztül ellenőrzi az adatbázist, és ha kell,
lecseréli egy újra úgy, hogy az adatok megmaradnak. A gépemről fut, a beállításai a
`.env`-ben vannak:

- `RENDER_API_KEY`: Render API-kulcs (Services és Postgres írási joggal, Deploys:
  olvasás és telepítés indítása)
- `RENDER_SERVICE_ID`, `RENDER_POSTGRES_ID`: a backend és a kiinduló adatbázis azonosítója
- `BACKEND_URL`: a telepített backend címe
- `EXPIRY_WARNING_DAYS`: hány nappal a lejárat előtt jelezzen (alapból 7)
- `PLANNED_MAINTENANCE_AT`: opcionális tervezett karbantartási időpont, időzónával
- `CHECK_INTERVAL_MINUTES`: az időzített ellenőrzés időköze (alapból 60 perc)
- `REPLACE_CONFIRM_DELETE`: engedély az automatikus cserére. Az aktív adatbázis pontos
  azonosítóját kell megadni, enélkül a program nem töröl semmit.

Parancsok:

```
python -m maintenance.controller check       # egyszeri ellenőrzés
python -m maintenance.controller backup      # mentés és ellenőrzés
python -m maintenance.controller preflight   # próba törlés és létrehozás nélkül
python -m maintenance.controller replace --confirm-delete <dpg-azonosító>
python -m maintenance.controller replace --resume
python -m maintenance.controller run         # időzített ellenőrzés (Ctrl+C-ig)
```

Az ellenőrzés egyszerre, aszinkron módon kérdezi le a Render API-tól az adatbázis
állapotát és lejáratát, és a backend `/health` végpontját (`httpx.AsyncClient`,
`asyncio.gather`). A program cserét javasol, ha elérkezett a tervezett karbantartás,
vagy ha a lejáratig legfeljebb 7 nap van hátra. Kapcsolódási hiba miatt nem cserél.
Az időzítést APScheduler végzi. Csere csak akkor indul, ha van engedély, és nincs
befejezetlen korábbi csere.

A csere lépései: karbantartási mód bekapcsolása (a backend `MAINTENANCE_MODE=true`
beállítással újratelepül, és nem enged írni), végső mentés és ellenőrzése, a régi
adatbázis törlése, új létrehozása és a külső elérés engedélyezése, visszaállítás és
ellenőrzés, a backend átállítása az új adatbázisra, ellenőrzés a backend `/products`
végpontján, végül a karbantartási mód kikapcsolása.

A visszaállítás után ellenőrzöm a rekordok tartalmát, a kapcsolatokat, azt, hogy a
bevásárlólista-szabály ugyanazt adja-e, és egy próbaírással azt, hogy az új rekordok
nem kapnak-e ütköző azonosítót.

Minden elvégzett lépés bekerül a `maintenance/state.json` fájlba. Ha a csere
megszakad, a karbantartási mód bekapcsolva marad, és a `replace --resume` onnan
folytatja, ahol abbamaradt. Egyszerre csak egy csere és egy ütemező futhat
(zárolófájlokkal). Ha egy időtúllépés miatt nem tudni, létrejött-e az új adatbázis,
a program név alapján megkeresi, és nem hoz létre még egyet.

A mentések JSON-fájlok a `backups/` mappában, a nevükben a forrás azonosítójával és
az időponttal. A napló a `maintenance/maintenance.log`. Egyik sem kerül fel GitHubra.

### A cserepróba

A teljes cserepróba naplója a [`docs/csereproba_naplo.log`](docs/csereproba_naplo.log)
fájlban van.

November 25-én az ütemezőt 2 perces időközzel és 19:45-re tervezett karbantartással
indítottam. 19:45 előtt az ellenőrzések `NINCS_TEENDŐ` eredményt adtak, utána
`CSERE_SZÜKSÉGES`-t, de mivel nem adtam meg előzetes engedélyt, a program csak
figyelmeztetett, és nem csinált semmit. Az engedély (`REPLACE_CONFIRM_DELETE`)
beállítása után újraindítottam az ütemezőt, ami 20:03-kor az első ellenőrzésnél
elindította a cserét. A karbantartási mód, a mentés, a régi adatbázis törlése és
az új létrehozása lefutott, de a visszaállítás nem tudott kapcsolódni az új
adatbázishoz (`SSL connection has been closed unexpectedly`), és egy azonnali
`--resume` is ugyanígy elakadt.
Kiderült, hogy az API-val létrehozott adatbázis alapból minden külső kapcsolatot
tilt, a régit pedig még a felületen hoztam létre, ahol ez engedélyezve volt. A program
a hibánál leállt, a karbantartási mód bekapcsolva maradt, a mentés és az állapot
megmaradt.

December 14-én a Render felületén engedélyeztem a külső elérést, és a
`replace --resume` folytatta a cserét: visszaállította az adatokat (6 kategória,
3 termék, 3 fogyasztás), átállította a backendet, ellenőrizte, hogy a backend a
visszaállított termékeket adja vissza, és kikapcsolta a karbantartási módot. Az új
aktív adatbázis az `okoshuto-db-202611251903`. Utána a kódot is javítottam: a program
most az új adatbázis létrehozása után maga engedélyezi a külső elérést.

## Ellenőrzések

A tesztek a `python -m pytest` paranccsal futnak, jelenleg 44 teszt van:

- `test_rules.py`: a szabály normál esete, határesetei (paraméterezett teszttel) és
  hibás bemenete, kézzel kiszámolt elvárt értékekkel
- `test_api.py`: integrációs tesztek `TestClient`-tel, minden tesztnél új
  SQLite-tesztadatbázissal (termék felvétele és visszaolvasása, fogyasztás, az
  adatbázis állapota, bevásárlólista, kidobás, hibás kérések, karbantartási mód)
- `test_maintenance.py`, `test_scheduler.py`: a karbantartási döntések, átmeneti
  szolgáltatói hiba utáni újrapróbálkozás, és hogy engedély nélkül nincs csere
- `test_backup.py`: mentés és visszaállítás, hiányzó vagy hibás mentés
- `test_replace.py`: félbeszakadt létrehozás utáni újrafuttatás, sikertelen telepítés,
  törlési engedély

A Render API-hívásokat a tesztekben helyettesített válaszok pótolják, a tesztek nem
nyúlnak a felhőhöz.

A GitHub Actions (`.github/workflows/tests.yml`) minden push és pull request után
lefuttatja a teszteket Ubuntun, Python 3.12-vel.

A hibajavítás bemutatásához a `ci-hibademo` ágon szándékosan elrontottam a lejárati
szabályt: az `expiry_status` függvényben a `<` helyett `<=` szerepelt, ezért a ma
lejáró termék `LEJÁRT` lett `HAMAROSAN_LEJÁR` helyett. A paraméterezett teszt
határesete elbukott (sikertelen futás: https://github.com/Dori0312/okoshuto/actions/runs/43710795557). A feltétel
visszaállítása után minden teszt újra lefutott (sikeres futás: https://github.com/Dori0312/okoshuto/actions/runs/43711288575).

## Tervezési döntések

**A szabály a vizsgált napot paraméterként kapja.** Egyszerűbb lett volna a
`date.today()`-t használni, de akkor a függvény nem lenne tiszta, a tesztek
eredménye napról napra változna, és visszaállítás után sem tudnám ugyanarra a napra
ellenőrizni a szabályt. Hátránya, hogy a hívónak mindig meg kell adnia a dátumot.

**Az elfogyott termék nem törlődik.** A fogyasztás csak a mennyiséget csökkenti,
mert a bevásárlólista éppen az elfogyott termék fogyasztásaiból számol. Ha törölném,
a termék a listáról is eltűnne. A felület ezért csak elrejti őket, a végleges
törlés külön művelet (kidobás), megerősítéssel. Hátránya, hogy idővel felgyűlhetnek
a régi termékek.

**Saját JSON-mentés `pg_dump` helyett.** A `pg_dump`-hoz a szerverrel egyező,
18-as PostgreSQL-eszközt kellett volna telepítenem Windowsra. A saját mentés csak
Pythont igényel, olvasható, és ugyanaz a visszaállítás működik a felhős
PostgreSQL-lel és a helyi próba-adatbázissal is. Mivel az ingyenes csomagban előbb
törölni kell a régi adatbázist, minden lépést elmentek, hogy a csere bárhol
megszakadva is folytatható legyen. Hátránya, hogy csak az alkalmazás saját tábláit
menti.

Ismert korlátok: ugyanaz a termék többször is felvehető; a fogyasztási előzmény
termékpéldányhoz tartozik, nem terméktípushoz; a csere közben, a régi adatbázis
törlése és az átállítás között az olvasás sem működik; az adatbázis külső elérése
minden IP-címről engedélyezett (jelszóval), mert a karbantartó program otthoni,
változó IP-című gépről fut.

## Források és AI-használat

A projekthez a Claude-ot használtam. A kód nagy részét ezzel oldottam,
lépésenként írtuk meg. A hibakeresésben is
használtam és a felhős telepítésen és a karbantartás
beállításához is. 
Az elkészült kódot átnéztem, a teszteket helyben és a GitHub Actionsben is
lefuttattam, a végpontokat a `/docs` oldalon, a felületet helyben és a felhőben
kipróbáltam, a karbantartó parancsokat a valódi Render-környezeten futtattam.
Egy szándékosan elrontott teszttel azt is ellenőriztem, hogy a tesztek tényleg
elkapják-e a hibát.

Más forrásból kódot nem vettem át, a megoldás a FastAPI, SQLAlchemy, Streamlit,
APScheduler, httpx és pytest dokumentációjának mintáit követi. Választható
többletfeladatot nem készítettem.
