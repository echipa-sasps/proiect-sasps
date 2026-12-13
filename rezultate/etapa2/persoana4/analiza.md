# Analiza comparativa M2

Date reale: 1080 probe secventiale si 720 probe concurente. Fiecare proba are o trecere separata de memorie.

Configuratia si hash-urile surselor sunt in `manifest.json` si JSON-urile fiecarei serii. CSV-urile pastreaza media, mediana, abaterea standard, min/max si numarul probelor.

## Comparatii la 50000 carti

| Varianta | Scenariu | Cache | Probe | Mediana ms | Media ms | SD ms | SQL | Hit-uri | Miss-uri |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| pattern | get_book_blended | none | 10 | 3.3894 | 3.4583 | 0.2146 | 32 | — | — |
| pattern_cache | get_book_blended | cold | 10 | 1.8626 | 1.8780 | 0.0754 | 17 | 15.0 | 17.0 |
| pattern_cache | get_book_blended | warm | 10 | 0.1782 | 0.1929 | 0.0517 | 0 | 32.0 | 0.0 |
| pattern | get_book_distinct | none | 10 | 3.4197 | 3.6638 | 0.7628 | 32 | — | — |
| pattern_cache | get_book_distinct | cold | 10 | 3.5020 | 3.6495 | 0.3809 | 32 | 0.0 | 32.0 |
| pattern_cache | get_book_distinct | warm | 10 | 0.1725 | 0.2098 | 0.0927 | 0 | 32.0 | 0.0 |
| pattern | get_book_repeated | none | 10 | 3.4184 | 3.5940 | 0.5365 | 32 | — | — |
| pattern_cache | get_book_repeated | cold | 10 | 0.3127 | 0.3958 | 0.2662 | 1 | 31.0 | 1.0 |
| pattern_cache | get_book_repeated | warm | 10 | 0.1705 | 0.1896 | 0.0398 | 0 | 32.0 | 0.0 |
| antipattern | list_books | none | 10 | 424.3644 | 420.7225 | 11.1377 | 50001 | — | — |
| antipattern_join | list_books | none | 10 | 108.3615 | 113.2189 | 12.5303 | 1 | — | — |
| baseline | list_books | none | 10 | 108.0998 | 108.2312 | 4.8093 | 1 | — | — |
| pattern | list_books | none | 10 | 106.1203 | 105.7678 | 4.3013 | 1 | — | — |
| pattern_cache | list_books | cold | 10 | 106.3674 | 107.4521 | 4.1630 | 1 | 0.0 | 0.0 |
| pattern | read_write | none | 10 | 180.5388 | 191.2933 | 32.0456 | 160 | — | — |
| pattern_cache | read_write | cold | 10 | 188.4180 | 194.5707 | 27.5462 | 129 | 31.0 | 65.0 |
| pattern_cache | read_write | warm | 10 | 175.6463 | 175.4234 | 33.4955 | 128 | 32.0 | 64.0 |
| antipattern | search_books | none | 10 | 8.7642 | 9.1148 | 0.7299 | 1 | — | — |
| antipattern_join | search_books | none | 10 | 9.1141 | 9.5454 | 1.5941 | 1 | — | — |
| baseline | search_books | none | 10 | 9.6317 | 9.7085 | 1.1586 | 1 | — | — |
| pattern | search_books | none | 10 | 8.9316 | 9.5013 | 1.5406 | 1 | — | — |
| pattern_cache | search_books | cold | 10 | 9.4245 | 9.9331 | 1.6178 | 1 | 0.0 | 0.0 |
| antipattern | search_by_author | none | 10 | 9.1851 | 9.2297 | 0.6864 | 1 | — | — |
| antipattern_join | search_by_author | none | 10 | 9.1681 | 10.1134 | 2.7849 | 1 | — | — |
| baseline | search_by_author | none | 10 | 9.2658 | 9.5684 | 0.9917 | 1 | — | — |
| pattern | search_by_author | none | 10 | 9.1077 | 9.4169 | 1.1947 | 1 | — | — |
| pattern_cache | search_by_author | cold | 10 | 9.4196 | 9.5364 | 1.0102 | 1 | 0.0 | 0.0 |

## Interpretare

