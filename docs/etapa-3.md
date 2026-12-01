# M3 — aprofundarea comparațiilor

Acest plan separă completările suplimentare de activitățile promise pentru
M2. Pornim de la variantele integrate și rezultatele M2 și alegem configurațiile
concrete în funcție de ce observăm acolo. Direcțiile de mai jos sunt o continuare
propusă a studiului, nu cerințe oficiale M3 deduse din prezentarea M1.

## Ce aprofundăm

| Activitate | Ce vrem să aflăm | Responsabilități |
|---|---|---|
| Comparăm mai multe dimensiuni ale pool-ului | Dacă avantajul reutilizării depinde de capacitate și cum se schimbă așteptarea/blocajele | Raluca pregătește configurațiile; Stefan verifică scenariile concurente și interpretează; Giulia rulează comparațiile |
| Limităm capacitatea cache-ului | Ce compromis apare între memoria ocupată și citirile din bază evitate | Giulia pregătește variantele, măsoară și analizează |
| Variem proporția dintre citiri și scrieri | Când invalidările reduc avantajul cache-ului și când scrierile limitează concurența | Giulia pentru cache și rulări; Stefan pentru scenariile concurente; Raluca pentru interpretarea conexiunilor |
| Comparăm căutări care întorc puține și multe rezultate | Cât din timp provine din accesul la date și cât din construirea rezultatului | Diana pregătește datele, cererile și verificările; Giulia rulează măsurătorile și produce graficele |

## Ce face fiecare pentru continuare

- **Diana:** pregătește datele și cazurile de căutare cu rezultate de dimensiuni
  diferite, verifică rezultatele și actualizează demonstrația și instrucțiunile
  cu experimentele efectiv realizate.
- **Raluca:** studiază configurarea pool-ului și costurile gestionării conexiunilor
  când capacitatea și tipul de utilizare se schimbă.
- **Stefan:** pregătește și verifică scenariile concurente extinse și explică
  efectul numărului de conexiuni și al frecvenței scrierilor.
- **Giulia:** continuă rularea comună, evaluează capacitatea cache-ului și
  centralizează rezultatele și graficele experimentelor extinse.

## Cum păstrăm comparațiile relevante

Schimbăm câte un factor: de exemplu capacitatea pool-ului la același număr de
fire, apoi proporția scrierilor la aceeași capacitate. Păstrăm datele, regulile
și verificările comune din M2 și salvăm rezultatele M3 separat. Nu este necesar
să adăugăm pattern-uri noi doar pentru a mări numărul lor.

## Rezultatul urmărit

La final avem tabele și grafice suplimentare care arată cât de sensibile sunt
concluziile M2 la configurație și tipul cererilor. Putem explica mai precis
când o soluție ajută, unde beneficiul scade și care este costul de resurse.

## Ce rămâne deja de făcut în M2

Singleton/Pool funcționale, concurență la 1/4/8 fire, 50.000 de cărți,
cache rece/cald și invalidare, metrici statice, **căutare după autor și
măsurarea efortului**, laboratorul web comparativ al Dianei, graficele de bază
și reproducerea aplicației.
M3 aprofundează rezultatele acestora; nu mută aici funcționalitățile promise M2.
