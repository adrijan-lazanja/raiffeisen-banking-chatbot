# Banking chatbot

Rješenje tri zadatka iz `CANDIDATE_GUIDE.md`. Sve promjene u kodu bota nalaze se u `bot/`, a analiza razgovora u `analysis/`.

## Pokretanje

```bash
docker compose up --build
```

Kad API proradi (`http://localhost:8000/health` vrati `{"status":"ok"}`), chatbot je dostupan na `http://localhost:5173`.

### Jedina promjena izvan `bot/`: Dockerfile

Originalni build mi nije prolazio. `Dockerfile` koristi Python 3.12, a `pyproject.toml` traži Python 3.13 ili noviji, pa `uv` sam preuzme najnoviji Python (3.15). Za njega `onnxruntime` još nema paket, i build pukne. Promijenio sam jednu liniju tako da `Dockerfile` sada kopira i `.python-version` pa `uv` koristi Python 3.13. Ostatak platforme nisam mijenjao.

## Zadatak 1 – nove rute

| Ruta | Tip | Dokument | Teme |
|---|---|---|---|
| `payments_transfers` | rag | `corpus/payments_transfers.md` | SEPA i instant plaćanja, međunarodne uplate, naknade, trajni nalozi |
| `savings_accounts` | rag | `corpus/savings.md` | štedni računi, oročenja, dječja štednja, osiguranje depozita |
| `card_limits` | rag | `corpus/card_limits.md` | limiti na bankomatu i za plaćanja, beskontaktno plaćanje, promjena limita |

**Teme:** u povijesti razgovora svi upiti o temama koje bot ne pokriva završili su na fallbacku. Bilo je pet tema: međunarodne uplate, instant SEPA plaćanja, trajni nalozi, štednja za dijete i limit na bankomatu. Nove rute pokrivaju svih pet.

**RAG:** odgovori ovise o naknadama, kamatama i limitima, a te brojke moraju doći iz dokumenta. Takav sadržaj banka može mijenjati u Markdownu, bez diranja koda. Dokumente sam pisao tako da svaka stavka sama kaže na što se odnosi jer se dokument dijeli na dijelove i pojedini dio ponekad izgubi naslov odjeljka.

**Kako sam birao primjere:** pisao sam različite formulacije istih namjera, a ne doslovne upite iz baze. Upite iz baze sam zatim koristio kao test.

**Provjera:** napravio sam test od 36 upita i poslao ih izravno routeru unutar API containera. Uključivao je upite iz baze, nove formulacije, upite za susjedne postojeće rute i nepovezane upite koji trebaju završiti na fallbacku.
- U prvoj verziji jedan upit nije prošao: „What interest rate do I get on a 12 month deposit?” otišao je na kredite, jer ga je privukao primjer „What is the interest rate for a personal loan?”.
- Razlika je bila i između „card declined” i blokade kartice.
- Dodao sam po jedan primjer za kamate na oročenje, instant plaćanja i odbijenu karticu i nakon toga je prošlo svih 36 upita.
- Odgovore sam provjerio i preko API-ja. Kod dječje štednje model je tvrdio da je račun na ime roditelja pa sam u dokumentu pojasnio da je vlasnik računa dijete.

Pozdravnu poruku i fallback dopunio sam novim temama.

## Zadatak 2 – nagradna igra „Najbrži prst”

Dvije rute:
- `prize_game_entry` (static + akcija `actions/prize_game_entry.py`): prijava u igru
- `prize_game_info` (rag): pitanja o pravilima i nagradama

Drugu rutu sam dodao zato što bi bez nje pitanje „What prizes can I win?” završilo na prijavi i korisnika prijavilo u igru. Pravila traže da korisnik jasno izrazi želju za prijavom.

### Kako je spremljeno stanje

Svi ključevi imaju u imenu ID igre (`game_id` u `routes.yaml`):

| Ključ | Redis tip | Sadržaj |
|---|---|---|
| `prize_game:<game_id>:entries` | LIST | Sve prijave redom kojim su zabilježene: pozicija, nagrada, korisnik, razgovor, vrijeme |
| `prize_game:<game_id>:participants` | HASH | `user_id:<id>` i `username:<ime>` → pozicija prijave |

Popis nagrada je također u `routes.yaml` pa se može mijenjati bez diranja koda.

### Kako sprječavam dvostruku prijavu i dvostruku dodjelu nagrade

