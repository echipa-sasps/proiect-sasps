# Verificarea persoanei 3 — etapa 2

## Implementare și integrare

`BookRepository(database)` folosește implicit `PerOperationProvider` și
acceptă `provider=` pentru reutilizarea mecanismelor persoanei 2. Interogările,
maparea la `Book` și actualizările condiționate sunt identice pentru toate
politicile; instrumentarea SQL este delegată o singură dată provider-ului.

`pattern/service.py` expune `create_singleton_service(database)` și
`create_pool_service(database, pool_size=4)`. Serviciul permite operații
concurente, respinge apelurile după închidere și închide resursele deținute
după terminarea operațiilor. Un repository care primește un provider îl
împrumută; închiderea lui nu închide provider-ul partajat. Un repository
injectat în serviciu rămâne în responsabilitatea apelantului.

Două servicii Singleton pentru aceeași cale împart provider-ul și contoarele;
conexiunea este închisă de ultimul proprietar. Construirea și reținerea sunt
coordonate cu închiderea, inclusiv când se creează servicii din mai multe fire.
Resetarea contoarelor este permisă numai între loturi și păstrează datele.

`search_by_author(name)` este implementată în Repository și delegată prin
Facade: subșir literal, ignorare a cazului ASCII, ordine după ID și stare
actuală după scrieri. Șirul gol întoarce toate cărțile. Registrul activează
automat `pattern_singleton` și `pattern_pool` în laborator. Toate cele trei
variante pe straturi permit căutarea după autor. Extensia ulterioară a persoanei
4 expune acum aceeași căutare prin delegare în Proxy;
vezi [evaluarea comună](verificare-giulia-m2.md).

## Comenzi pentru WSL

Din rădăcina proiectului:

```bash
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m unittest discover -v

p3_output="rezultate/etapa2/persoana3/rulare-$(date +%Y%m%d-%H%M%S)"
python -m benchmark.concurrent --sizes 1000 --iterations 100 --repeats 10 --workers 1 4 8 --output "$p3_output/concurenta.csv"
python -m benchmark.maintainability --output "$p3_output/mentenabilitate.csv"
```

Directorul este creat automat. Fiecare comandă protejează fișierele existente;
folosiți o serie nouă pentru fiecare rulare. Benchmark-ul produce CSV brut,
`concurenta-summary.csv` și `concurenta.json`; Radon produce CSV și JSON.
JSON-urile păstrează configurația, versiunile și hash-urile surselor efective,
inclusiv dacă versiunea de lucru nu este încă un commit.

Pentru evaluarea comună pe toate volumele schimbați numai `--sizes` în
`--sizes 100 1000 10000 50000`. Scenariile și formatele sunt pregătite pentru
persoana 4; această comandă durează mai mult. Rezultatele vechi M1 și ale
persoanei 2 sunt păstrate separat.

## Scenarii și corectitudine

`benchmark.concurrent` folosește serviciile reale prin registrul comun,
la 1/4/8 workeri, fără cache, cu pool fix 4. `--iterations 100` înseamnă
**100 de cicluri în total**, distribuite între workeri:

- `read`: o citire per ciclu, 100 de apeluri și 100 de instrucțiuni SQL.
- `read_write`: citire, împrumut, citire, returnare, citire; 500 de apeluri și
  500 de instrucțiuni SQL. Împrumutul și returnarea sunt operații distincte,
  fiecare cu propria tranzacție, ca în aplicație.

Fiecare worker folosește un subset distinct de cărți, pentru operații valide
fără conflicte de disponibilitate intenționate. Fiecare citire este verificată,
iar după lot se verifică ordinea, numărul și disponibilitatea tuturor cărților.
Separat, testele execută împrumuturi asupra **aceleiași** cărți: exact unul
reușește și celelalte produc `CatalogError`, fără erori tehnice.

Sunt numărate operațiile încercate/reușite, ciclurile complete, erorile de
domeniu, SQLite, timeout, validare și erorile neașteptate. Un rezultat incorect
nu este numărat ca succes. CLI-ul întoarce cod de eroare dacă un lot eșuează.
Aceste verificări acoperă inclusiv accesul simultan la patru conexiuni,
închiderea în timpul unei operații și resetarea demonstrației din UI.

Verificarea la livrarea persoanei 3: **189 de teste trecute**. Seria arhivată în
`rezultate/etapa2/persoana3/concurenta.csv` conține **180 de probe**, cu
54.000 de apeluri reușite în trecerile cronometrate, zero erori și zero stări
finale incorecte. Trecerile separate de memorie au trecut aceleași verificări.

## Interpretarea măsurătorilor

