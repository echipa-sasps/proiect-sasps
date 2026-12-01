# Cum comparăm variantele pentru M2

Scopul este să putem explica de unde vine o diferență: SQL, organizarea
codului, cache sau gestionarea conexiunilor. Aceste reguli susțin
[responsabilitățile fiecăruia](README.md). API-ul comun este fixat în
[acordul de integrare pentru lucru în paralel](integrare-paralela.md);
organizarea internă rămâne la alegerea responsabilului componentei.

## Comparațiile pe care le păstrăm distincte

| Întrebare | Ce comparăm | Ce păstrăm la fel |
|---|---|---|
| Cât costă N+1? | Monolit N+1 și același monolit cu JOIN | Datele, funcționalitatea și gestionarea conexiunilor |
| Cât costă separarea pe straturi? | Baseline / monolit JOIN și Repository + Facade | SQL echivalent, fără cache, aceeași gestionare a conexiunilor |
| Când ajută cache-ul? | Același serviciu fără și cu Proxy | Datele, ordinea operațiilor și gestionarea conexiunilor |
| Cum influențează conexiunile concurența? | Per operație, Singleton și Object Pool | Repository-ul, SQL-ul și scenariul; cache dezactivat |
| Cât de ușor se extinde soluția? | Aceeași căutare după autor în monolit JOIN și Repository/Facade | Cerința, versiunea inițială și verificările de corectitudine |

Lipsa cache-ului nu este în sine un anti-pattern. Nici folosirea unui JOIN
bun nu demonstrează avantajul Repository; controlul monolitic cu JOIN există
tocmai pentru separarea acestor efecte.

## Demonstrația comparativă în interfață

Laboratorul web pregătit de Diana folosește aceleași implementări ca studiul.
Pentru comparațiile live păstrăm date demonstrative identice și independente
pe variante, cu posibilitate de resetare. Înainte de o comparație de
echivalență refacem aceeași stare inițială; starea cache-ului, rece sau cald,
este precizată separat. Alegerea variantei este proprie utilizatorului, iar
resursele și cache-ul au un ciclu de viață controlat.

Timpul și diferența de interogări SQL se referă la operația catalogului,
separat de randarea paginii, alte request-uri sau redirectări. În comparațiile
pentru N+1 și cache folosim aceleași controale ca în tabelul de mai sus.
Demonstrația permite observarea mecanismului; măsurătorile statistice și
concurența la 1/4/8 fire rămân în benchmark-ul Giuliei.

## Volume și tipuri de utilizare

Păstrăm volumele de 100, 1.000 și 10.000 de cărți și adăugăm 50.000. Folosim
10 repetări pentru măsurătorile comparabile și raportăm variația lor.

Pentru cache includem citiri ale aceleiași cărți, cărți diferite, un amestec de
citiri și operații cu împrumut/returnare. Separăm cache-ul gol la început de
cel care conține deja date. Variantele primesc aceeași secvență de cereri.

Pentru conexiuni folosim 1, 4 și 8 fire de execuție și separăm citirile de
scenariile cu scrieri. Capacitatea pool-ului rămâne fixă în comparația principală
și este precizată în rezultate. Variarea ei este prevăzută în [M3](etapa-3.md).

Testul în care două operații încearcă să împrumute aceeași carte verifică
corectitudinea. Îl distingem de loturile cu operații valide pe cărți diferite,
folosite pentru a măsura performanța fără conflicte de disponibilitate intenționate.

## Ce măsurăm

| Dimensiune | Informațiile urmărite |
|---|---|
| Performanță | Timpul întregii operații sau al lotului, cu unitatea precizată |
| Acces la date | Numărul interogărilor SQL pentru aceeași operație/lot |
| Memorie | Alocările Python; la cache și memoria păstrată pentru reutilizare |
| Concurență | Operații reușite pe secundă, număr de succese și erori |
| Cache | Citiri servite din cache, citiri din bază și invalidări |
| Mentenabilitate | Complexitate, dimensiunea codului și indice de mentenabilitate |
| Extensibilitate | Timp activ, amploarea schimbării și regresii pentru aceeași cerință |

## Reguli pentru rezultate interpretabile

- Variantele au aceleași date inițiale, reguli și operații; rezultatele lor
  funcționale sunt verificate înainte de compararea vitezei.
- Rulările comparate folosesc același calculator și aceeași configurație.
  Păstrăm versiunea codului, versiunile Python/SQLite și setările relevante.
- Generarea datelor, pregătirea și încălzirea sunt separate de operațiile
  cronometrate. La conexiuni precizăm și costul pregătirii resurselor reutilizabile.
- Alternăm ordinea variantelor și folosim secvențe reproductibile, pentru a
  reduce influența ordinii și a unor cereri diferite între variante.
- Măsurăm timpul separat de instrumentarea memoriei. Memoria Python nu este
  prezentată drept memoria totală a procesului sau a SQLite.
- Păstrăm probele brute și raportăm media, mediana, abaterea standard și min/max.
  Nu reunim date din volume, medii, politici sau stări cache diferite.
- Numărăm și erorile. Un lot cu operații eșuate nu este echivalent cu unul în
  care toate au reușit, chiar dacă se termină mai repede.
- Pentru cod comparăm aceleași responsabilități, inclusiv codul moștenit;
  separăm aplicația propriu-zisă de teste și instrumentele de măsurare.

Rezultatele pot arăta și lipsa unui avantaj. În special, sincronizarea,
invalidarea și limitele SQLite pot reduce beneficiile așteptate. Concluziile
vor descrie condițiile observate, fără un clasament universal al pattern-urilor.
