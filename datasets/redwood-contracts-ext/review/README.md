# Prüfoberfläche – redwood-contracts-ext

Eine kleine, lokal startbare, visuelle Oberfläche für die **manuelle Prüfung** des
Datensatzes `redwood-contracts-ext`. Sie unterstützt genau die drei Schritte aus dem
Abschnitt *Manuelle Prüfung* der [Datensatz-README](../README.md):

1. **Zeitachsen lesen** – Geschäftsszenarien auswählen, Ereignisse mit Datum, Status,
   Ablösungen und Werten übersichtlich lesen.
2. **Fragenlogik prüfen** – Fragen nach Geschäftsszenario und Klasse filtern; Frage, Stichtag,
   erwartete Antwort sowie Muss-/Darf-/Darf-nicht-Dokumente mit Begründung sehen.
3. **Fragen gegen Texte halten** – bis zu drei Belege gleichzeitig nebeneinander lesen,
   Antwortliterale und ausgeschlossene Werte im Volltext markiert, Status an der Frage speichern.

Es gibt **keinen externen Dienst** und **keine zusätzlichen Abhängigkeiten**: nur die
Python-Standardbibliothek (`http.server`). Die Oberfläche ist eine einzelne HTML-Datei.
Bestehende Daten und der Generator werden ausschliesslich gelesen. Prüfentscheide
werden separat in `review/protocol.json` gespeichert.

## Voraussetzungen

- Python 3.10 oder neuer (`python --version`; wo `python` auf Python 2 zeigt, überall `python3` verwenden).
- Der Build muss vorhanden sein. Falls `build/` fehlt, zuerst im Datensatzordner:

  ```sh
  python scripts/build.py
  ```

## Starten

Aus dem Datensatzordner `datasets/redwood-contracts-ext`:

```sh
python review/server.py
```

Dann im Browser öffnen: <http://127.0.0.1:8765>

Zum Beenden `Strg+C` drücken.

### Optionen

```sh
python review/server.py --port 8080     # anderen Port verwenden
python review/server.py --host 0.0.0.0  # im lokalen Netz erreichbar
python review/server.py --check         # nur Datenverknüpfung prüfen, nicht starten
```

`--check` lädt alle Daten, prüft jede Referenz (Fragen → Dokumente, Testkatalog,
Geschäftsszenarien) und endet mit Exit-Code `0` (alles verknüpft) oder `1` (Probleme, die auf
`stderr` aufgelistet werden). Das eignet sich für einen schnellen Smoke-Test.

## Woher die Daten kommen

Alles wird beim Start einmal aus lokalen Dateien eingelesen und als ein JSON-Dokument
unter `GET /api/data` bereitgestellt. Die Oberfläche selbst ist statisch.

| Quelle | Verwendung in der Oberfläche |
|---|---|
| `specs/families/*.json` | Geschäftsszenarien, Parteien, Klauseln, Zeitachse (Ereignisse, Werte, Ablösungen) |
| `build/corpus.jsonl` | Dokumente: Titel, Quelltyp, Geschäftsszenario, Ereignis, Art, Datum |
| `build/texte/*.txt` | Volltext je Dokument (E-Mail-Threads werden lesbar zusammengeführt) |
| `build/testkatalog/*.json` | Muss-/Darf-/Darf-nicht-Dokumente mit Begründung, Stichtag, Antwortliterale |
| `build/questions.jsonl` | Fragen: Query, Klasse, Stichtag (`as_of`), erwartete Antwort, Antwortkriterien |
| `build/extraktion/*.json` | Extrahierte Kernfelder je Dokument (nur belegte Felder) |
| `build/manifest.json` | Zählungen und Version im Kopfbereich; Liste der Relationsfamilien (`relation_only_families`) |

**Relationsfamilien (ab v0.6.0).** Die 36 Dokumente der Familien `FAM-REL-*` stehen in
`corpus.jsonl`, haben aber keine Fragen und keine Zeitachse im Sinne dieser Prüfung. Die
Oberfläche zählt sie nur (`--check` meldet „Davon 36 Dokumente aus 4 Relationsfamilien“) und
verlangt für sie keine Bestätigung. Das Relationsgold (`build/relations.jsonl`) wird hier nicht
angezeigt; seine Prüfung ist in [specs/relations/README.md](../specs/relations/README.md)
beschrieben.

