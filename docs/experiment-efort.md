# De ce și cum comparăm efortul de extindere

În PPTX am anunțat că vom evalua și dacă separarea responsabilităților ajută
la modificarea aplicației. Timpii de execuție și metricile Radon nu răspund
singuri la această întrebare. De aceea, pentru M2 adăugăm **aceeași căutare
după autor** în variantele comparate și observăm ce efort presupune.

## Ce funcționalitate adăugăm

Utilizatorul poate căuta cărți după o parte din numele autorului, cu aceleași
reguli de căutare literală și ignorare a cazului ASCII ca la titlu. Rezultatele
sunt ordonate după ID și arată disponibilitatea actuală. O căutare goală
întoarce toate cărțile, iar una fără potriviri o listă goală.

Comparația principală este între **monolitul cu JOIN** și **Repository + Facade**.
Ambele folosesc aceeași strategie SQL, astfel încât diferențele să reflecte
mai ales organizarea codului. Nu adăugăm în același timp indexuri sau alte
optimizări care ar schimba scopul experimentului.

## Cine implementează funcția pentru comparația efortului

| Persoană | Contribuție |
|---|---|
| Diana | Clarifică cerința și verificările comune; poate dezvolta baseline/UI separat de baza evaluatorilor și le integrează în baza comună după măsurare |
| Raluca | Adaugă funcția în monolit JOIN, apoi în Repository/Facade, în încercări separate; notează efortul și dificultățile |
| Stefan | Face aceeași comparație în ordinea inversă: Repository/Facade, apoi monolit JOIN |
| Giulia | Verifică rezultatele și centralizează comparația; adaptează Proxy-ul după încheierea măsurării |

Păstrăm o versiune comună stabilă înaintea schimbării și pornim fiecare
încercare din ea. Raluca și Stefan lucrează independent și nu copiază soluția
celuilalt. Ordinea inversată reduce influența învățării, fără să elimine
familiaritatea fiecăruia cu propriul cod.

Diana poate implementa și testa baseline-ul și UI-ul în avans, pe un branch
separat. Soluția ei nu intră în versiunea inițială a celor patru încercări și
nu este consultată de Raluca/Stefan înainte de încheierea lor. Astfel, dezvoltarea
interfeței nu trebuie să aștepte experimentul, iar comparația pornește tot din
aceeași bază fără funcționalitatea deja implementată.

## Ce notăm în timpul lucrului

Pentru fiecare încercare păstrăm o notă scurtă: cine a lucrat, pe ce variantă,
în ce ordine, timpul activ pentru înțelegere/implementare/testare, dificultățile
și erorile întâlnite. Pauzele nu intră în timpul activ. Menționăm și instrumentele
de asistență utilizate, pentru a putea interpreta diferențele.

La final păstrăm diferența de cod înainte/după și numărăm fișierele și liniile
modificate, separat pentru aplicație și teste. Verificăm aceeași funcționalitate
și testele existente. Aceste date pot fi reunite într-un tabel simplu; nu este
necesar un formular separat de predare.

## Cine integrează funcția în aplicația finală

Încercările independente sunt folosite pentru măsurarea efortului. După
compararea lor, păstrăm o implementare finală per variantă, cu responsabili clari:

| Parte a aplicației | Responsabil |
|---|---|
| Baseline și interfață web | Diana |
| Monolit N+1 și monolit JOIN | Raluca |
| Repository + Facade, cu toate mecanismele de conexiune | Stefan |
| Proxy: expunerea și delegarea căutării către Repository | Giulia |

Diana stabilește și comportamentul comun și verificările funcției, iar Giulia
verifică echivalența variantelor. Proxy-ul nu dublează SQL-ul căutării și nu
introduce un cache nou pentru rezultate.

Interfața web poate fi dezvoltată și testată în avans conform
[acordului de integrare](integrare-paralela.md); soluția este integrată în baza
comună după măsurarea schimbării în nucleu. Costul ei rămâne separat de efortul
comparat. Funcția și experimentul de efort sunt
livrabile **M2**, nu sunt amânate în M3.

La M2 trebuie să avem funcția utilizabilă și comparația timpilor, modificărilor
și regresiilor. Interpretăm rezultatele împreună cu metricile de cod: mai puține
linii nu înseamnă automat mai puțin efort. Este un studiu local, cu două persoane
și o extensie, nu o măsurare generală a productivității echipei.
