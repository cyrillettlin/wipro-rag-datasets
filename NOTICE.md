# Herkunft und Lizenzen

## Eigene Inhalte

`datasets/redwood-contracts-ext/` (Spezifikationen, Generator, erzeugte Daten) und alle READMEs:
MIT, Copyright (c) 2026 Cyrill Ettlin, Bruno Ricardo Milagre, siehe [LICENSE](LICENSE).
Spezifikationen, Skripte und Prüfoberfläche wurden mit Unterstützung eines Sprachmodells (Claude)
geschrieben. Die Dokumente selbst werden deterministisch aus Vorlagen erzeugt; kein Dokumenttext
stammt direkt aus einem Sprachmodell. Beim Relationsgold (v0.6.0) hat ein KI-Agent die
36 neuen Dokumente einzeln geprüft und die vier positiven Altdokumente in
`specs/relations/legacy-coverage.json` am Text annotiert (Status `agent_reviewed`); eine
menschliche Prüfung ist nicht vorgesehen
(siehe [specs/relations/README.md](datasets/redwood-contracts-ext/specs/relations/README.md)).

Die Prüfoberfläche lädt die Schriften Public Sans und Azeret Mono zur Laufzeit von Google Fonts
(SIL Open Font License 1.1); sie sind nicht Teil des Repositorys.

## EnterpriseRAG-Bench

- Quelle: https://huggingface.co/datasets/onyx-dot-app/EnterpriseRAG-Bench,
  Code: https://github.com/onyx-dot-app/EnterpriseRAG-Bench, Paper: https://arxiv.org/abs/2605.05253
- Lizenz: MIT, Copyright (c) 2026 DanswerAI, Inc. (Repository-LICENSE, geprüft am 2026-11-04)
- Verwendete Revision: `69916e31c68aa5963c00248fd7f0bc12d04fd235`
- In diesem Repo: **keine Kopie** von Dokumenten, Fragen oder Antworten. Übernommen werden nur das
  fiktive Firmenszenario "Redwood Inference", die Produktbezeichnungen Hosted API, Dedicated pools
  und Optimize toolkit, das Textlayout der Quellsysteme und der Canary-Hinweis.
- Wer Teile des Originals weitergibt, muss den MIT-Lizenzhinweis von DanswerAI beilegen.

## CUAD

- Quelle: The Atticus Project, https://www.atticusprojectai.org/cuad,
  https://huggingface.co/datasets/theatticusproject/cuad
- Lizenz: CC BY 4.0 (Dataset Card, geprüft am 2026-11-04). Nutzung mit Namensnennung.
- In diesem Repo: **keine Kopie**, nur Feldzuordnung und Downloadhinweis.

## Fiktive Inhalte

Alle Personen, Firmen, Adressen, Vertragsnummern und Beträge der Erweiterung sind erfunden.
Ähnlichkeiten mit realen Organisationen sind nicht beabsichtigt.

## Nicht enthalten

Der Code von WIPRO-PolyRAG enthält Teile von `public_arm`, die nur innerhalb der HSLU genutzt
werden dürfen. Er ist nicht Teil dieses Repositorys.
