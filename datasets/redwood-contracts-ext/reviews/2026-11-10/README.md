# Manuelle Prüfung vom 2026-11-10

- Prüfende Person: Cyrill Ettlin
- Abschluss (UTC): 2026-11-10T14:39:14.827Z
- Datensatz: redwood-contracts-ext, Version 0.4.0
- Geprüfter Repository-Stand: `e44230a2b8748ebe537c60733242566aa4598dcf`
- Build: 281 Dokumente, 296 Fragen (Z1 38, Z2 150, Z3 42, W 9, F 29, K 28)

## Umfang und Ergebnis

Bestätigt sind alle 13 Geschäftsszenarien und die Vorlagen/Fragenlogik.
Für die neuen Vorlagenteile und Fragenmuster aus v0.4.0 wurden gezielt sieben Fragen geprüft:

| Frage | Geprüftes Muster |
|---|---|
| F-GPU-NFC-02, F-COL-PDX-01, F-CUS-CORV-01 | Klasse F: Dokumente einer anderen Entität derselben Domäne sind Darf-nicht (fachlich) |
| Z2-COL-FJH-10 | Nachfolgevertrag mit Überlappung: Vorgänger und Nachfolger sind Muss |
| Z1-COL-FJH-03 | Nachfolgevertrag: nur der Nachfolger ist Muss, Klausel 2.2 verweist auf den Vorgänger |
| K-CUS-CORV-01 | Paralleler Gegenstand: Order Forms des anderen Pools sind Darf-nicht (fachlich), Hinweis 1.2 |
| Z1-CUS-TESS-03 | Befristeter Wert: Rabatt läuft gemäss Klausel 1.4 ab |

Die zehn zufällig gezogenen Fragen der Stichprobe sind vollständig bestätigt.
Insgesamt enthält das Protokoll 17 bestätigte Fragen. Es sind keine offenen Befunde
dokumentiert. Dies ist keine Einzelprüfung aller 296 Fragen.

Die prüfende Person hat den Abschluss in der Prüfoberfläche bestätigt.
Das [Originalprotokoll](protocol.json) ist eine unveränderte Momentaufnahme inklusive
Zeitpunkten und Stichproben-IDs. Das laufende Protokoll bleibt separat erhalten.

## Zuordnung zum Build

- SHA-256 corpus.jsonl: `451ac736079bcd47c3cdb988a8145ba3c993be990e8b2170da5252babab10476`
- SHA-256 questions.jsonl: `8c8431a737f1d4c918829d9445af736264e5f5a1a53be4fc6a456ea927120a3f`

Die Hashes wurden beim Archivieren mit den tatsächlichen Build-Dateien verglichen.
Bei Änderungen am Build ist die Gültigkeit dieser Prüfung erneut zu beurteilen.
Die Prüfung vom [2026-11-07](../2026-11-07/README.md) gilt für v0.3.0.
