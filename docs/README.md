# Ce face fiecare pentru M2

Pentru M2 continuăm catalogul existent și evaluăm mai bine pattern-urile și
anti-pattern-urile. Împărțirea pornește de la contribuțiile M1, planul de pe
`giulia` și activitățile anunțate în `Milestone1_ButacuDiana.pptx`.
**Pilotul M1 există. Componentele tehnice M2 ale celor patru persoane sunt
implementate, inclusiv evaluarea comună, cache-ul și graficele. Timpii activi
umani ai experimentului de extensibilitate rămân neînregistrați.**
Vezi [ce funcționează și cum verifici](verificare-diana-m2.md).

Partea persoanei 2 are acum provider-ele de conexiuni și extensiile monolitice
implementate: [verificare, măsurători și limite](verificare-raluca-m2.md).

Persoana 3 a integrat conexiunile în Repository/Facade, căutarea după autor,
scenariile concurente și Radon:
[verificare și comenzi de reproducere](verificare-stefan-m2.md).

Persoana 4 oferă rularea comună pe cele patru volume, analiza cache-ului,
grafice și centralizarea rezultatelor:
[verificare și comanda completă pentru WSL](verificare-giulia-m2.md).

## Împărțirea pe persoane

| Persoană | Ce are de făcut pentru M2 | Ce trebuie să existe la final |
|---|---|---|
| **Diana** | Construiește laboratorul web comparativ: alegerea implementării, acțiuni reale, afișarea timpului/SQL, resetarea demonstrației și căutare după autor | Interfață integrată cu variantele proiectului, comparații demonstrabile și teste de integrare |
| **Raluca** | Realizează variantele de gestionare a conexiunilor: per operație, Singleton și Object Pool; studiază costurile și problemele lor; participă la comparația efortului de extindere | Cele trei variante funcționale și testate, explicația diferențelor și rezultate despre efortul schimbării |
| **Stefan** | Integrează conexiunile în arhitectura Repository/Facade, verifică lucrul simultan și evaluează organizarea și mentenabilitatea; participă la comparația efortului | Variante comparabile la 1/4/8 fire de execuție, teste concurente, metrici de cod și rezultate despre extensibilitate |
| **Giulia** | Continuă benchmark-ul din M1, rulează experimentele comune, evaluează cache-ul și realizează analiza și graficele | Măsurători comparative până la 50.000 de cărți, comparație cache/fără cache, tabele, grafice și concluzii |

Fiecare persoană are o explicație separată, cu activitățile și rezultatele sale:
[Diana](persoana-1-diana.md), [Raluca](persoana-2-raluca.md),
[Stefan](persoana-3-stefan.md), [Giulia](persoana-4-giulia.md).

## Ce urmărim împreună

M1 a arătat ce se întâmplă într-un pilot secvențial: N+1 produce multe
interogări, iar cache-ul ajută când citim aceeași carte. Pentru M2 trebuie să
vedem și **când ajută o soluție, cât costă și ce se întâmplă în alte condiții**.

Rezultatul comun va include comparația conexiunilor, concurență, volume mai
mari, scenarii cache variate, metrici de cod și măsurarea efortului pentru
aceeași funcționalitate nouă. Căutarea după autor intră în M2 deoarece este
anunțată până la acest milestone în prezentare.

Pentru partea de aplicație, M2 include și laboratorul web comparativ
realizat de Diana: alegi implementarea, execuți aceeași acțiune și vezi
rezultatul și costul ei. Acesta concretizează demonstrația M2. Benchmark-ul
și rulările pentru concluziile statistice rămân la Giulia.

## Cine implementează căutarea după autor

Funcția face parte din M2. Responsabilitățile pentru aplicația finală sunt:

| Persoană | Partea implementată |
|---|---|
| **Diana** | Comportamentul și verificările comune, implementarea în baseline și integrarea în interfața web |
| **Raluca** | Implementarea în variantele monolitice: N+1 și controlul JOIN |
| **Stefan** | Implementarea în Repository/Facade, funcțională cu toate cele trei mecanisme de conexiune |
| **Giulia** | Adaptarea Proxy-ului ca să ofere aceeași căutare și verificarea echivalenței |

Pentru măsurarea efortului, Raluca și Stefan implementează fiecare funcția în
monolitul JOIN și în Repository/Facade, în încercări independente. După comparație,
fiecare integrează partea care îi revine în aplicația finală. Detaliile sunt în
[comparația efortului](experiment-efort.md).

## Cum lucrăm în paralel

[Acordul de integrare](integrare-paralela.md) fixează de acum ID-urile
variantelor, operațiile, metricile și metodele de resetare/închidere. Diana
realizează registrul și UI-ul cu variantele M1 și implementări false în teste
pentru extensiile viitoare. Colegii livrează constructori compatibili; nu este
necesară reproiectarea interfeței când sunt gata componentele lor.

Diana poate dezvolta și căutarea după autor în baseline/UI pe un branch separat,
fără a introduce soluția în baza experimentului Ralucăi și al lui Stefan.
Integrarea în acea bază și verificarea finală cu toate implementările reale
au loc după încercările independente.

## Documentele de consultat

- [Verificarea implementării Dianei](verificare-diana-m2.md): funcționalități reale, teste și pași manuali.
- [Planul M2](etapa-2.md): activitățile și rezultatele pentru acest milestone.
- [Acordul de integrare pentru lucru în paralel](integrare-paralela.md): interfața stabilită și ce respectă fiecare.
- [Continuarea pentru M3](etapa-3.md): experimentele suplimentare, separate de M2.
- [Starea actuală și legătura cu PPTX](surse-si-stare.md): ce este deja făcut și ce mai lipsește.
- [Cum comparăm variantele](contracte-si-experimente.md): reguli comune pentru măsurători corecte.
- [Comparația efortului](experiment-efort.md): de ce adăugăm căutarea după autor și ce observăm.
- [Rezultatele finale și rularea proiectului](livrabile-si-reproducere.md).

Documentația este organizată pe responsabilități și rezultate pentru M2.
Implementările interne se aleg pe parcurs, respectând interfața de integrare
stabilită și comparațiile corecte.
