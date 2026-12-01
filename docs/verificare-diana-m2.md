# Diana M2 — ce este implementat și cum verifici

Codul propriu al Dianei este implementat pe `diana-etapa2`, fără commit/push.
Mecanismele și extensiile colegilor rămân separate. Documentele de planificare
arată sarcinile echipei; această pagină descrie ce funcționează acum.

## Ce este gata

- Registru cu șapte ID-uri: cinci implementări reale existente și două viitoare,
  încă indisponibile. Detectează constructorii noi fără schimbarea paginilor.
- Adaptoare cu metrici, resetarea contoarelor, golirea cache-ului și închidere.
- Laborator web cu selectarea variantei și listare, căutare, detalii,
  împrumut/returnare și loturi de 100 de citiri.
- Comparații pe baze inițial identice, verificarea rezultatelor și afișarea
  timpului și SQL-ului numai pentru operația măsurată.
- Copii independente pe browser/variantă, resetare pe date demonstrative sau
  volume sintetice până la 50.000, cu eliberarea resurselor înainte de refacere.
- Căutare după autor în baseline și în interfață; contractul extensiei este
  separat de contractul M1 și are teste reutilizabile de acceptanță.
- Pagina rezultatelor statistice: date M1 reale și suport pentru sumarizările
  M2 când sunt disponibile, fără amestecarea configurațiilor.
- Teste cu implementări reale și înlocuitori folosiți numai în teste pentru
  integrarea componentelor viitoare și detectarea rezultatelor greșite.

## Pornire și teste automate

Verificări efectuate la implementare: **92 de teste trecute**, verificare HTTP
locală a celor trei pagini și a unei comparații cu formular/redirect, plus
comparație de echivalență la **50.000 de cărți** pentru toate cele cinci variante
existente (50.001 SQL pentru N+1, 1 SQL pentru fiecare dintre celelalte).
Verificarea automată a paginilor a fost HTTP/Flask, fără browser vizual automat.

Cu mediul virtual activ și Flask instalat:

```bash
python -m unittest discover -v
python -m web --port 5001
```

Deschide `http://127.0.0.1:5001`. Dacă portul este ocupat, folosește altul.
Pe WSL poți folosi direct `.venv/bin/python` în loc de `python` dacă nu ai
activat mediul. Instalarea și comenzile pentru Windows sunt în [README](../README.md).

## Verificare manuală în Laborator

Valorile de mai jos presupun resetarea la 100 de cărți și un ID existent.
Cardul „Ultima operație” măsoară numai apelul/lotul respectiv; contoarele din
stânga sunt cumulative. Formularele păstrează operația, ID-ul, textul căutării
și opțiunea de preîncălzire după executare sau resetarea contoarelor.

1. Deschide **Laborator** și alege **100 de cărți sintetice**, apoi
   **Resetează demonstrația**. Toate cărțile sintetice pornesc disponibile.
2. Apasă **Compară listarea**. Așteptat: 100 de rezultate pentru fiecare variantă,
   **101 SQL pentru N+1**, **1 SQL pentru fiecare dintre celelalte patru**,
   iar echivalența este **Identic**. Duratele pot varia.
3. Apasă **Compară 100 de citiri**, ID 1, fără preîncălzire. Așteptat:
   **100 SQL fără cache**, **1 SQL cu Proxy**, **99 hit-uri / 1 miss** pentru Proxy.
4. Bifează preîncălzirea și repetă. Așteptat: Proxy are **0 SQL în lot**,
   **100 hit-uri / 0 miss-uri**; citirea de încălzire este exclusă din lot.
5. Alege **Repository + Proxy cache** și apasă **Folosește varianta**.
   Comparațiile anterioare au folosit alte copii și nu încălzesc cache-ul
   interactiv. Dacă ai făcut deja citiri interactive, golește cache-ul înainte.
   Execută **Detalii carte**, ID 1, de două ori. Primul apel are 1 SQL și un miss,
   al doilea 0 SQL și un hit. Contoarele din stânga sunt cumulative, cardul
   „Ultima operație” arată diferența numai pentru acel apel.
