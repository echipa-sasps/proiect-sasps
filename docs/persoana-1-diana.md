# Diana — laborator web comparativ și integrarea aplicației pentru M2

**Rolul tău principal:** să construiești o interfață prin care putem folosi și
compara implementările proiectului, cu operații reale și rezultate observabile.
Continui astfel aplicația din M1 cu o componentă concretă de integrare și cod.
Giulia păstrează benchmark-ul, rulările experimentale și analiza statistică.

## Starea implementării

Codul descris mai jos este implementat pentru variantele reale existente, cu
teste pentru componentele viitoare. [Ghidul de verificare](verificare-diana-m2.md)
precizează pașii și rezultatele așteptate. Integrarea finală cu implementările
colegilor și datele lor experimentale rămâne necesară.

## Punctul de plecare M1

Catalogul web funcționează, dar folosește o singură implementare, aleasă la
pornire. Există posibilitatea de a furniza o implementare alternativă; încă
nu există alegerea variantei din interfață sau afișarea costului operațiilor.
Generatorul existent poate fi folosit pentru seturile comune de date, inclusiv
pentru volumul de 50.000 de cărți.

Laboratorul web este inclus în planul M2 stabilit în echipă. Susține
demonstrația promisă în PPTX; forma comparativă a interfeței este extinderea
convenită pentru acest proiect.

## Responsabilitățile implementate pentru M2

**1. Alegerea implementării din interfață.** Utilizatorul poate selecta
baseline, monolit N+1, monolit JOIN, Repository/Facade sau Proxy cu cache, apoi
folosește aceleași acțiuni: listare, căutare, detalii, împrumut și returnare.
Alegerea trebuie să schimbe efectiv implementarea apelată în backend.
Pregătești de acum în registru și cele două variante viitoare,
`pattern_singleton` și `pattern_pool`, cu interfața din
[acordul de integrare](integrare-paralela.md). Testele pot folosi implementări
false; UI-ul real le arată indisponibile până când există constructorii colegilor.

**2. O pagină de demonstrație comparativă.** Oferi acțiuni precum „Compară
listarea” și „Citește aceeași carte de 100 de ori”. Pentru aceeași cerere,
afișezi pe variante rezultatul, numărul de interogări SQL și durata operației
măsurată în backend. Pentru Proxy afișezi hit-urile și miss-urile cache-ului,
folosind metricile oferite de Giulia. Compari și rezultatele funcționale, ca să
se vadă că viteza nu este obținută prin schimbarea comportamentului.

**3. Controlul stării demonstrației.** Păstrezi medii demonstrative separate
pentru variante, pornite din aceleași date. Un împrumut într-o variantă nu
trebuie să strice condițiile comparației următoare sau să lase alte cache-uri
cu date vechi. Oferi resetarea demonstrației și golirea explicită a cache-ului;
între acțiuni, cache-ul poate fi păstrat pentru a demonstra reutilizarea.
La resetare eliberezi și resursele reutilizabile înainte de refacerea mediului.

**4. Căutarea după autor în baseline și în interfața web.** Stabilești cerința
și verificările comune înaintea experimentului de efort. Poți implementa și
testa de acum funcția în baseline și în UI pe un branch separat; pentru
celelalte variante testezi cu aceeași metodă `search_by_author(name)`. Soluția
ta nu intră în baza evaluatorilor și nu este consultată de ei înainte de
terminarea încercărilor. După experiment o integrezi în baza comună. Păstrezi
filtrarea, paginarea și operațiile de împrumut/returnare funcționale.

**5. Teste de integrare pentru interfața comparativă.** Verifici că alegerea
variantei schimbă apelurile reale, acțiunile întorc rezultate corecte, măsurile
aparțin operației executate, iar resetarea reface aceeași stare inițială.
Schimbarea variantei nu trebuie să schimbe alegerea altui utilizator al
interfeței. Testele verifică și cazurile de eroare, nu o anumită valoare a timpului.

**6. Integrare, date și reproducere.** Asiguri seturile comune de date și
verificările funcționale pentru evaluarea colegilor, actualizezi instrucțiunile
și repeți independent un experiment mic rulat de Giulia. Pregătești demo-ul
comun și prezinți rezultatele statistice ale Giuliei alături de demonstrația live.

## Cum ar arăta o demonstrație

Alegi monolitul N+1 și listezi cărțile; observi rezultatul și SQL-ul executat.
Compari cu monolitul JOIN, pe aceleași date. Alegi Proxy și repeți citirea
aceleiași cărți, apoi o împrumuți și verifici că disponibilitatea se actualizează.
Resetezi datele înainte de a relua comparația.

Duratele live arată comportamentul unei demonstrații. Concluziile statistice
rămân bazate pe benchmark-ul reproductibil al Giuliei. Măsurarea din backend
se referă la operația catalogului, separat de randarea paginii și redirectări.

## Ce trebuie să ai gata la M2

- Selectarea variantei și acțiuni conectate la implementările reale.
- O demonstrație comparativă pentru listare și citiri repetate, cu timp și SQL.
- Stări demonstrative controlate, resetare și controlul cache-ului.
- Căutare după autor în baseline și în UI, plus teste de integrare.
- Instrucțiuni și o demonstrație care leagă aplicația de rezultatele studiului.

## Acordul care îți permite să lucrezi de acum

Realizezi registrul/adaptoarele și sesiunile conform
[acordului de integrare](integrare-paralela.md): `list_variants()`,
`open_variant(...)`, `metrics()`, `reset_metrics()`, `clear_cache()` și `close()`.
Te bazezi pe aceste puncte fixe, fără acces din pagini la detaliile interne
ale Repository-ului, Proxy-ului sau provider-elor.

Poți termina codul și testele proprii cu variantele reale M1 și înlocuitori
folosiți numai în teste. La final se conectează constructorii colegilor și se
rulează aceleași verificări cu implementările reale. Această ultimă verificare
și rezultatele statistice M2 necesită componentele și rulările efective.

## Cu cine colaborezi

Raluca și Stefan îți furnizează implementările și modul lor de utilizare;
Giulia furnizează scenariile și semnificația metricilor, rezultatele benchmark-ului
și comportamentul cache-ului, în forma convenită. Tu construiești integrarea
web și verifici că
acțiunile și măsurile afișate corespund codului executat.

Pentru aprofundările experimentale de după M2, vezi [planul M3](etapa-3.md).