Das Geschäftsszenario einer Frage kommt bevorzugt aus dem Feld `familie` im Testkatalog
(`herkunft` ist ab v0.3.0 nur noch der Marker `eigen`). Rückfall: referenziertes Dokument
bzw. die Query-ID (`Z1-CUS-HALV-01` → `FAM-CUS-HALV`).

Nicht jede Frage hat drei Belege: die meisten haben **ein** Muss-Dokument; die **W**-Fragen
haben **zwei** Muss-Belege (Rechnung vs. Vertrag). Darf-nicht kann viele Einträge enthalten
(bis Dutzende). Die Vergleichsansicht öffnet deshalb nur so viele Spalten, wie sinnvoll
belegt sind (höchstens drei). Antwortliterale stehen unter
`erwartete_antwort.answer_literals` / `excluded_literals` (ergänzend `ausgeschlossener_wert`).

## Bedienung

- **Prüfprotokoll → So prüfst du**: kurzes Tutorial mit Begriffen (Geschäftsszenario,
  Dokument vs. Ereignis, Ausstellungs-/Wirksamkeitsdatum vs. Fragestichtag, verbindlich vs.
  Angebot, Muss/Darf/Darf-nicht), durchgerechnetem Beispiel **CUS-HALV** (Order 01 = USD 0.42,
  Order 02 = USD 0.36 ab 2026-03-01) und Übungsfragen. Die Übungs-Häkchen speichern **keinen**
  Prüfstatus.
- **Geschäftsszenarien & Zeitachsen**: oben ein Geschäftsszenario wählen. Links Vertrag, Parteien und
  Klauseln; rechts die Zeitachse. Jedes Ereignis zeigt Ausstellungsdatum, Art, Wirksamkeit
  (bei Angeboten/Entwürfen als *vorgeschlagen*, nicht unqualifiziert «gültig»), gesetzte /
  vorgeschlagene / behauptete Werte und Ablösungen mit **Dokumentnamen, Datum und klickbarem
  Bezug**. Teilablösungen nennen den Abschnitt und behaupten nicht, der ganze Vertrag sei
  ungültig. Verknüpfte Dokumente öffnen die Detailansicht.
- **Fragen & Goldlabels**: nach Geschäftsszenario, Klasse (Z1/Z2/Z3/W/F/K) und Freitext filtern.
  Jede Frage ist ein **Arbeitsplatz**:
  - oben Frage, Stichtag, erwartete Antwort und eine kurze Legende;
  - darunter der **Belegvergleich** mit bis zu drei unabhängig scrollbaren Volltexten
    (Desktop nebeneinander, mobil gestapelt);
  - Standardauswahl: alle Muss-Belege, danach – soweit vorhanden – ein abgelöster/konkurrierender
    verbindlicher Beleg und ein Entwurf/anderer Störer;
  - pro Spalte lässt sich das Dokument ändern; weitere Belege sind als Chips in derselben Ansicht
    erreichbar (ohne Zeitachse oder Drawer);
  - in Muss-/Darf-Texten sind die **Antwortliterale grün** markiert; in Darf-nicht-Texten sind
    für diese Frage **ausgeschlossene Literale durchgestrichen** (mit Grund in der Spaltenzeile),
    nicht pauschal ganze Dokumente;
  - **Zur Markierung** springt zur ersten Fundstelle; der Volltext bleibt lesbar;
  - Klassen: **Z1** ohne Datum am Referenzdatum 2026-06-15; **Z2** expliziter Stichtag;
    **Z3** noch nicht wirksame Version/Entwurf (kein Rechnungs-Widerspruchshinweis);
    **W** beide Muss-Belege und beide Werte als ungeklärter Rechnung-vs.-Vertrag-Widerspruch;
    **F** Dokumente einer anderen Entität derselben Domäne sind Darf-nicht (fachlich);
    **K** Kontrolle;
  - Status und Notiz speicherst du direkt an der Frage.
- **Dokument-Detail** (rechte Schublade): Herkunft, extrahierte Kernfelder, der
  Volltext und die Liste der **referenzierenden Fragen** mit Rolle (Muss/Darf/Darf-
  nicht). Von dort springt man zur Frage; mit `← zurück` durch den Verlauf, mit `Esc`
  oder `×` schliessen. Die Angabe zum Geschäftsszenario im Detail springt zur Zeitachse.