6. Apasă **Resetează contoarele** și citește iar ID 1: cache-ul a rămas, deci
   0 SQL și un hit. Apasă **Golește cache-ul** și repetă: apare din nou un miss
   și 1 SQL. Golirea nu resetează contoarele.
7. Execută **Împrumut** pentru ID 1, apoi **Detalii carte**: apare indisponibilă.
   Un al doilea împrumut este raportat ca `CatalogError`, fără succes fictiv.
   Execută **Returnare**, apoi citește: disponibilitatea este actualizată.
8. Schimbă pe **Baseline**: aceeași carte este încă disponibilă în copia
   baseline-ului. Revino la Proxy: păstrează starea propriei copii.
   Resetarea demonstrației reface toate copiile și golește cache-urile.
9. Deschide laboratorul în mod incognito/alt browser. Alegerea variantei și
   împrumuturile sunt independente. Două taburi ale aceluiași browser folosesc
   aceeași sesiune, deci pentru izolare folosește browsere/profiluri distincte.
10. Verifică **Singleton** și **Object Pool**: sunt afișate ca „în pregătire” și
    nu pot fi selectate până când constructorii colegilor există.

Resetarea cu **50.000 de cărți sintetice** verifică și volumul mare. Tabelele
arată cel mult 12 rezultate ca mostră; numărul raportat se referă la toate.
Comparațiile se execută secvențial și nu reprezintă evaluarea concurenței.

## Verificarea căutării după autor

- În **Catalog**, selectează **Autor** și caută `verne`: pe datele demonstrative
  apar cele trei cărți ale lui Jules Verne. Filtrele și paginarea păstrează câmpul.
- În **Laborator**, pe date sintetice și varianta **Baseline**, alege căutarea
  după autor și introdu `Autor 0001`. Rezultatele sunt ordonate și reflectă
  disponibilitatea după împrumut/returnare.
- Căutarea literală, `%`, `_`, intrările asemănătoare SQL-ului, șirul gol și
  prospețimea datelor sunt verificate automat în `tests/test_author_search.py`.
- Pentru celelalte variante, căutarea după autor este indisponibilă până la
  implementarea colegilor. Nu este emulată prin filtrarea unei listări.

## Rezultatele arhivate

Deschide **Rezultate**: sumarul M1 are 45 de grupuri. Condițiile lipsă în acest
format vechi sunt afișate ca „neprecizat”. Aplicația nu produce rezultate M2
fictive. Giulia poate adăuga sumarizările reale `*sumar*.csv` în
`rezultate/etapa2/`, cu formatul din [acord](integrare-paralela.md); acestea apar
la următoarea accesare. Nu este necesară modificarea UI-ului.

## Date și resurse

Catalogul normal folosește baza-sursă; laboratorul are o fotografie a acesteia
luată la pornirea aplicației. Schimbările din laborator nu modifică sursa sau
CSV-urile. Resetarea la „datele-sursă” revine la fotografia inițială; dacă vrei
altă sursă, repornește aplicația cu `--database`.

Sesiunile laboratorului expiră după 30 de minute de inactivitate. La cel mult
16 browsere active, cea mai veche sesiune poate fi eliberată. Copiile temporare
se șterg la oprire; închide cu `Ctrl+C`. Nu închidem resursele după fiecare
request, deoarece asta ar elimina reutilizarea cache-ului/conexiunilor.

## Ce mai trebuie conectat de la colegi

Raluca livrează provider-ele, Stefan constructorii Singleton/Pool și căutarea
în Repository/Facade, iar Giulia expunerea publică a cache-ului, delegarea
căutării și rezultatele statistice. Codul pentru aceste componente nu a fost
implementat în locul lor. Testele verifică deja cum sunt conectate la UI prin
interfața convenită; verificarea finală cu implementările reale rămâne necesară.

Baza experimentului de efort trebuie păstrată fără soluția autor baseline/UI
a Dianei. Colegii primesc cerința și mixin-ul `AuthorSearchContract`, dar nu
consultă implementarea înainte de încercările lor independente. Nu se folosește
acest working tree complet ca bază a unui experiment „înainte de extensie”.
