# Stefan — arhitectură, concurență și mentenabilitate

**Rolul tău:** să faci variantele de conexiuni comparabile în arhitectura
existentă și să evaluezi comportamentul simultan și costul organizării codului.
Continui partea de Repository, Facade și separare a responsabilităților din M1.

**Stare M2:** integrarea provider-elor, fabricile publice, căutarea după autor,
scenariile concurente și raportul Radon sunt implementate. Vezi
[verificarea și reproducerea persoanei 3](verificare-stefan-m2.md).

## Ce avem deja pe partea ta

Repository și Facade sunt implementate, iar serviciul poate utiliza un
repository alternativ, inclusiv Proxy-ul Giuliei. Extensia M2 include acum teste
la 1/4/8 fire, scenarii reproductibile și colectarea metricilor de mentenabilitate.

## Ce ai de făcut pentru M2

**1. Integrezi mecanismele de conexiuni realizate de Raluca.** Aceleași operații
ale catalogului trebuie să poată folosi conexiune per operație, Singleton sau
Object Pool. Păstrezi aceeași logică și același SQL, astfel încât să măsurăm
efectul conexiunilor, nu al unor optimizări făcute simultan.

**2. Pregătești și verifici scenariile de lucru simultan.** Pregătești
comparația la 1, 4 și 8 fire de execuție, separat pentru citiri și pentru
operații cu scrieri. Giulia execută măsurătorile comune, iar tu interpretezi
cu Raluca operațiile reușite pe secundă, timpul și erorile. Verifici și cazul în
care două persoane încearcă să împrumute aceeași carte: un singur împrumut
trebuie să reușească dacă nu există o returnare între ele.

**3. Evaluezi organizarea și mentenabilitatea codului.** Compari monolitul cu
Repository/Facade folosind metrici precum complexitatea, dimensiunea codului
și indicele de mentenabilitate oferit de Radon. Explici responsabilitățile
separate și costul claselor/delegărilor suplimentare. Nu tratăm un scor static
mai bun ca dovadă suficientă că o soluție se modifică mai ușor.

**4. Participi la experimentul de căutare după autor.** Realizezi aceeași
extensie în Repository/Facade și în monolitul cu JOIN, începând cu varianta pe
straturi. Notezi timpul activ, modificările și regresiile. Raluca începe în
ordinea inversă, pentru a reduce influența experienței acumulate în prima
încercare. Vezi [comparația efortului](experiment-efort.md).

**5. Integrezi căutarea după autor în Repository/Facade.** După măsurarea
efortului, răspunzi de implementarea finală în varianta pe straturi și verifici
că funcția este disponibilă cu toate cele trei mecanisme de conexiune.

## Ce trebuie să ai gata la M2

- Variantele de conexiuni integrate în Repository/Facade și funcțional echivalente.
- Scenarii și teste pentru 1/4/8 fire de execuție, plus interpretarea rezultatelor rulate de Giulia.
- O comparație a organizării codului, susținută de Radon și observații concrete.
- Rezultatele proprii ale comparației de efort și extensia variantei pe straturi.

## Ce respecți ca Diana să poată lucra în paralel

Urmezi [acordul de integrare](integrare-paralela.md) și expui constructorii
`create_singleton_service(database)` și
`create_pool_service(database, pool_size=4)` în `pattern/service.py`.
Serviciile păstrează operațiile catalogului și expun `query_count`,
`reset_metrics()` și `close()`; fabrica deține provider-ul și îl închide la
final, după terminarea workerilor. Utilizarea per operație existentă rămâne
compatibilă. Nu creezi un ID nou pentru ea: folosim în continuare `pattern`.

Diana poate testa deja UI-ul cu același contract. Tu livrezi constructorii
reali și verifici compatibilitatea; paginile nu trebuie să cunoască politica
de conexiune. Pentru autor implementezi `search_by_author(name)` conform
cerinței comune. Încercările de efort pornesc din baza fără soluția baseline/UI
a Dianei; consulți numai cerința și testele înainte de măsurare.

## Cu cine colaborezi

Raluca realizează mecanismele de conexiune; tu le integrezi și evaluezi
concurența. Giulia include scenariile în benchmark, rulează comparațiile comune
și produce sumarizările și graficele; Diana asigură datele și verificările comune.
Pentru mentenabilitate, pui împreună metricile și observațiile
obținute când tu și Raluca adăugați căutarea după autor.

Pentru continuarea după M2, vezi [planul M3](etapa-3.md).
