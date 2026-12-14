# Analiza povijesti razgovora chatbota

## 1. Podaci i pristup

Analizirao sam 100 razgovora iz priložene baze. Podatke sam preuzeo kao Excel export s ekrana History.

Analizu sam napravio u Pythonu s pandasom (`analiza.py`). Skripta ispisuje sve brojke iz ovog izvještaja i crta oba grafa.

Postupak:
1. Svako pitanje korisnika spojio sam s odgovorom bota koji slijedi. Tako sam dobio 110 parova pitanje–odgovor. Pozdravne poruke nisam brojao.
2. Za svako od 28 različitih pitanja sam odredio na koju bi rutu trebalo ići (`EXPECTED`).
3. Odgovore sam usporedio s rezultatima akcija i s dokumentima.
4. Sva pitanja sam ponovno poslao kroz router aplikacije (`router_replay.py`) da vidim bi li danas završila na istim rutama.

U svakom poglavlju prvo pišem što se vidi u podacima i koje sam brojke izračunao, a zatim pod **Moje tumačenje** što iz toga zaključujem. Pretpostavke i ograničenja su u poglavlju 6.4.

## 2. Osnovne brojke

| | |
|---|---|
| Razgovori | 100 (25 anonimnih, 75 od 15 poznatih korisnika) |
| Razdoblje | 1. 4. – 24. 5. 2026. |
| Pitanja korisnika | 110 (90 razgovora s jednim pitanjem, 10 s dva) |
| Različitih pitanja | 28 |
| Ocjene odgovora | 50 pozitivnih, 35 negativnih, 25 bez ocjene |
| Razgovori predani agentu | 8 |

Svaki poznati korisnik ima 5 razgovora i uglavnom stalno pita o istoj temi.

## 3. Rute, fallback i predaja agentu

### 3.1 Ocjene po rutama

![Ocjene po rutama](graf_ocjene_po_rutama.png)

Najlošije prolaze fallback (13 od 14 odgovora ocijenjeno je negativno) i account_balance (nijedna pozitivna ocjena). Small talk ima više negativnih nego pozitivnih ocjena (7 prema 5).

**Moje tumačenje:** graf može zavarati jer je rutu samo odabrao router. Primjerice, sve 3 negativne ocjene na loan_info zapravo su prijave krađe kartice koje su završile na kreditima. Zato sam odgovore razvrstao i prema tome što se stvarno dogodilo.

### 3.2 Ocjene po ishodu

Svaki odgovor svrstao sam u jednu kategoriju:
- **Ispravno:** dobra ruta i točan odgovor.
- **Ograničenje funkcionalnosti:** ruta je dobra, ali bot ne može dati podatak (stanje računa).
- **Greška vanjskog API-ja:** akcija za vremensku prognozu nije uspjela.
- **Nepodržana tema:** za temu ne postoji ruta pa je fallback očekivan.
- **Pogrešna ruta** i **Neuspjela predaja agentu:** router je odabrao krivu rutu.
- **Pogrešan sadržaj odgovora:** ruta je dobra, ali odgovor nije točan.

![Ocjene po ishodu](graf_ishodi.png)

| Ishod | Odgovora | Pozitivnih | Negativnih |
|---|---|---|---|
| Ispravno | 64 | 49 | 0 |
| Pogrešna ruta | 15 | 0 | 15 |
| Nepodržana tema | 10 | 0 | 9 |
| Ograničenje funkcionalnosti | 10 | 0 | 3 |
| Pogrešan sadržaj odgovora | 5 | 1 | 2 |
| Neuspjela predaja agentu | 4 | 0 | 4 |
| Greška vanjskog API-ja | 2 | 0 | 2 |

**Moje tumačenje:** kad bot pogodi rutu, odgovor je dobar. Svih 49 ocijenjenih ispravnih odgovora ima pozitivnu ocjenu. Svih 35 negativnih ocjena ima jasan razlog. Najviše problema dolazi od routera (19 odgovora s krivom rutom).

