# Verificarea persoanei 2 — etapa 2

## Ce este implementat

- `pattern/connections.py`: `PerOperationProvider(database)`,
  `SingletonConnectionProvider(database)` și
  `PoolConnectionProvider(database, pool_size=4)`.
- `antipattern/catalog.py`: căutare după autor în monolitul N+1 și monolitul
  JOIN, cu aceeași implementare moștenită. Listarea N+1 rămâne intenționat
  neschimbată; căutarea folosește un singur JOIN, fără indexuri noi.
- `tests/test_connections.py`: tranzacții, resurse, timeout, contoare și
  concurență reală; contractul comun de autor rulează și pe ambele monolite.
- `benchmark/connections.py`: măsurarea separată a costurilor provider-elor.

Provider-ele respectă API-ul din [acordul comun](integrare-paralela.md).
Persoana 3 poate integra aceste mecanisme în Repository/Facade și poate adăuga
fabricile `create_singleton_service` și `create_pool_service`. Aceste fabrici
nu sunt implementate aici; variantele respective rămân indisponibile în UI.
Căutarea după autor în cele două monolite este deja accesibilă în laborator,
prin registrul existent, și este verificată printr-un test web.

## Cum funcționează conexiunile

Per operație deschide și închide o conexiune la fiecare context. Singleton
păstrează o conexiune, utilizată exclusiv până la terminarea tranzacției.
Pool-ul deschide anticipat un număr fix de conexiuni și le împrumută exclusiv
workerilor; capacitatea implicită pentru comparația M2 este **4**.

Singleton-ul este unic pentru calea canonică și configurația de timeout din
același proces. Constructorii identici împart instanța și contoarele; un singur
proprietar coordonează închiderea. După `close()`, registrul permite o instanță
nouă pentru aceeași bază. Nu este o conexiune globală între baze sau procese.

Contextul face commit la succes și rollback la excepție, inclusiv dacă eșuează
commit-ul. Conexiunea este apoi returnată pool-ului sau închisă, după politică.
`close()` respinge achiziții noi, așteaptă tranzacțiile active și poate fi apelat
repetat. Apelurile după închidere nu redeschid implicit provider-ul.

```python
from pathlib import Path
from pattern.connections import PoolConnectionProvider

provider = PoolConnectionProvider(Path("date/catalog.db"), pool_size=4)
try:
    with provider.connection(timeout=1.0) as connection:
        rows = connection.execute("SELECT id FROM books ORDER BY id").fetchall()
finally:
    provider.close()
```

Baza trebuie să existe; se poate genera cu
`python -m catalog.data --books 1000 --path date/catalog.db`.
Clientul nu închide conexiunea împrumutată și nu o păstrează în afara contextului.
Contexturile imbricate în același fir sunt respinse pentru a evita deadlock-ul.

`timeout` limitează așteptarea unei conexiuni libere și produce `TimeoutError`.
`sqlite_timeout` limitează separat așteptarea blocajelor bazei, raportate ca
erori SQLite. Ambele au implicit 5 secunde. Foreign keys sunt activate, fără
a schimba modul jurnalului sau a activa WAL.

`query_count` este agregat sub lock și exclude instrucțiunile de tranzacție și
configurarea inițială. `reset_metrics()` resetează numai contorul, între loturi;
păstrează conexiunile și datele. La integrare, repository-ul trebuie să delege
instrumentarea provider-ului, fără să instaleze un al doilea trace callback.

## Verificare și reproducere

Din rădăcina proiectului, cu mediul virtual activ:

```bash
python -m pip install -r requirements.txt
python -m unittest tests.test_connections tests.test_author_search -v
python -m unittest discover -v
python -m benchmark.connections --books 1000 --operations 100 --repeats 10 --workers 1 4 8 --output rezultate/etapa2/persoana2/rulare-noua.csv
```

Benchmark-ul produce CSV brut, `rulare-noua-summary.csv` și `rulare-noua.json`.
Folosiți un nume nou la fiecare rulare; fișierele existente sunt protejate.
Testele folosesc baze temporare și verifică: rollback după erori Python/SQL sau
commit eșuat, eliberare după blocaj SQLite, pool epuizat, trezirea workerilor la
eliberare/închidere, construcție Singleton concurentă, închidere repetată și
contoare exacte la 1/4/8 fire. La opt împrumuturi concurente ale aceleiași cărți,
exact unul reușește.

