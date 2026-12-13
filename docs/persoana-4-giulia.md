# Giulia — benchmark, cache și analiza rezultatelor

**Rolul tău:** să continui benchmark-ul și rulările comune din M1, să arăți
în ce condiții ajută cache-ul și să transformi măsurătorile în comparații
explicabile. Păstrezi împreună rularea, sumarizarea și analiza rezultatelor.

**Livrare tehnică M2:** API-ul cache-ului, delegarea căutării după autor,
benchmark-ul comun, verificarea invalidării, graficele și sinteza sunt
implementate. Vezi [verificarea și reproducerea persoanei 4](verificare-giulia-m2.md).
Timpii activi ai extensiei lipsesc din sursele echipei și rămân necompletați.

## Ce avem deja pe partea ta

Există Proxy-ul pentru detaliile cărților, invalidarea după modificări făcute
prin aceeași instanță și comparația pentru citirea repetată a aceleiași cărți.
Acest caz avantajează cache-ul. El este local instanței și nu are limită de
capacitate; efectele acestor limite nu au fost încă evaluate complet.

## Ce ai de făcut pentru M2

**1. Continui benchmark-ul și rulezi experimentele comune.** Extinzi evaluarea
existentă cu variantele și scenariile pregătite de echipă, inclusiv 50.000 de
cărți și comparația la 1/4/8 fire de execuție. Folosești datele pregătite de
Diana și variantele integrate de Raluca/Stefan. Asiguri aceleași condiții între
variante, repetările, păstrarea datelor brute și informațiile despre mediul de
rulare. Rezultatele M2 rămân separate de pilotul M1.

**2. Evaluezi cache-ul în situații diferite.** Compari aceeași aplicație fără și
cu cache pentru citiri repetate ale aceleiași cărți, citiri ale unor cărți
diferite și un amestec al celor două. Separi cache-ul gol la început de cel
care conține deja datele cerute. Urmărești timpul, numărul interogărilor,
hit-urile și miss-urile cache-ului și memoria folosită. Expui aceste metrici
și pentru demonstrația web integrată de Diana.

**3. Verifici costul modificărilor și al invalidării.** Adaugi scenarii cu citiri
amestecate cu împrumuturi/returnări și verifici disponibilitatea după schimbări.
Arăți și limita actuală: o modificare făcută prin altă instanță poate lăsa date
vechi în cache. Nu este suficient să măsurăm o accelerare dacă rezultatul nu
mai este corect.

**4. Realizezi sumarizările și graficele comune.** Folosești rezultatele
rulărilor comune și metricile colectate de Stefan pentru comparații despre N+1/JOIN,
Repository/Facade, cache și conexiuni. Prezinți mediana, media, variația și
numărul probelor, fără a amesteca volume sau condiții diferite.

**5. Centralizezi rezultatele experimentului de extensibilitate.** Pui împreună
timpii, modificările și dificultățile notate de Raluca și Stefan când adaugă
căutarea după autor. Verifici că rezultatele funcționale sunt aceleași. După
comparație, adaptezi Proxy-ul pentru a expune și delega căutarea după autor
către Repository. Cache-ul rămâne pentru detaliile cărților; noua căutare nu
are nevoie de un cache separat.

**6. Pregătești analiza comparativă pentru M2.** Pentru fiecare temă explici
ce ajută, ce cost introduce soluția și unde apar limitele. Fiecare coleg
contribuie cu interpretarea părții sale; tu centralizezi tabelele, graficele
și concluziile și ajuți la verificarea reproducerii rezultatelor.

## Ce trebuie să ai gata la M2

- Benchmark-ul extins și măsurătorile comune, cu date brute și condiții de rulare păstrate.
- Comparații cache/fără cache în cazuri favorabile și mai puțin favorabile.
- Verificarea invalidării și explicarea limitelor de corectitudine ale cache-ului.
- Tabele și grafice generate din măsurătorile echipei.
- Sinteza efortului pentru căutarea după autor și analiza comparativă finală.

## Ce respecți ca Diana să poată lucra în paralel

Păstrezi ID-ul `pattern_cache` și constructorul
`CachedLibraryService(database)`, conform
[acordului de integrare](integrare-paralela.md). Expui pe serviciu
`cache_metrics()` cu `hits`, `misses`, `entries` și `clear_cache()`.
`reset_metrics()` păstrează intrările, iar `clear_cache()` nu resetează
contoarele. Pentru căutarea după autor delegi `search_by_author(name)`.

Folosești aceleași ID-uri și operații în benchmark și formatul de sumar fixat
în acord, păstrând coloanele M1 și adăugând dimensiunile M2. Diana poate adapta
metricile existente M1 și poate testa interfața înaintea extensiilor tale;
tu verifici aceleași reguli pe implementarea reală și îi furnizezi rezultatele
reale după rulare. Înlocuitorii din teste nu sunt măsurători ale proiectului.

## Cu cine colaborezi

Diana pregătește datele și verificările comune și verifică independent că
experimentele se pot reproduce. Raluca și Stefan pregătesc variantele și
scenariile de conexiuni/concurență și contribuie cu interpretarea lor.
Tu continui benchmark-ul, rulezi comparațiile și centralizezi analiza.
Pentru laboratorul web al Dianei explici scenariile și metricile și îi furnizezi
rezultatele pentru prezentare; implementarea interfeței îi revine ei.

Pentru continuarea după M2, vezi [planul M3](etapa-3.md).