## Prüfen und bestätigen

Das Prüfprotokoll beginnt mit **So prüfst du**, danach fünf nummerierte Schritte:

1. **Prüfende Person** – Namen eintragen und speichern.
2. **Zeitachsen** – jedes Geschäftsszenario (13 Zeitachsenfamilien) lesen (Sprunglinks im Protokoll oder
   Tab *Geschäftsszenarien & Zeitachsen*). Status `Bestätigt`, `Offen` oder `Befund` setzen;
   bei Unsicherheit offen lassen oder Befund speichern.
3. **Vorlagen & Fragenlogik** – Vorlagen und Fragenlogik prüfen (lokale Hilfe im Schritt);
   Entscheid und ggf. Notiz im Protokoll speichern.
4. **Zufallsstichprobe** – zehn Fragen ziehen, jede gegen den Volltext halten und
   den Entscheid an der Frage speichern. **Fragenansicht öffnen** bzw.
   **Nur Stichprobe** blendet die übrigen Fragen aus und öffnet den Belegvergleich.
5. **Abschluss** – sobald alle Schritte bestätigt sind, **Prüfung bestätigen**.

**Status:** `Offen` = noch nicht entschieden; `Bestätigt` = passt; `Befund` = Abweichung
mit Notiz. Notizvorlage: Erwartet / Gefunden / Textstelle / Korrekturbedarf. Bei Befund
Spezifikation oder Generator korrigieren, neu bauen, betroffene Prüfung erneut — generierte
Buildtexte nicht direkt überschreiben.

Die Fortschrittsleiste und die Status-Pillen zeigen den Stand. Das Protokoll enthält Name,
Status, Notizen, Zeitpunkte, Stichproben-IDs und die Hashes des Builds. Bei Build-Änderung
(neue Dokument-/Frage-IDs oder Hashes) gelten alte Bestätigungen **nicht** still weiter:
die Oberfläche zeigt einen Hinweis, speichert nicht gegen den neuen Build und bietet
**Archivieren & neu beginnen** an (Download plus `protocol.archived.<Zeitstempel>.json`
neben dem leeren neuen `protocol.json`). Alte Protokolle werden dabei nicht gelöscht.

## Gestaltung

Visuelle Richtung: kühle «Register-/Prüfdesk»-Oberfläche (Schieferblau, Teal-Siegel
als Aktionsfarbe, Public Sans + Azeret Mono). Die Fragenansicht ist als
Vergleichsarbeitsplatz ausgelegt: Goldantwort und Legende oben, Belegspalten darunter
mit Rollenfarbe (Muss/Darf/Darf-nicht), Markierungen und Sprung zur Fundstelle.

## Barrierefreiheit

Tastaturbedienung (Tabs mit Pfeiltasten, fokussierbare Schaltflächen, sichtbarer
Fokusring), Rollen/ARIA für Tabliste, Dialog und Gruppen, respektiert hellen und
dunklen Systemmodus (`prefers-color-scheme`) sowie `prefers-reduced-motion`, und
nutzt kräftige Kontraste.

## Grenzen

- Die Oberfläche bearbeitet keine Spezifikationen und keinen generierten Text direkt.
  Sie schreibt nur `review/protocol.json`. Ein Abschluss ist erst nach den oben
  beschriebenen Prüfschritten möglich.
- In der Zeitachse erscheint je Spezifikationsereignis die zugehörige Dokumentreferenz.
  Die vielen **Monatsrechnungen** sind keine eigenen Zeitachsen-Ereignisse; sie tauchen
  dort auf, wo sie fachlich hingehören – als Darf-/Darf-nicht-Dokumente in den Fragen
  und im Rückwärtsindex eines Dokuments.
- Evidenz-Offsets aus der Extraktion werden als Feldwerte angezeigt, aber nicht im
  Volltext farblich markiert; die Markierung in der Fragenansicht basiert auf den
  Antwort- bzw. Ausschlussliteralen des Testkatalogs.
- Die Google-Fonts werden per CDN geladen (reine Darstellung). Ohne Internet greift der
  Browser auf System-Sans/Monospace zurück; Funktion und Daten bleiben unberührt.
- Keine zusätzlichen Frontend-Abhängigkeiten; Server bleibt bei der Python-Standardbibliothek.
