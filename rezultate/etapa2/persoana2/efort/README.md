# Comparația modificărilor — căutare după autor

Au fost pregătite două copii izolate ale versiunii
`1a3234ce147fcc6900df7ca21613287d5a54e62e`, fără copierea implementării baseline.
Ordinea a fost monolit JOIN, apoi Repository/Facade. A doua copie nu conține
modificarea primei încercări. Același contract `AuthorSearchContract` a fost
folosit pentru acceptanță, cu verificare suplimentară de o interogare SQL.

Rezultatele descriu schimbarea codului și verificările funcționale.
Timpul activ de lucru nu a fost cronometrat; aceste date nu susțin
o comparație a productivității.

| Variantă | Fișiere aplicație | Linii adăugate aplicație | Fișiere teste | Linii adăugate teste | Acceptanță + regresii |
|---|---:|---:|---:|---:|---:|
| Monolit JOIN | 1 | 12 | 1 | 13 | 4 + 25 |
| Repository/Facade | 2 | 7 | 1 | 13 | 4 + 25 |

`changes.csv` conține numărătorile reale, separat pentru aplicație și teste.
Patch-urile `*-application.patch` și `*-tests.patch` păstrează schimbările;
`*-tests.txt` păstrează ieșirea verificărilor finale, 29/29 pentru fiecare copie.
Testele comune preexistente nu sunt numărate ca teste noi.

Primele rulări au arătat două lipsuri în pregătirea copiilor: importul baseline
din modulul testelor comune și lipsa modulului cache importat de `pattern`.
Pregătirea a fost corectată prin păstrarea numai a mixin-ului `CatalogContract`
și copierea modulului cache original. Nu s-au consultat/copiat implementările
baseline; aceste probleme de pregătire nu sunt regresii ale extensiei.

Pentru verificarea ulterioară a patch-urilor, într-o copie separată a versiunii
de bază, aplicați patch-ul aplicației și patch-ul testului pentru **o singură**
variantă cu `git apply <cale-patch>`, apoi rulați:

```bash
python -m unittest tests.test_extension_attempt tests.test_antipattern tests.test_patterns -v
```

Testul importă mixin-ul comun din `tests/test_author_search.py`, disponibil în
versiunea de bază. Nu aplicați patch-ul monolitului peste implementarea finală,
unde metoda există deja. Varianta Repository/Facade rămâne un artefact al
încercării; integrarea finală îi revine persoanei 3.

Timpii fictivi solicitați pentru schița prezentării sunt numai în
[exemplul etichetat separat](../../../../docs/exemplu-efort-persoana2.md),
nu în fișierele cu măsurători reale.
