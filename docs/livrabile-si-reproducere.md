# Ce trebuie să avem la finalul M2

Livrabilele sunt rezultatele efective ale muncii: aplicație, teste, măsurători,
grafice și explicații. Lista de mai jos arată cum se leagă de responsabilitățile
fiecărei persoane; nu presupune documente individuale de predare.

| Rezultat | Contribuția principală |
|---|---|
| Registru și adaptoare comune, laborator web, comparație timp/SQL, resetare și teste de integrare | Diana |
| Constructori și metrici compatibile cu acordul comun, verificați pe implementările reale | Raluca, Stefan și Giulia pe componentele lor |
| Date comune până la 50.000 de cărți și verificări funcționale de integrare | Diana, cu echipa |
| Benchmark extins și rulări comparative până la 50.000 de cărți, inclusiv 1/4/8 fire, cu date brute și condiții de rulare păstrate | Giulia |
| Variante per operație / Singleton / Object Pool și verificarea resurselor | Raluca |
| Integrarea conexiunilor, scenarii și teste de corectitudine pentru 1/4/8 fire de execuție | Stefan, cu Raluca; măsurătorile comune sunt rulate de Giulia |
| Scenarii cache variate, verificarea invalidării și comparația memorie/timp/SQL | Giulia |
| Metrici de complexitate, dimensiune și mentenabilitate, cu interpretare | Stefan |
| Tabele și grafice comparative generate din date | Giulia, pe baza măsurătorilor comune |
| Comparația efortului pentru căutarea după autor | Raluca și Stefan; Giulia centralizează, Diana asigură cerința comună |
| Căutare după autor disponibilă în toate variantele și în demo | Diana: baseline și UI; Raluca: monoliți; Stefan: Repository/Facade; Giulia: delegare în Proxy |
| Instrucțiuni de rulare verificate și prezentarea rezultatelor M2 | Diana, cu contribuția tuturor |

Păstrăm rezultatele M1 și salvăm separat rezultatele M2, de exemplu în
`rezultate/etapa2/`. Pentru fiecare serie de măsurători trebuie să știm ce
versiune a aplicației, ce date și ce condiții au fost folosite. Nu este necesar
să fixăm de acum toate comenzile instrumentelor noi; API-urile necesare
lucrului în paralel sunt însă fixate în [acordul comun](integrare-paralela.md).

Experimentele suplimentare privind capacitatea pool-ului/cache-ului și
variația tipurilor de cereri sunt separate în [planul M3](etapa-3.md).

Partea proprie a Dianei este implementată și are
[pași de verificare](verificare-diana-m2.md). Inventarul de mai sus rămâne lista
comună M2, inclusiv componente și rezultate încă așteptate de la colegi.

Provider-ele persoanei 2 și integrarea persoanei 3 sunt acum disponibile.
Pentru concurență pe serviciile reale și metricile Radon, folosiți
[comenzile persoanei 3](verificare-stefan-m2.md). Benchmark-ul comun al
persoanei 4 este acum implementat și rămâne separat de aceste probe de integrare;
vezi [comanda comună și analiza](verificare-giulia-m2.md).

## Când este gata partea Dianei

Diana poate finaliza de acum codul și testele registrului, adaptoarelor și UI-ului,
folosind variantele M1 și implementări false numai în teste pentru cele viitoare.
Baseline-ul și UI-ul cu autor se pot dezvolta separat de baza experimentului.

Integrarea finală verifică aceleași contracte cu implementările reale ale
colegilor, apoi cu rezultatele statistice reale. Un test cu înlocuitori nu
înseamnă că Singleton/Pool sau măsurătorile finale sunt deja realizate.

## Ce prezentăm despre fiecare comparație

Explicăm întrebarea, variantele comparate, rezultatul și variația probelor,
costurile și limitele. Fiecare persoană contribuie cu interpretarea părții sale;
Giulia centralizează analiza, iar Diana demonstrația comună. Laboratorul web
apelează efectiv variantele și arată metricile operațiilor; rezultatele live
sunt prezentate separat de seriile statistice ale benchmark-ului.

La verificarea finală, un coleg trebuie să poată porni aplicația, rula testele,
repeta un experiment mic și regenera tabelele/graficele din datele păstrate.
Dacă reproduce măsurători pe alt calculator, timpii pot varia.

## Cum se rulează ce există deja

Comenzile de mai jos sunt disponibile în proiectul M1. Din rădăcina repo-ului,
cu mediul virtual activ și dependențele instalate:

```bash
python -m pip install -r requirements.txt
python -m unittest discover -v
python -m web
```

Interfața se deschide la `http://127.0.0.1:5000`; oprirea se face cu `Ctrl+C`.
Verificarea inițială a bazei M1 a trecut cele 60 de teste existente. După
implementarea părții Dianei, suita are **92 de teste trecute**. Aceasta include
adaptoarele și UI-ul cu variantele reale M1 și teste pentru componentele
viitoare, nu evaluarea implementărilor colegilor încă indisponibile.

Pentru o rulare mică a comparațiilor existente, folosim o destinație nouă,
fără a suprascrie CSV-urile M1:

```bash
python -m benchmark.run --sizes 100 --repeats 2 --output rezultate/verificare-m2.csv
python -m benchmark.summarize rezultate/verificare-m2.csv --output rezultate/verificare-m2-sumar.csv
```

Acest exemplu execută doar scenariile deja disponibile, nu întreaga evaluare
planificată pentru M2. Instrucțiunile pentru conexiuni, concurență, metrici și
grafice vor fi completate cu comenzile reale pe măsură ce acestea sunt adăugate.
