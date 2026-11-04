# CUAD (Contract Understanding Atticus Dataset)

510 echte Verträge aus SEC-EDGAR mit über 13'000 Labels in 41 Kategorien, annotiert durch
juristisch geschulte Personen. Verwendet für die Attributextraktion auf echten Texten.

- Hugging Face: https://huggingface.co/datasets/theatticusproject/cuad
- Projektseite: https://www.atticusprojectai.org/cuad
- Lizenz: CC BY 4.0 (Namensnennung)
- Formate: Master-CSV, SQuAD-2.0-JSON mit Antwortspannen, Volltexte als TXT/PDF

Das Repo enthält keine Daten.

## Zuordnung zu den Kernfeldern (Annotationsschema 1.0.0)

| CUAD-Kategorie | Schemafeld | Hinweis |
|---|---|---|
| Document Name | `document_type` (Klassifikation) und `contract_name` | Name ist frei formuliert, Typlabel einmalig abbilden |
| Parties | `organization_name` | Rollen (Kunde, Lieferant) sind nicht annotiert |
| Agreement Date | `issue_date` | kein Kernfeld |
| Effective Date | `effective_date` | |
| Expiration Date | `expiration_date` | „Perpetual“ getrennt behandeln |
| Renewal Term, Notice to Terminate Renewal | – | nicht im Schema |

CUAD deckt damit 4 der 9 Kernfelder ab. `document_identifier`, `document_version`,
`customer_name`, `product_name` und `supersedes_reference` fehlen. Diese Felder werden auf
[redwood-contracts-ext](../redwood-contracts-ext/) ausgewertet.

Die Spannen im SQuAD-JSON (`answer_start`, `text`) lassen sich direkt als Evidenz-Offsets übernehmen.

## Zitierung

Hendrycks, Burns, Chen, Ball (2021): *CUAD: An Expert-Annotated NLP Dataset for Legal Contract Review.*
NeurIPS Datasets and Benchmarks.