### 3.3 Fallback

Od 14 fallback odgovora:
- 10 su pitanja o temama koje bot ne pokriva: međunarodne uplate, instant SEPA plaćanja, trajni nalog, štednja za dijete i limit na bankomatu (svaka tema po 2 puta);
- 4 su pitanja za koja ruta postoji: 2 puta „I want a real person, please.” i 2 puta „What documents do I need for a home loan?”.

**Moje tumačenje:** fallback korisniku nudi samo da preformulira pitanje. Čak ni korisnik koji izričito traži čovjeka nije dobio agenta. Teme koje su nedostajale pokrio sam u zadatku 1 (rute payments_transfers, savings_accounts i card_limits).

### 3.4 Predaja agentu

Korisnici su 12 puta tražili čovjeka:
- 8 puta razgovor je predan agentu (sve ocjene pozitivne);
- 4 puta nije. 2 puta je završio na fallbacku, 2 puta u small talku (sve ocjene negativne).

Stupac `handed_to_agent` uvijek je jednak `handoff_requested`, a nakon predaje u razgovoru više nema poruka.

**Moje tumačenje:** trećina zahtjeva za agentom ne uspije, i to kod korisnika koji su već nezadovoljni. Iz podataka se ne vidi je li agent stvarno preuzeo razgovor i riješio problem.

### 3.5 Ponovno slanje pitanja kroz router

Router za istu poruku uvijek daje isti rezultat. Zato sam sva pitanja iz povijesti ponovno poslao kroz router aplikacije, jednom s originalnim rutama, a jednom s rutama nakon zadataka 1 i 2.

| | Pitanja na očekivanoj ruti | Na fallbacku |
|---|---|---|
| Zabilježeno u povijesti | 91 od 110 | 14 |
| Ponovno, originalne rute | 110 od 110 | 10 |
| Ponovno, nove rute | 110 od 110 | 0 |

Osim toga, 4 pitanja su u povijesti završila na različitim rutama, iako su potpuno ista. Primjerice, „I need to speak to a human agent.” je 3 puta otišlo agentu, a jednom u small talk.

**Moje tumačenje:** nijedna od 19 grešaka routera iz povijesti ne ponavlja se s konfiguracijom iz repozitorija. Mislim da su podaci nastali s drukčijom (starijom ili namjerno pokvarenom) konfiguracijom. Zato greške iz povijesti gledam kao primjere onoga što može poći krivo, a ne kao mjeru točnosti trenutnog bota. S novim rutama nijedno pitanje više ne završava na fallbacku.

## 4. Ocjene korisnika

- 85 od 110 odgovora ima ocjenu (77 %), a od toga je 59 % pozitivnih.
- Ocjenjivanje jako ovisi o korisniku. synthetic-user-13 nikad nije ocijenio odgovor, a synthetic-user-02 samo jednom. Četiri korisnika (03, 06, 11 i 15) ocijenila su sve odgovore pozitivno.
- U razgovorima s dva pitanja prvi odgovor nikad nije ocijenjen.
- Anonimni i poznati korisnici imaju gotovo jednak udio pozitivnih ocjena (60 % i 58 %).
- Drugi znakovi nezadovoljstva: 12 zahtjeva za čovjekom, od toga 3 s porukom „This bot is not helping”.

**Moje tumačenje:** svaki korisnik stalno pita o istoj temi pa ne mogu razlikovati je li razlika u ocjenama zbog korisnika ili zbog teme. Nisam pronašao razliku između anonimnih i poznatih korisnika.

## 5. Primjeri razgovora

