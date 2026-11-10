# CUAD (Contract Understanding Atticus Dataset)

510 echte Verträge aus SEC-EDGAR mit über 13'000 Labels in 41 Kategorien, annotiert durch
juristisch geschulte Personen. Verwendet für die Attributextraktion auf echten Texten.

- Hugging Face: https://huggingface.co/datasets/theatticusproject/cuad
- Revision: `a3c393f5d103fd0c516374e4fdff676c8176dcb1`
- Datei: `CUAD_v1/CUAD_v1.json` (SQuAD-2.0-Format, 40 MB), SHA-256
  `ed0b77d85bdf4014d7495800e8e4a70565b48ee6f8a2e5dca9cf8655dbf10eae`
- Projektseite: https://www.atticusprojectai.org/cuad
- Lizenz: CC BY 4.0 (Namensnennung)

Das Repo enthält keine Daten, nur das Umwandlungsskript.

## Vorbereitung

```sh
curl -L -o CUAD_v1.json "https://huggingface.co/datasets/theatticusproject/cuad/resolve/a3c393f5d103fd0c516374e4fdff676c8176dcb1/CUAD_v1/CUAD_v1.json"
python datasets/cuad/scripts/prepare.py CUAD_v1.json <ausgabeordner>
```

Das Skript prüft den Hash der Eingabe, braucht nur die Python-Standardbibliothek und erzeugt
bei gleicher Eingabe byte-identische Dateien für die 60 ausgewählten Verträge:

| Datei | Inhalt |
|---|---|
| `corpus.jsonl` | gleiches Format wie der WIPRO-Export (`doc_id`, `text`, `title`, `source_uri`, `source_metadata`) |
| `texte/<doc_id>.txt` | Vertragstext unverändert; alle Offsets beziehen sich darauf |
| `extraktion/<doc_id>.json` | Annotationsschema 1.0.0, `gold_origin: cuad_expert_annotation` |
| `manifest.json` | Quelle, Hash, Zählungen pro Feld und Split |

`doc_id` ist `cuad_` + UUIDv5 aus dem CUAD-Titel. Die Dateien bestehen die Prüfung
`check_extraction` aus `wipro-polyrag/scripts/check_annotations.py` ohne Fehler.

## Zuordnung zum Annotationsschema 1.0.0 (E25)

Bewertet werden nur die drei Kategorien aus E25. Die Angaben zu Jahreszahlen beziehen sich auf alle 510 Verträge.

| CUAD-Kategorie | Schemafeld | Hinweis |
|---|---|---|
| Parties | `organization_name` | enthält auch Rollenbegriffe wie „Distributor“; keine Zuordnung zu Kunde oder Lieferant |
| Effective Date | `effective_date` | 76 % der Spannen mit Jahreszahl, sonst Bedingung oder Verweis („effective upon the Closing“, „as of the date first above written“) |
| Expiration Date | `expiration_date` | meist ganze Laufzeitklausel (Median 195 Zeichen), nur 23 % mit Jahreszahl |

Nicht übernommen werden Document Name (ein Vertragsname ist kein Dokumenttyp) und Agreement
Date (kein Veröffentlichungsdatum). Alle übrigen Felder bleiben `unreviewed`. CUAD hat jede
Kategorie für jeden Vertrag annotiert; fehlt eine Spanne, gilt das Feld als `not_stated`.
`document_identifier`, `document_version`, `customer_name`, `product_name` und
`supersedes_reference` werden auf [redwood-contracts-ext](../redwood-contracts-ext/) ausgewertet.

## Auswahl

60 fest ausgewählte Verträge: die mit den kleinsten SHA-256-Werten von
`UTF-8("wipro-cuad-e25-v1") + NUL + UTF-8(Titel)`, bei Gleichstand lexikographisch nach Titel.
Die ersten 10 sind `development`, die nächsten 50 `test`. Prompts, Labelnamen und Schwellen werden
nur auf `development` angepasst; berichtet wird auf `test`. Die Liste mit `doc_id` und Titel steht
in `manifest.json`.

| Split | Verträge | Parties | Effective Date | Expiration Date |
|---|---|---|---|---|
| development | 10 | 10 (85 Spannen) | 10 (14) | 8 (9) |
| test | 50 | 50 (266) | 33 (38) | 44 (54) |

Bei Effective Date sind damit 17 und bei Expiration Date 6 der Testverträge echte Negativfälle.

## Auswertung

CUAD markiert Textspannen, keine normalisierten Werte. Bei `expiration_date` ist die Spanne
meist eine ganze Klausel. Ein exakter Stringvergleich würde Modelle bestrafen, die korrekt nur
das Datum extrahieren. Deshalb wird über Offsets ausgewertet:

- **Treffer:** Die vorhergesagte Spanne überlappt eine Goldspanne desselben Feldes.
- **Präzision, Recall, F1** pro Feld über Treffer; `not_stated`-Felder zählen jede Vorhersage als Fehler.
- Zusätzlich exakte Übereinstimmung für `organization_name`, wo die Spannen kurz sind.
- Normalisierte Datumswerte sind in CUAD nicht annotiert; ein Vergleich normalisierter Daten (E25, offen) braucht eine eigene Referenz.

Ergebnisse auf CUAD und auf redwood-contracts-ext werden getrennt berichtet.

## Zitierung

Hendrycks, Burns, Chen, Ball (2021): *CUAD: An Expert-Annotated NLP Dataset for Legal Contract Review.*
NeurIPS Datasets and Benchmarks.
