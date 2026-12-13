# Verificarea persoanei 4 — etapa 2

## Funcționalități implementate

`CachedLibraryService(database)` expune `cache_metrics()` cu `hits`, `misses`,
`entries`, plus `clear_cache()`. Resetarea contoarelor păstrează intrările;
golirea cache-ului păstrează contoarele. Proxy-ul deleagă căutarea după autor
către Repository, fără cache nou sau filtrare în memorie.

Citirea, contoarele și invalidarea sunt sincronizate în aceeași instanță.
Scrierile elimină intrarea afectată inclusiv după erori tehnice; citirile
ulterioare verifică baza. Închiderea eliberează repository-ul creat intern;
un repository injectat rămâne în responsabilitatea apelantului.

`benchmark.suite` reunește benchmark-ul secvențial M2, scenariile concurente
ale persoanei 3, Radon, verificarea cache-ului, centralizarea extensiei,
grafice PNG/SVG și analiza generată din date. Pilotul `benchmark.run` rămâne
disponibil pentru reproducerea M1; seriile istorice sunt păstrate separat.

Verificarea implementării a trecut **204 teste** și rulări mici de integrare
cu 20 de cărți. Seria finală pe cele patru volume se generează local prin
comanda de mai jos; rezultatele ei nu sunt înlocuite cu date demonstrative.

## Comanda completă pentru WSL

Din rădăcina proiectului:

```bash
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m unittest discover -v

p4_output="rezultate/etapa2/persoana4/rulare-$(date +%Y%m%d-%H%M%S)"
python -m benchmark.suite --sizes 100 1000 10000 50000 --repeats 10 --operations 32 --iterations 16 --output-dir "$p4_output"
```

Comanda creează un director nou și protejează orice serie existentă. Rulați-o
după terminarea testelor, fără alte sarcini concurente. Produce 1.080 de probe
secvențiale și 720 de probe concurente, fiecare cu o trecere separată de memorie.
Pool-ul are capacitatea fixă 4; comparația concurentă folosește 1/4/8 workeri.

`--operations 32` fixează 32 de cereri în scenariile de citire și 32 de cicluri
în scenariul secvențial cu scrieri. `--iterations 16` fixează 16 cicluri totale
în lotul concurent, distribuite între workeri. Un ciclu cu scrieri conține
cinci apeluri: citire, împrumut, citire, returnare, citire. Pentru loturi mai
lungi puteți folosi 100 pentru ambii parametri, într-o serie separată.
Citirile distincte impun `operations <= cel mai mic volum`.

O verificare rapidă folosește un alt director și
`--sizes 100 --repeats 2 --operations 8 --iterations 8`.

## Fișierele produse

- `secvential.csv` și `secvential-summary.csv`: probele SQL/organizare/cache și
  sumarul pe variantă, volum, scenariu și cache rece/cald.
- `concurenta.csv` și `concurenta-summary.csv`: timp, debit, SQL, erori și
  corectitudine la 1/4/8 workeri, fără cache.
- JSON-urile seriilor și `manifest.json`: mediu, pachete, parametri, versiune
  Git, surse exacte identificate prin SHA-256 și starea rulării.
- `mentenabilitate.csv`/`.json`: metricile Radon și sursele analizate.
- `verificare-cache.json`: invalidarea locală și demonstrarea citirii vechi
  după o scriere făcută prin altă instanță.
- `efort.csv`: modificările reale ale persoanelor 2/3, cu timpii lipsă păstrați.
- `grafice/`: figuri PNG și SVG; `analiza.md`: tabele și interpretări generate
  din măsurătorile acelei rulări.

Sumarizările persoanei 4 sunt descoperite automat în pagina `/rezultate`.
Fiecare serie păstrează propriile condiții; datele M1 nu primesc retroactiv
configurații inventate. Funcționalitățile cache-ului și căutarea după autor
sunt disponibile și în laboratorul web existent.

## Comparații și condiții identice

Pentru N+1/JOIN și organizarea codului se compară cele cinci variante M1,
cu aceeași conexiune per operație și aceleași interogări/scenarii. Variantele
Singleton/Pool se compară separat cu `pattern` în benchmark-ul concurent.
Listarea, căutarea după titlu și căutarea după autor sunt verificate față
de baseline; rezultatele diferite nu sunt raportate ca probe corecte.

Cache-ul este comparat cu același Repository/Facade fără cache:

| Scenariu | Cache rece | Cache cald |
|---|---|---|
| Aceeași carte, 32 de citiri | 1 miss, 31 hit-uri | 32 hit-uri, zero SQL |
| 32 de cărți distincte | 32 miss-uri | 32 hit-uri |
| Alternare carte frecventă/alte cărți | 17 miss-uri, 15 hit-uri | 32 hit-uri |
| 32 de cicluri cu împrumut/returnare | 129 SQL | 128 SQL |

Controlul fără cache folosește 32 SQL la citiri și 160 SQL la cele 32 de
cicluri cu scrieri. Fiecare disponibilitate este verificată înainte/după
scriere. Datele sunt refăcute din aceeași bază inițială pentru fiecare probă
și trecere de memorie. Ordinea variantelor și stărilor cache este alternată.

Încălzirea SQLite/OS folosește aceleași ID-uri. La rece sunt eliminate numai
intrările cache, apoi sunt resetate contoarele. Cache-ul cald păstrează
intrările, dar nu include costul populării în timpul măsurat; acesta nu este
un cost zero al primei utilizări.

## Memorie, corectitudine și limite

Timpul și memoria sunt măsurate în treceri separate. Pentru memorie,
`tracemalloc` începe înainte de încălzirea cache-ului; astfel intrările unui
cache cald sunt incluse. `warm_python_kib` descrie starea înaintea operației,
`peak_python_kib` vârful, iar `retained_python_kib` memoria rămasă după
eliminarea rezultatului și colectarea obiectelor temporare. Aceste valori
descriu alocări Python ale sesiunii, nu cache-ul izolat, RSS sau totalul SQLite.

Cache-ul este local și nelimitat. O altă instanță poate modifica disponibilitatea
fără să invalideze intrarea existentă. `verificare-cache.json` demonstrează
explicit această limită și verifică reîmprospătarea după `clear_cache()`;
căutarea delegată vede deja starea curentă. Limitarea nu este ascunsă prin
rescrierea cache-ului sau prin includerea unui rezultat vechi ca probă validă.

Sumarul păstrează toate dimensiunile M2, inclusiv dimensiunea lotului, și
raportează media, mediana, SD, min/max și numărul probelor. Graficele nu
combină serii sau configurații diferite; barele timpului arată min/max în
jurul medianei. CLI-ul oprește sinteza dacă există probe incorecte, păstrând
datele brute și marcând manifestul ca eșuat.

Rezultatele descriu scenariile efectiv rulate. Cache-ul rece pe ID-uri distincte
poate adăuga memorie și administrare fără SQL evitat. Scrierile și invalidările
reduc reutilizarea. Mai mulți workeri sau conexiuni nu garantează un avantaj
pe SQLite, care permite un singur scriitor simultan. Capacitatea limitată a
cache-ului și variația dimensiunii pool-ului rămân în M3.

## Sinteza extensibilității

Centralizarea preia patch-urile și numărătorile persoanelor 2/3 în ordinea
consemnată și păstrează separat aplicația și testele. Același contract pentru
autor rulează acum pe toate variantele, inclusiv Proxy. Lipsesc timpii activi
și observațiile unor încercări umane independente; câmpurile rămân goale.
Numărul de linii și Radon nu substituie aceste măsurători și nu demonstrează
productivitatea echipei.