Verificarea finală a întregului proiect: **143 de teste trecute**.

## Costuri observate în microbenchmark

Datele reale sunt în [`rezultate/etapa2/persoana2/`](../rezultate/etapa2/persoana2/):
`conexiuni.csv`, `conexiuni-summary.csv`, `conexiuni.json`.
Au fost executate **180 de probe, 18.000 de contexte reușite, zero erori**:
1.000 de cărți, 100 de contexte per lot, 10 repetări, 1/4/8 workeri, pool fix 4.
Mediul a fost Python 3.13.1, SQLite 3.31.1, WSL2, baze temporare în `/tmp`.
JSON-ul păstrează versiunea de bază Git, starea modificată și hash-urile surselor.

Mediana duratei lotului în milisecunde:

| Scenariu | Workeri | Per operație | Singleton | Pool (4) |
|---|---:|---:|---:|---:|
| Citire | 1 | 17,574 | 3,357 | 3,139 |
| Citire | 4 | 77,330 | 26,178 | 39,174 |
| Citire | 8 | 133,762 | 41,953 | 53,590 |
| Scriere pereche | 1 | 322,739 | 275,454 | 293,911 |
| Scriere pereche | 4 | 429,284 | 321,368 | 404,684 |
| Scriere pereche | 8 | 499,215 | 325,126 | 478,913 |

O citire înseamnă un SELECT; o scriere pereche înseamnă împrumut și returnare
în aceeași tranzacție, două UPDATE-uri. Fiecare worker folosește o carte
distinctă; astfel conflictele de domeniu intenționate nu alterează comparația.
SQL-ul este identic între politici: 100, respectiv 200 de instrucțiuni per lot.
După fiecare lot se verifică disponibilitatea tuturor cărților.

Generarea, inițializarea, încălzirea și închiderea sunt în afara duratei lotului.
`setup_ms` și `close_ms` sunt păstrate separat. Inițializarea Singleton/Pool
include deschiderea a una/patru conexiuni; per operație plătește deschiderea în
fiecare context. `total_acquire_ms` însumează achizițiile tuturor workerilor,
incluzând crearea pentru per operație și așteptarea unei conexiuni disponibile.
Poate depăși durata lotului și **nu** izolează timpul blocajelor SQLite din SQL.
Sumarul păstrează media, mediana, abaterea standard, min/max și erorile distincte.
Ordinea politicilor este rotită/inversată între repetări.

Reutilizarea a redus costul față de deschiderile repetate. Pool-ul nu a depășit
Singleton la mai mulți workeri în această probă cu operații mici; sincronizarea,
planificarea firelor și serializarea scrierilor SQLite pot limita avantajul
paralelismului. Per operație rămâne simplu și fără resurse persistente; Singleton
adaugă un punct de așteptare, iar pool-ul adaugă conexiuni și gestionarea
capacității. Acest microbenchmark de componentă nu înlocuiește măsurătorile
comune pe servicii, volume mari și scenarii concurente ale persoanelor 3/4.

## Comparația extensiei după autor

În două copii ale aceleiași versiuni au fost implementate, în ordine, monolitul
JOIN și Repository/Facade. Cerința verificată este subșir literal, ignorare a
cazului ASCII, ordine după ID, disponibilitate actuală, listă completă pentru
șir gol și listă goală fără potriviri. Nu au fost adăugate indexuri sau cache.

Patch-urile, numărătorile și testele reale sunt în
[`efort/`](../rezultate/etapa2/persoana2/efort/README.md): 1 fișier/12 linii pentru
monolit, 2 fișiere/7 linii pentru Repository/Facade, plus câte 1 fișier/13 linii
de teste. Fiecare copie trece 4 teste de acceptanță și 25 de regresie.
La monolit schimbarea reutilizează moștenirea, dar repetă maparea SQL; în
Repository/Facade se reutilizează `_read`, însă delegarea atinge încă un fișier.
Mai puține linii nu demonstrează automat un timp de lucru mai mic.

Comparația înregistrează modificările de cod și verificările funcționale;
timpul activ de lucru nu a fost cronometrat. Pentru schița prezentării există un
[tabel fictiv etichetat](exemplu-efort-persoana2.md), separat de datele reale.
Schimbarea Repository/Facade este păstrată ca patch experimental; implementarea
finală de aici extinde numai monolitele, conform responsabilităților persoanei 2.
