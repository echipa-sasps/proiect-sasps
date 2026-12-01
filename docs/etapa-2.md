# M2 — ce vrem să obținem

Avem deja aplicația, variantele principale și primele măsurători. Pentru M2
extindem studiul astfel încât să putem discuta performanța, resursele,
scalabilitatea și costul modificării codului. Activitățile de bază de mai jos
corespund planului din PPTX. Aprofundările suplimentare sunt separate în
[planul M3](etapa-3.md). Laboratorul web este inclus în planul M2 stabilit
în echipă și concretizează demonstrația anunțată în prezentare.

## Activitățile de bază pentru M2

| Temă | Ce facem concret, la nivel de proiect | Cine se ocupă |
|---|---|---|
| Măsurători mai solide | Repetăm comparațiile pe aceleași date și în același mediu; includem 50.000 de cărți și păstrăm rezultatele brute | Giulia pentru benchmark, rulări, sumar și grafice; Diana pentru date și verificări comune |
| Gestionarea conexiunilor | Comparăm deschiderea unei conexiuni la fiecare operație cu Singleton și Object Pool | Raluca pentru mecanisme; Stefan pentru integrare și evaluare concurentă |
| Concurență | Observăm timpii, operațiile reușite pe secundă și erorile la 1, 4 și 8 fire de execuție; verificăm și corectitudinea | Stefan pregătește scenariile și testele, cu Raluca; Giulia rulează benchmark-ul concurent |
| Cache în contexte diferite | Comparăm citiri repetate, citiri de cărți diferite și citiri amestecate cu împrumuturi/returnări | Giulia |
| Organizarea codului | Comparăm monolitul cu varianta pe straturi, cu SQL echivalent; colectăm complexitate și indice de mentenabilitate cu Radon | Stefan |
| Efortul unei extensii | Adăugăm aceeași căutare după autor și observăm timpul activ, modificările și regresiile | Raluca și Stefan; Diana stabilește comportamentul comun, Giulia centralizează rezultatele |
| Laborator web și reproducere | Selectăm implementarea din UI, executăm operații reale, afișăm timp/SQL și comparăm rezultate; controlăm/resetăm starea demonstrației și integrăm căutarea după autor | Diana; colegii furnizează implementările și metricile |

## Cum se leagă activitățile

Folosim [acordul de integrare](integrare-paralela.md), care fixează interfața
variantelor și a mecanismelor de conexiune. Raluca și Stefan implementează
componentele compatibile cu aceasta. Diana pregătește datele și
verificările comune, iar Giulia continuă benchmark-ul și rularea experimentelor
din M1, inclusiv salvarea rezultatelor și realizarea graficelor. Diana
construiește laboratorul web folosind variantele existente și, în teste,
implementări false pentru cele viitoare. Poate termina codul propriu de acum;
colegii furnizează apoi constructorii reali la aceeași interfață, iar integrarea
finală verifică compatibilitatea cu implementările și datele efective.

În rest, fiecare poate avansa pe partea sa: conexiuni, integrare și teste,
scenarii cache sau pregătirea măsurătorilor. Evaluarea finală se face după
integrarea variantelor și verificarea corectitudinii lor.

Pentru comparația efortului păstrăm o versiune comună stabilă înainte de
adăugarea căutării după autor. Diana poate dezvolta acum baseline-ul și UI-ul
pe un branch separat, fără ca soluția să intre în baza evaluatorilor sau să fie
consultată de ei. După măsurarea efortului integrăm extensia în baza comună;
costul interfeței rămâne separat de schimbarea măsurată în nucleu.

## Ce rămâne pentru M3

Variarea dimensiunii pool-ului, limitarea capacității cache-ului, compararea mai
multor proporții citiri/scrieri și studiul căutărilor cu puține/multe rezultate
sunt în [planul separat M3](etapa-3.md).

La M2 folosim o capacitate fixă declarată pentru pool și scenarii comune
stabilite pentru citiri și scrieri. Cache-ul rece/cald, invalidarea, concurența,
50.000 de cărți și căutarea după autor rămân în M2, conform prezentării.

## Când considerăm M2 complet

Avem variantele noi integrate și corecte, măsurători și grafice pentru temele
anunțate, metrici de cod, comparația efortului, căutare după autor în aplicație,
laboratorul web comparativ cu teste de integrare și instrucțiuni care permit
repetarea experimentelor. Pentru fiecare temă putem spune ce am comparat,
ce am observat și care sunt limitele concluziei.