- N+1 se evalueaza fata de monolitul JOIN, cu aceleasi date si conexiune per operatie. SQL-ul la listare creste cu numarul de carti in N+1; JOIN ramane o interogare.
- Monolitul JOIN si Repository/Facade separa costul organizarii de strategia SQL. Diferentele de timp mici nu demonstreaza superioritatea unei arhitecturi.
- La citirea repetata, cache-ul rece are un miss initial; cel cald evita citirile SQL. La ID-uri distincte, cache-ul rece are multe miss-uri si retine obiecte suplimentare. Incalzirea cache-ului cald este exclusa din timp si pastrata in memoria sesiunii.
- Imprumutul si returnarea invalideaza intrarea afectata. Citirile de dupa fiecare scriere sunt verificate fata de starea asteptata; reducerea SQL-ului nu garanteaza o reducere proportionala a timpului cand domina commit-urile SQLite.
- Cache-ul este nelimitat si local instantei. O scriere externa poate lasa date vechi; cautarea delegata vede baza curenta, iar clear_cache reface citirea detaliilor. Demonstratie efectuata: True.
- Memoria este Python/tracemalloc, nu RSS sau memoria totala SQLite. Retentia include obiectele sesiunii ramase dupa eliminarea rezultatului, nu doar cache-ul izolat.

## Concurenta la 50000 carti

| Varianta | Scenariu | Workeri | Probe | Mediana ms | Operatii reusite/s |
|---|---|---:|---:|---:|---:|
| pattern | read | 1 | 10 | 2.211709535913542 | 7234.47373260795 |
| pattern_singleton | read | 1 | 10 | 0.7376184803433716 | 21692.996693147623 |
| pattern_pool | read | 1 | 10 | 0.7107279961928725 | 22512.151377933125 |
| pattern | read_write | 1 | 10 | 117.09465447347611 | 683.2660481984112 |
| pattern_singleton | read_write | 1 | 10 | 107.31343302177265 | 745.4836395562843 |
| pattern_pool | read_write | 1 | 10 | 98.71038849814795 | 810.799459923024 |
| pattern | read | 4 | 10 | 7.636827533133328 | 2095.2479220660716 |
| pattern_singleton | read | 4 | 10 | 3.4428965009283274 | 4650.985611773327 |
| pattern_pool | read | 4 | 10 | 3.5640775167848915 | 4489.341115840232 |
| pattern | read_write | 4 | 10 | 123.21005351259373 | 649.394528776434 |
| pattern_singleton | read_write | 4 | 10 | 99.91801748401485 | 801.1570043593276 |
| pattern_pool | read_write | 4 | 10 | 127.69252952421084 | 627.3564547417552 |
| pattern | read | 8 | 10 | 12.585142481839284 | 1271.374992608345 |
| pattern_singleton | read | 8 | 10 | 6.517792004160583 | 2454.8261197091842 |
| pattern_pool | read | 8 | 10 | 7.392879517283291 | 2164.7806780647306 |
| pattern | read_write | 8 | 10 | 198.9303909940645 | 404.1810741362768 |
| pattern_singleton | read_write | 8 | 10 | 111.35384647059254 | 718.5533924538195 |
| pattern_pool | read_write | 8 | 10 | 138.46492901211604 | 579.9863932752867 |

SQLite permite un singur scriitor simultan; reutilizarea conexiunilor reduce deschiderile, dar adauga sincronizare si resurse persistente. Pool-ul nu garanteaza accelerare pentru operatii mici. Separa citirile de scrieri si compara acelasi numar de cicluri; un ciclu read_write contine cinci apeluri de catalog.

## Organizare si efort

Raportul `mentenabilitate.csv` include metodele mostenite ale monolitului JOIN si infrastructura conexiunilor pe straturi. MI este recalculat pentru sursele combinate. Responsabilitatile suplimentare ale infrastructurii trebuie considerate la interpretare.

| Persoana | Varianta | Ordine | Fisiere aplicatie | Linii adaugate aplicatie | Fisiere teste | Linii teste | Minute active |
|---|---|---:|---:|---:|---:|---:|---:|
| persoana2 | monolit | 1 | 1 | 12 | 1 | 13 | nemasurat |
| persoana2 | repository-facade | 2 | 2 | 7 | 1 | 13 | nemasurat |
| persoana3 | repository-facade | 1 | 2 | 7 | 1 | 12 | nemasurat |
| persoana3 | monolit | 2 | 1 | 11 | 1 | 12 | nemasurat |

Comparatia extensiei verifica aceeasi cautare dupa autor; numaratorile exclud integrarea conexiunilor si UI-ul. Timpii activi lipsesc din surse si raman nemasurati; nu se poate deduce productivitatea sau independenta incercarilor din aceste date.

## Grafice si reproducere

[Grafice PNG/SVG](grafice/) — mediana si min/max pentru timp, SQL, memorie, debit si Radon. Fiecare curba pastreaza conditiile seriei; rezultatele M1 nu sunt reunite cu M2.