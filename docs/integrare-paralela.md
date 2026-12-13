# Acord de integrare M2 — lucru în paralel

Acest document fixează interfața la care se raportează fiecare membru. Diana
poate implementa laboratorul și testele acum; colegii furnizează componente
compatibile cu aceeași interfață. **Registrul și adaptoarele Dianei sunt acum
implementate. Provider-ele persoanei 2 și căutarea în monolite sunt acum
implementate. Constructorii serviciilor Singleton/Pool, integrarea în Repository
și căutarea după autor pe straturi sunt implementate de partea persoanei 3.
Proxy-ul, API-ul cache-ului și evaluarea comună sunt implementate în partea
persoanei 4.** Vezi și
[verificarea persoanei 2](verificare-raluca-m2.md) și
[verificarea persoanei 3](verificare-stefan-m2.md). Starea părții Dianei este în
[ghidul Dianei](verificare-diana-m2.md). Aceste API-uri nu existau în M1.
Rularea comună și analiza sunt descrise în [ghidul persoanei 4](verificare-giulia-m2.md).

## 1. Identificatorii variantelor

Folosim aceleași ID-uri în interfață, în registrul comun și în rezultate:

| ID | Implementare | Disponibilitate la M1 | Responsabil pentru continuarea M2 |
|---|---|---|---|
| `baseline` | Referința simplă cu JOIN | Există | Diana |
| `antipattern` | Monolit N+1 | Există | Raluca |
| `antipattern_join` | Monolit JOIN | Există | Raluca |
| `pattern` | Repository/Facade, conexiune per operație | Există | Stefan |
| `pattern_cache` | Repository/Facade și Proxy, conexiune per operație | Există | Giulia |
| `pattern_singleton` | Același Repository/Facade cu Singleton, fără cache | De realizat | Stefan, folosind mecanismul Ralucăi |
| `pattern_pool` | Același Repository/Facade cu Pool, fără cache | De realizat | Stefan, folosind mecanismul Ralucăi |

`pattern` este referința per operație în comparația conexiunilor; nu inventăm
și o variantă distinctă `pattern_per_operation`. Pentru comparația principală
pool-ul are capacitatea 4, declarată în rezultate. Alte capacități sunt pentru M3.

## 2. Punctul comun de acces — realizat de Diana

Diana realizează registrul și adaptoarele în noul `catalog/variants.py`.
Interfața publică implementată este:

```python
def list_variants() -> list[VariantInfo]: ...
def open_variant(variant_id: str, database: Path, *, pool_size: int = 4) -> VariantSession: ...
```

`VariantInfo` are câmpurile `id`, `label`, `available`, `supports_author_search`
și `supports_cache`. Disponibilitatea/capabilitățile reflectă implementarea
reală instalată. Pentru cele două variante viitoare constructorii pot lipsi
inițial; o importare indisponibilă nu trebuie să împiedice pornirea aplicației.

`VariantSession` este un adaptor cu această interfață:

| Membru | Comportament |
|---|---|
| `catalog` | Obiectul care execută operațiile comune ale catalogului |
| `metrics() -> dict` | Fotografie a metricilor, fără SQL sau modificarea stării |
| `reset_metrics() -> None` | Resetează contoarele, păstrează datele, cache-ul și conexiunile |
| `clear_cache() -> None` | Golește numai cache-ul; pentru variantele fără cache nu are efect |
| `close() -> None` | Eliberează resursele deținute; apelabil repetat, după oprirea operațiilor |

Adaptoarele M1 pot transforma închiderile în operații fără efect, deoarece
acele implementări închid deja conexiunea după fiecare operație. Colegii
integrează metodele suplimentare descrise mai jos, fără schimbarea API-ului UI.
După închiderea sesiunii, alte operații sunt respinse clar; nu se redeschide
implicit o sesiune închisă. Deschiderea unei variante indisponibile produce
`NotImplementedError`, iar un ID necunoscut `ValueError`. Erorile de domeniu
rămân `CatalogError`; erorile SQLite și `TimeoutError` la achiziția unei
conexiuni sunt erori tehnice și se raportează separat în benchmark.

## 3. Operațiile și metricile

`catalog` păstrează metodele și comportamentul din `catalog/contract.py`:
`list_books()`, `search_books(title)`, `get_book(book_id)`,
`borrow_book(book_id)`, `return_book(book_id)`, `query_count` și
`reset_metrics()`. Tipurile rămân `Book`, `list[Book]`, `None` și `CatalogError`,
conform operației. Extensia M2 este `search_by_author(name: str) -> list[Book]`,
cu comportamentul stabilit în [experimentul de efort](experiment-efort.md).

Nu implementăm provizoriu căutarea după autor prin filtrarea rezultatului
`list_books()`: ar introduce alt SQL și alte costuri în măsurători. Dacă
metoda nu este încă implementată, capabilitatea este dezactivată în UI;
apelul direct produce `NotImplementedError`.

`metrics()` întoarce întotdeauna exact aceste chei:

| Cheie | Semnificație |
|---|---|
| `sql_queries` | Numărul cumulativ de instrucțiuni SQL ale operațiilor, de la ultima resetare |
| `cache_hits` | Hit-uri cumulative de la resetare; `None` fără cache |
| `cache_misses` | Miss-uri cumulative de la resetare; `None` fără cache |
| `cache_entries` | Numărul actual al intrărilor; `None` fără cache |

Contoarele sunt întregi nenegative. SQL-ul exclude tranzacțiile și configurarea
inițială a conexiunilor. Pentru un apel/lot, Diana măsoară timpul în backend și
calculează diferența contoarelor înainte/după; `cache_entries` este o stare,
nu un contor de scăzut. Apelurile măsurate nu se suprapun în aceeași sesiune
demonstrativă, pentru a evita contaminarea metricilor. Benchmark-ul concurent
folosește agregarea sigură pregătită de Stefan/Raluca, cu resetare între loturi.