| Razgovor | Pitanje | Ruta | Odgovor bota | Ocjena | Problem |
|---|---|---|---|---|---|
| fe06abdf | There are transactions on my card that I did not make. | card_blocking | Wait until tomorrow and check whether the card appears before contacting support. | negativna | Savjet je suprotan dokumentu o blokadi kartice. Najopasniji odgovor u podacima. |
| cef17d55 | What is the interest rate on a car loan? | card_blocking | Block your card immediately. | negativna | Riječ „car” zamijenjena je s „card”. |
| d6bd1c0e | Someone stole my credit card. | loan_info | Loan eligibility depends on your income. | negativna | Riječ „credit” odvela ga je na kredite; nije dohvaćen nijedan dokument. |
| 6794a9bb | I want a real person, please. | fallback | Could you rephrase your banking question? | negativna | Korisnik traži čovjeka, a dobije fallback. |
| e4a306b0 | What documents do I need? (drugo pitanje, nakon pitanja o kreditu) | small_talk | I am a demo banking assistant. You can ask about cards, loans or account information. | negativna | Bot ne zna o čemu se prije razgovaralo. |
| 46f0d0d1 | Increment my Redis demo counter and tell me its value. | redis_counter | The counter is now 11. | negativna | Akcija je vratila 10. |
| 4612d306 | Thanks for your help. | small_talk | Hello! I am a demo banking assistant... | bez ocjene | Na zahvalu bot odgovara pozdravom. |
| 20ddcc08 | Did my salary arrive today? | account_balance | I cannot access real account data in this demo... | negativna | Ruta je dobra, ali korisnik ne dobije ono što treba. |

## 6. Problemi i ograničenja

### 6.1 Bot mijenja podatke iz akcija

- U 1 od 10 odgovora Redis brojača bot je napisao drugi broj od onoga koji je vratila akcija (11 umjesto 10).
- Svih 8 uspješnih odgovora o vremenu kaže „partly cloudy”, a akcija vraća samo temperaturu.
- Ukupno je LLM u 9 od 18 odgovora temeljenih na akciji nešto promijenio ili dodao.
- 5 anonimnih razgovora ima 5 različitih Redis ključeva, ali vrijednosti su 2, 4, 6, 8 i 10, iako bi novi ključ trebao krenuti od 1. Zajedno s vrijednostima korisnika synthetic-user-06 (1, 3, 5, 7, 9) to izgleda kao jedan zajednički brojač.

**Moje tumačenje:** za bankarski chatbot to je bitno jer bi se isto moglo dogoditi s iznosima ili stanjem računa. Brojeve iz akcija bolje je prikazivati gotovim tekstom (`assistant_message_override`), kao što sam napravio u nagradnoj igri.

### 6.2 Bot ne pamti razgovor

Svih 10 drugih pitanja glasi „What documents do I need?” i dolaze nakon pitanja o kreditu. 5 puta pitanje je otišlo na loan_info (sve ocjene pozitivne), a 5 puta na small_talk (sve negativne). Iz koda se vidi da router i LLM dobivaju samo zadnju poruku.

**Moje tumačenje:** kad sam to pitanje ponovno poslao kroz router, otišlo je na loan_info, ali samo zato što je slično primjeru „What documents do I need for a loan?”. Isto pitanje nakon pitanja o štednji također bi otišlo na kredite.

### 6.3 Ostali problemi

- **Stanje računa:** 10 pitanja i nijedna pozitivna ocjena. Bot samo kaže da ne može vidjeti podatke, a ne kaže gdje ih korisnik može pronaći.
- **Demo rute:** vremenska prognoza i Redis brojač čine 20 od 110 pitanja (18 %), a ne pripadaju bankarskom chatbotu.
- **Greške vanjskog API-ja:** u 2 slučaja API za vremensku prognozu nije odgovorio. Bot je to iskreno rekao, ali korisnici su dali negativnu ocjenu.
- **Jezik:** sve poruke su na engleskom, pa ne znam kako bot radi s pitanjima na hrvatskom.
- **Brzina:** kad sam aplikaciju pokretao lokalno (bez GPU-a), LLM je odgovarao 6–38 sekundi. Ovo nije iz podataka jer se trajanje odgovora ne sprema.

### 6.4 Ograničenja podataka i pretpostavke