Cijela prijava je Lua skripta koja se izvršava u Redisu. Unutar prijave se:
- provjeri je li korisnik već sudjelovao
- odredi sljedeća pozicija
- upiše prijava i dodijeli nagrada

Dok skripta radi, nijedna druga naredba se ne može ubaciti između tih koraka. Zato dvije istodobne prijave ne mogu dobiti istu poziciju, a isti korisnik iz dva razgovora ne može se prijaviti dvaput.

Korisnika prepoznajem i po `user_id` i po korisničkom imenu, kao što radi i sama platforma. Inače bi se netko mogao prijaviti jednom samo s korisničkim imenom, a drugi put s ID-om, i dobiti dvije nagrade.

### Odgovori i greške

- Svi odgovori su gotov tekst (`assistant_message_override`), a ne odgovor LLM-a pa model ne može izmisliti nagradu.
- Ponovna prijava vraća već dodijeljenu nagradu. Ako prijava prođe u Redisu, a odgovor ne stigne do korisnika (npr. istekne vrijeme), ponovni pokušaj ne stvara novu prijavu.
- Ako Redis nije dostupan ili akcija ne uspije, prikazuje se `static_response` rute - prijavu nije bilo moguće potvrditi i nagrada se ne obećava. `ActionResult` tada ima `ok: false` i ishod `technical_error`.
- `ActionResult.variables` sadrži `outcome` (`won`, `prize_pool_exhausted`, `already_entered`, `rejected_anonymous` ili `technical_error`), `entry_position`, `prize`, `entered_at`, `new_entry`, `game_id` i `prizes_total`.

### Provjera

Testirao sam preko API-ja i provjerio stanje u Redisu:

| Scenarij | Rezultat |
|---|---|
| Anonimni korisnik | odbijen, uz objašnjenje |
| Prvi poznati korisnik | osvaja osobni automobil |
| Isti korisnik u istom razgovoru, u novom razgovoru, samo s korisničkim imenom | „već ste sudjelovali”, ista nagrada |
| Korisnici 2–6 | nagrade točno redom |
| 7. korisnik i njegov ponovni pokušaj | fond je iscrpljen |
| 16 istodobnih zahtjeva | 6 nagrada redom, bez duplikata; korisnik iz 4 razgovora ima jednu prijavu |
| Redis zaustavljen | poruka bez obećanja nagrade, `ok: false` |
| Ostale rute | router i dalje prolazi sve testne upite |

### Kako doći do prijava nakon igre i kako resetirati igru

Sve prijave redom:

```bash
docker compose exec redis redis-cli LRANGE prize_game:najbrzi_prst_2026:entries 0 -1
```

Svaka prijava zapisana je i u `action_result` poruke pa se vidi u Historyju i u Excel exportu.

Igra se može ponovno pokrenuti na dva načina:
- promijeniti `game_id` u `routes.yaml` i pokrenuti `docker compose restart api`. Stari podaci ostaju spremljeni pod starim ID-om.
- obrisati podatke postojeće igre:

  ```bash
  docker compose exec redis redis-cli DEL prize_game:najbrzi_prst_2026:entries prize_game:najbrzi_prst_2026:participants
  ```

### Ograničenja

- Prijava i pitanje o igri su po značenju bliski pa je razlika u sličnosti među njima mala. Kod nejasne poruke bolja bi zaštita bila tražiti potvrdu prije prijave.
- Pravila su napisana na hrvatskom, a bot radi na engleskom. Model zato ponekad nespretno prepričava pravila. Dodao sam uputu da uvijek odgovara na engleskom jer je prije odgovarao na hrvatskom.
- Redis u `docker-compose.yml` sprema podatke samo povremenim snimkama. Za pravu igru uključio bih i AOF da se prijave ne izgube ako Redis padne.

## Zadatak 3 – analiza razgovora

Izvještaj je u [`analysis/izvjestaj.md`](analysis/izvjestaj.md).

| Datoteka | Sadržaj |
|---|---|
| `conversations_export.xlsx` | Excel export originalnih 100 razgovora |
| `analiza.py` | Skripta koja računa brojke iz izvještaja i crta grafove (`python analiza.py` iz foldera `analysis/`; treba pandas, openpyxl i matplotlib) |
| `router_replay.py`, `router_replay.csv` | Pitanja iz povijesti ponovno poslana kroz router, s originalnim i s novim rutama. Pokretanje (uz pokrenutu aplikaciju i originalnu bazu): `docker compose exec -T api uv run python - < analysis/router_replay.py > analysis/router_replay.csv` |