Durata lotului exclude generarea, copierea datelor, inițializarea, încălzirea,
validarea finală și închiderea. `setup_ms` și `close_ms` sunt păstrate separat.
Ordinea variantelor este rotită/inversată între repetări. Fiecare probă și
trecere de memorie pornește din aceeași bază inițială.

Debitul reprezintă apeluri de catalog reușite pe secundă. Nu comparați direct
numărul de cicluri între scenarii cu număr diferit de operații. Memoria Python
este măsurată cu `tracemalloc` într-o trecere separată, cu o sesiune nouă;
exclude inițializarea provider-ului și include workerii. Nu reprezintă memoria
totală SQLite/RSS. Erorile și SQL-ul trecerii de memorie sunt păstrate separat.

Sumarul păstrează media, mediana, abaterea standard, min/max și configurațiile
distincte: run/commit, volum, scenariu, workeri, politică, capacitate și cache.
Formatul include coloanele comune M1 și poate fi citit de pagina de rezultate.
Nu combinați medii sau serii diferite într-un singur clasament.

Mediane orientative ale loturilor arhivate, în milisecunde:

| Scenariu | Workeri | Per operație | Singleton | Pool (4) |
|---|---:|---:|---:|---:|
| Citire | 1 | 17,630 | 5,224 | 5,442 |
| Citire | 4 | 81,784 | 23,614 | 45,331 |
| Citire | 8 | 133,196 | 46,364 | 71,497 |
| Citire/scriere | 1 | 817,714 | 682,455 | 647,088 |
| Citire/scriere | 4 | 914,777 | 857,739 | 829,147 |
| Citire/scriere | 8 | 998,650 | 856,525 | 790,663 |

Reutilizarea a redus costul deschiderilor repetate. Singleton a fost mai rapid
decât pool-ul la citiri concurente mici, iar pool-ul a avut durate mai mici
în scenariile cu scrieri din această serie. Mai mulți workeri nu au îmbunătățit
automat debitul: intervin sincronizarea, planificarea firelor și limita SQLite
de un singur scriitor simultan. Rezultatele nu susțin un clasament universal.

Seria a fost folosită pentru verificarea integrării; într-o parte a rulării
au fost executate și testele proiectului. Pentru concluziile finale de
performanță repetați seria pe laptop fără alte sarcini concurente. Mediul exact
și hash-urile codului sunt păstrate în `concurenta.json`.

## Organizare și Radon

`benchmark.maintainability` măsoară LOC/SLOC/LLOC, număr de clase și funcții,
complexitate ciclomatică și indicele de mentenabilitate. Raportul include
modulele originale, monolitul JOIN cu **metodele moștenite efective**, nucleul
Repository/Facade și totalul pe straturi cu infrastructura conexiunilor.
Metoda N+1 suprascrisă nu este inclusă în clasa JOIN efectivă.

Pentru complexitatea medie, metodele sunt numărate o singură dată, fără a
adăuga și mediile claselor. MI pentru modulele combinate este recalculat din
sursa combinată, nu obținut prin media scorurilor. JSON-ul păstrează și sursele
analizate și complexitățile individuale. Scopurile efective sunt extrase pentru
analiză; nu modifică aplicația.

În raportul arhivat, monolitul JOIN efectiv are 74 SLOC, CC maxim 3 și MI
59,75; nucleul Repository/Facade are 136 SLOC, CC maxim 6 și MI 38,90.
Totalul pe straturi cu toate mecanismele de conexiune are 361 SLOC și MI
26,64. Infrastructura include funcționalități suplimentare de concurență și
ciclu de viață, deci totalul nu are același set de responsabilități ca monolitul M1.

Repository separă SQL-ul și maparea, Facade gestionează regulile de domeniu,
iar provider-ele gestionează tranzacțiile și resursele. Separarea costă clase,
delegări și coordonarea proprietarilor. Scorurile observate nu demonstrează un
avantaj automat de mentenabilitate; trebuie interpretate cu modificările reale
necesare extensiei și cu diferențele de responsabilitate.

## Comparația extensiei

[`rezultate/etapa2/persoana3/efort/`](../rezultate/etapa2/persoana3/efort/README.md)
păstrează patch-uri și numărători pentru ordinea Repository/Facade, apoi
monolit JOIN, din aceeași bază. Diferențele aplicației sunt 2 fișiere/7 linii,
respectiv 1 fișier/11 linii, cu câte 12 linii de teste noi. Ambele copii trec
4 teste de acceptanță și 25 de regresie. Schimbarea conexiunilor este exclusă
din această numărătoare, pentru a izola extensia după autor.

Timpul activ nu a fost cronometrat; câmpul rămâne necompletat. Aceste artefacte
susțin comparația schimbărilor de cod, fără a simula un experiment uman
independent sau a susține concluzii despre productivitate.
