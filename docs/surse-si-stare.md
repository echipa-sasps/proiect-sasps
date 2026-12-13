# De unde pornim pentru M2

Planul folosește `main` / `M1` (`e8ff216`), etapa 1 integrată din `etapa1`,
documentația de pe `giulia` (`552da88`) și prezentarea
`Milestone1_ButacuDiana.pptx`. Asocierea persoanelor și direcțiile de lucru
păstrează contribuțiile prezentate la M1. Giulia continuă benchmark-ul și
rulările comune, alături de cache, sumarizare și grafice. Diana continuă
infrastructura de date, verificările comune și aplicația, apoi verifică
independent reproducerea experimentelor. Ca extindere a aplicației pentru M2,
planul include laboratorul web comparativ stabilit în echipă și realizat de Diana,
cu alegerea implementării și afișarea rezultatului și costului operațiilor.
Interfața a fost implementată ulterior în partea Dianei pentru M2; nu era
disponibilă în M1. API-urile prin care componentele se conectează sunt descrise
în [acordul pentru lucru în paralel](integrare-paralela.md).

Starea de mai jos descrie baza M1. Pentru codul adăugat ulterior de Diana,
vezi [implementarea și verificarea M2](verificare-diana-m2.md).
Pentru livrările ulterioare consultați
[provider-ele persoanei 2](verificare-raluca-m2.md) și
[integrarea, concurența și Radon ale persoanei 3](verificare-stefan-m2.md).

## Ce era realizat la M1

| Parte a proiectului | Starea actuală |
|---|---|
| Aplicație | Catalog funcțional: listare, căutare după titlu, detalii, împrumut și returnare; interfață web locală |
| Date și referință | Generator determinist SQLite și baseline simplu cu JOIN |
| Anti-pattern-uri | Monolit cu N+1 la listare și controlul său cu JOIN |
| Pattern-uri | Repository, Facade și Proxy cu cache pentru detaliile cărților |
| Corectitudine | 60 de teste existente, trecute la verificarea bazei M1 |
| Evaluare | 450 de probe pentru 5 variante, 3 volume și 3 scenarii, cu 10 repetări; sumar statistic disponibil |

Cele cinci variante existente sunt `baseline`, `antipattern`,
`antipattern_join`, `pattern` și `pattern_cache`. Toate folosesc momentan
conexiune per operație. Cache-ul este local instanței și nelimitat; modificările
făcute prin alte instanțe pot lăsa date vechi în el.

Pilotul M1 este secvențial, până la 10.000 de cărți. La M1 nu existau Singleton,
Object Pool, comparația cu 1/4/8 fire de execuție, metricile Radon sau
experimentul de căutare după autor. Extensia baseline/UI a Dianei este acum
implementată separat; evaluarea completă a echipei rămâne de realizat.

## Ce spun rezultatele M1

La 10.000 de cărți, în sumarul versionat, listarea N+1 are mediana de aproximativ
66,97 ms și 10.001 interogări, față de 5,97 ms și o interogare pentru monolitul
cu JOIN. Pentru 100 de citiri ale aceleiași cărți, Repository/Facade fără cache
are aproximativ 9,88 ms și 100 de interogări, iar varianta cu cache 0,10 ms și
o interogare. Acesta este un scenariu cu reutilizare foarte mare.

Sursa este `rezultate/etapa1-sumar.csv`, cu 10 probe per grup, în mediul
macOS / Python 3.12.13 / SQLite 3.53.1. Timpii sunt repere ale pilotului,
nu rezultate M2 și nici garanții pentru alte medii. Diferențele mici dintre
baseline și Repository/Facade nu demonstrează superioritatea unei organizări.

## Ce am anunțat pentru M2 în prezentare

- Consolidarea benchmark-ului și posibilitatea reproducerii măsurătorilor.
- Singleton și Object Pool, integrate în accesul la date.
- Evaluarea concurenței la 1, 4 și 8 fire de execuție.
- Scenarii suplimentare pentru cache și evaluarea costurilor sale.
- Extinderea la 50.000 de cărți, metrici statice și grafice.
- Aceeași căutare după autor, cu măsurarea timpului activ, modificărilor și regresiilor.
- O aplicație demonstrabilă și rezultate explicate până la M2.

Aceste activități apar în slide-urile despre ipoteze, metodologie și planificarea
până la M2. Documentația veche separa experimentul de efort într-o „etapă 3”;
aici este inclus în M2, pentru a respecta prezentarea.

Extensiile precum capacități diferite ale pool-ului sau limitarea cache-ului
sunt în [planul separat M3](etapa-3.md). Căutarea după autor și măsurarea
efortului rămân în M2, conform prezentării.
