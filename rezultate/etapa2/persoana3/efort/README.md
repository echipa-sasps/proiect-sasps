# Comparația extensiei — persoana 3

Sunt păstrate schimbările pentru aceeași cerință, în ordinea
**Repository/Facade, apoi monolit JOIN**, pe două copii separate ale bazei
`1a3234ce147fcc6900df7ca21613287d5a54e62e`, fără extensia după autor în aceste
componente. Nu sunt incluse modificările M2 pentru conexiuni sau UI.

| Variantă | Fișiere aplicație | Linii adăugate aplicație | Fișiere teste | Linii adăugate teste | Acceptanță + regresii |
|---|---:|---:|---:|---:|---:|
| Repository/Facade | 2 | 7 | 1 | 12 | 4 + 25 |
| Monolit JOIN | 1 | 11 | 1 | 12 | 4 + 25 |

`changes.csv` conține numărătorile reale. Patch-urile separă aplicația de teste;
ambele copii au trecut aceleași 4 verificări de acceptanță și 25 de regresie.
Pentru verificare, într-o copie separată a bazei aplicați numai perechea de
patch-uri a unei variante, apoi rulați:

```bash
python -m unittest tests.test_extension_attempt tests.test_patterns tests.test_antipattern -v
```

În Repository se reutilizează `_read`, Facade deleagă operația și protocolul
expune metoda. Monolitul adaugă un singur loc public, dar repetă SQL-ul și
maparea rezultatului. Ambele păstrează căutarea literală ASCII și o interogare.

Aceste artefacte compară schimbarea codului. Câmpul `active_minutes` este gol:
timpul activ de lucru nu a fost cronometrat. Ordinea consemnată nu demonstrează
independența unui experiment cu două persoane; pentru compararea timpului de
lucru trebuie urmat [protocolul comun](../../../../docs/experiment-efort.md).
Soluțiile aceleiași extensii sunt deja cunoscute în proiect, deci această
reconstrucție nu poate măsura un efect independent al ordinii de implementare.
