# Raluca — gestionarea conexiunilor și costul extinderii

**Rolul tău:** să adaugi comparația dintre modurile de gestionare a conexiunilor
și să contribui la evaluarea efortului de modificare. Continui experiența cu
varianta monolitică și cu izolarea cauzelor diferențelor de performanță.

**Livrare implementată:** cele trei provider-e, teste de tranzacții/resurse și
concurență, căutare după autor în ambele monolite și microbenchmark separat.
Vezi [verificarea și reproducerea părții persoanei 2](verificare-raluca-m2.md).
Integrarea provider-elor în serviciile finale rămâne la Stefan; modificările
comparate și exemplul de tabel de efort sunt explicate separat în ghid.

## Ce avem deja pe partea ta

Monolitul cu N+1 și controlul său cu JOIN sunt implementate și testate.
Efectul N+1 a fost măsurat în pilot. Variantele M1 folosesc conexiune per
operație. Singleton și Object Pool sunt acum disponibile ca mecanisme în
`pattern/connections.py`, pentru integrarea M2 de către Stefan.

## Ce ai de făcut pentru M2

**1. Realizezi cele trei moduri de gestionare a conexiunilor.** Păstrezi
conexiunea per operație ca referință și adaugi o conexiune unică reutilizată,
cu acces sincronizat — Singleton — și un număr limitat de conexiuni reutilizate
— Object Pool. Stefan le va integra în aceeași arhitectură de acces la date.

**2. Verifici că reutilizarea conexiunilor este corectă.** Urmărești închiderea
resurselor, eliberarea lor după erori, accesul simultan și comportamentul când
toate conexiunile din pool sunt ocupate. Scopul este să avem mecanisme sigure,
nu doar variante care par mai rapide într-o rulare simplă.

**3. Analizezi costurile mecanismelor de conexiune.** Împreună cu Stefan compari
rezultatele pentru citiri și scrieri: costul creării/reutilizării conexiunilor,
așteptarea, blocajele și erorile. Explici când complexitatea suplimentară a
Singleton/Pool se justifică și când nu apare un avantaj.

**4. Participi la experimentul de căutare după autor.** Măsori realizarea
aceleiași funcționalități în monolitul cu JOIN și în Repository/Facade,
începând cu monolitul. Notezi timpul activ, modificările necesare și problemele
întâlnite. Stefan face aceeași comparație în ordinea inversă; detaliile sunt în
[comparația efortului](experiment-efort.md).

**5. Implementezi și integrezi căutarea după autor în variantele monolitice.**
După experiment, răspunzi de funcția finală atât în monolitul cu JOIN, cât și
în varianta N+1. Păstrezi N+1 la listare în varianta care îl studiază.

## Ce trebuie să ai gata la M2

- Cele trei mecanisme de conexiune, utilizabile în comparația comună.
- Verificări ale gestionării corecte a resurselor și erorilor.
- O explicație a avantajelor, costurilor și limitelor observate la conexiuni.
- Rezultatele proprii ale comparației de efort și extensia variantelor monolitice.

## Ce respecți ca Diana să poată lucra în paralel

[Acordul de integrare](integrare-paralela.md) este interfața comună de urmat.
Provider-ele tale expun `connection()`, `query_count`, `reset_metrics()` și
`close()`. În `pattern/connections.py` păstrezi constructorii conveniți:
`PerOperationProvider(database)`, `SingletonConnectionProvider(database)` și
`PoolConnectionProvider(database, pool_size=4)`.
Contextul gestionează tranzacția și eliberarea conexiunii; contorul
este sigur între fire. Închiderea este repetabilă și permite o instanță nouă
pentru aceeași bază la resetarea demonstrației.

Stefan le conectează la serviciile cu ID-urile `pattern_singleton` și
`pattern_pool`; tu nu schimbi operațiile publice ale catalogului sau UI-ul.
Nu se resetează datele/cache-ul la resetarea contoarelor. Verifici respectarea
acestor reguli în testele componentei tale, astfel încât înlocuirea adaptorului
provizoriu să nu necesite schimbări în paginile Dianei.

Pentru încercările de efort folosești numai cerința și testele comune; soluția
baseline/UI dezvoltată separat de Diana nu intră în baza ta de pornire și nu
este consultată înainte de terminarea încercărilor independente.

## Cu cine colaborezi

Cu Stefan aplici interfața convenită pentru conexiunile din Repository și verifici
comportamentul concurent. Giulia include variantele în benchmark și rulează
măsurătorile comune, apoi centralizează rezultatele și comparația de efort.
Diana asigură datele și verificările comune.

Pentru continuarea după M2, vezi [planul M3](etapa-3.md).