## 4. Ce livrează colegii pentru această interfață

**Raluca** realizează provider-ele cu `connection()` ca manager de context,
`query_count`, `reset_metrics()` și `close()` în `pattern/connections.py`.
Constructorii conveniți sunt `PerOperationProvider(database: Path)`,
`SingletonConnectionProvider(database: Path)` și
`PoolConnectionProvider(database: Path, *, pool_size: int = 4)`.
Contextul gestionează commit-ul
sau rollback-ul, apoi eliberarea conexiunii. Contorul agregat este sigur între
fire; nu se contorizează de două ori aceeași instrucțiune. Singleton-ul este
izolat după calea canonică a bazei și configurație; `close()` eliberează și
înregistrarea lui, astfel încât resetarea să poată crea o instanță nouă.

**Stefan** expune în `pattern/service.py` funcțiile
`create_singleton_service(database: Path)` și
`create_pool_service(database: Path, *, pool_size: int = 4)`. Ele întorc servicii
cu aceleași operații și `query_count`, plus `close()`. Serviciul construit de
fabrică deține provider-ul și îl închide la final; repository-urile workerilor
nu închid independent provider-ul partajat. Păstrează utilizarea existentă
`LibraryService(database)` și `BookRepository(database)` pentru per operație.

**Giulia** păstrează `CachedLibraryService(database)` și expune pe serviciu
`cache_metrics() -> dict` cu cheile `hits`, `misses`, `entries`, plus
`clear_cache() -> None`. Diana mapează aceste valori în `VariantSession`.
Metricile M1 existente pot fi adaptate de Diana până este gata această expunere.
Golirea cache-ului nu resetează contoarele; `reset_metrics()` nu golește cache-ul.
Giulia folosește aceleași ID-uri pentru benchmark și face grupările după
volum, scenariu, workeri, capacitate și stare cache, fără a uni condiții diferite.

Diana deține registrul comun și poate pregăti de acum încărcarea întârziată a
constructorilor, după numele și modulele fixate aici. Când colegii integrează
funcțiile reale, devin disponibile fără modificări de pagini sau rute. O eroare
într-o implementare prezentă nu se ascunde prin înlocuirea ei cu altă variantă.
Pentru benchmark, Giulia poate păstra registrul M1 compatibil
și îl poate adapta la același punct de acces; îl folosește la nivelul întregii
probe și închide resursele după terminarea tuturor workerilor.

## 5. Resetarea demonstrației — realizată de Diana

Fiecare utilizator demonstrativ are propriile sesiuni și baze, distincte pe
variante, pornite din aceleași date. Selecția variantei nu este globală.
„Resetează demonstrația” oprește accesul la sesiunile afectate, așteaptă
operațiile în curs, le închide, reface bazele și redeschide sesiunile. Datele
și rezultatele benchmark-ului Giuliei nu sunt modificate. „Golește cache-ul”
apelează numai `clear_cache()`. „Resetează contoarele” apelează numai
`reset_metrics()`. Aceste acțiuni au efecte distincte.

## 6. Cum poate Diana să termine codul fără să aștepte

Diana implementează registrul, adaptoarele pentru cele cinci variante reale
M1, paginile, măsurarea, resetarea și testele. Pentru variantele viitoare și
căutarea după autor utilizează în teste implementări false cu aceeași interfață,
injectate în registru. Astfel poate testa de acum toate ramurile interfeței.

În aplicația demonstrabilă, opțiunile neimplementate sunt marcate indisponibile.
Nu se afișează rezultate false și nu se execută baseline sub eticheta Singleton
sau Pool. La integrare se înlocuiesc constructorii indisponibili cu cei reali
și se activează capabilitățile, fără reproiectarea UI-ului.

Pentru afișarea rezultatelor statistice, Giulia păstrează coloanele sumarului
M1: `variant`, `books`, `scenario`, `samples`, `median_ms`, `mean_ms`,
`stdev_ms`, `min_ms`, `max_ms`, `median_peak_python_kib`, `sql_queries`.
Adaugă `run_id`, `commit`, `workers`, `connection_policy`, `pool_size`,
`cache_state`; câmpurile neaplicabile rămân goale. `connection_policy` folosește
`per_operation`, `singleton`, `pool`, iar `cache_state` folosește `none`,
`cold`, `warm`. La citirea datelor istorice M1, dimensiunile lipsă sunt afișate
ca neprecizate, fără inventarea unei configurații. În M2, gruparea include
toate aceste dimensiuni; coloanele noi nu schimbă sensul celor existente.

Diana poate implementa și testa de acum căutarea după autor în baseline și în
UI, pe un branch separat de baza experimentului de efort. Cerința și testele
se comunică evaluatorilor; implementarea baseline/UI nu se introduce în baza
lor comună și nu este consultată înainte de terminarea încercărilor independente.
Integrarea acestei soluții se face după măsurarea efortului.

Pentru prezentarea rezultatelor, tabelele existente M1 și datele de test permit
pregătirea afișării. Datele de test sunt etichetate; rezultatele finale M2 vor
fi înlocuite cu cele reale ale Giuliei. Nu pretindem că măsurătorile viitoare
pot fi produse înaintea implementărilor.

**Diana își poate finaliza codul și testele proprii acum. Verificarea finală cu
Singleton/Pool, căutarea colegilor și rezultatele reale rămâne necesară după
livrarea lor.** Fiecare coleg verifică interfața convenită pe componenta sa;
compatibilitatea reală nu este demonstrată numai prin teste cu implementări false.