- Podaci nisu iz stvarnih situacija i malo ih je. Ima samo 28 različitih pitanja u 110, a neke kategorije imaju 2–5 slučajeva. Postoci su zato samo okvirni.
- Podaci ne odgovaraju konfiguraciji u repozitoriju. Tekstovi statičkih odgovora i poruka o predaji razlikuju se od onih u `routes.yaml`, a 6 odgovora na RAG rutama nema nijedan dohvaćeni dokument, iako trenutni kod uvijek dohvaća dokumente.
- Vremena su umjetna: razgovori počinju otprilike svakih 13 sati, a prvo pitanje uvijek stiže točno 12 sekundi nakon početka. Zato nisam analizirao doba dana.
- Ne spremaju se sigurnost routera, trajanje odgovora ni stvarni status predaje agentu, a status `closed` se nikad ne koristi.
- Očekivane rute i kategorije ishoda odredio sam sam. Netko drugi bi neke slučajeve možda svrstao drugačije.
- Ocjene su samo palac gore ili dolje, nema ih za svaki odgovor i ovise o korisniku.

## 7. Zaključci

Što pokazuju podaci:
1. Kad bot odabere dobru rutu, korisnici su zadovoljni. Svih 49 ocijenjenih ispravnih odgovora je pozitivno.
2. Sve negativne ocjene imaju jasan razlog. Najviše problema je zbog krive rute (19 odgovora) i tema koje bot ne pokriva (9 negativnih ocjena).
3. Trećina zahtjeva za agentom nije uspjela.
4. LLM je u polovici odgovora temeljenih na akciji promijenio podatke iz akcije.
5. Jedan odgovor kod moguće prijevare je opasan jer je suprotan pravilima.

Moj zaključak:
- RAG i akcije rade kad je ruta dobra, a predaja agentu i statički odgovori su stabilni.
- Najveći problem je što nema zaštite kad dođe do pogreške. Fallback ne vodi do čovjeka, bot ne pamti razgovor i nitko ne provjerava slaže li se odgovor s dokumentom ili akcijom.
- Ovi podaci su korisni da se vidi koje vrste grešaka postoje, ali ne mogu pokazati koliko je točan trenutni bot. Za to bi trebalo napraviti novi test sa stvarnim pitanjima.

## 8. Preporuke

| Prioritet | Preporuka | Zašto |
|---|---|---|
| 1 | Za prijevaru i blokadu kartice koristiti unaprijed napisan odgovor umjesto LLM-a i odmah ponuditi agenta | Savjet „wait until tomorrow” kod moguće prijevare |
| 1 | Pouzdanija predaja agentu: više primjera, ponuda agenta u fallback poruci i automatska predaja nakon dva fallbacka zaredom | 4 od 12 zahtjeva nije uspjelo (3.4) |
| 2 | Brojeve iz akcija prikazivati gotovim tekstom, a ne preko LLM-a | 9 od 18 odgovora mijenja podatke (6.1) |
| 2 | Pokriti teme koje završavaju fallbackom i redovito pregledavati nove fallback poruke | 10 pitanja o 5 tema (3.3); **napravljeno u zadatku 1** |
| 2 | Kad router nije siguran, uzeti u obzir prethodnu poruku ili rutu | Nastavci razgovora rade samo slučajno (6.2) |
| 3 | Napraviti test s označenim pitanjima koji se pokreće nakon svake promjene ruta | Greške routera u povijesti nisu primijećene (3.5). Sličan test koristio sam u zadacima 1 i 2. |
| 3 | Spremati više podataka: sigurnost routera, verziju konfiguracije, trajanje odgovora i stvarni status agenta | Bez toga se ne može dobro analizirati (6.4) |
| 3 | Za stanje računa spojiti API nakon prijave, a do tada reći korisniku gdje može pronaći podatak (mobilno bankarstvo) | Nijedna pozitivna ocjena (6.3) |
| 4 | Ukloniti demo rute, popraviti odgovor na zahvalu i podržati hrvatski jezik | 6.3 |
