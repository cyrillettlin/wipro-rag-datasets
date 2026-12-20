#!/usr/bin/env python3
"""Lokaler Prüfserver für redwood-contracts-ext.

Liest ausschliesslich lokale Dateien (specs/ und build/) und stellt sie als ein
aggregiertes JSON-Dokument sowie die statische Prüfoberfläche bereit.

- Keine externen Dienste, keine zusätzlichen Abhängigkeiten (nur Python-Stdlib).
- Bestehende Daten/Generator werden nicht verändert; alles wird nur gelesen.

Start:
    python review/server.py
    # dann http://127.0.0.1:8765 im Browser oeffnen

Optionen:
    --port N     Port (Standard 8765)
    --host H     Host (Standard 127.0.0.1)
    --check      Nur Datenverknuepfung pruefen, nichts starten (Exit 0/1)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# ---------------------------------------------------------------------------
# Pfade: review/ liegt in datasets/redwood-contracts-ext/
# ---------------------------------------------------------------------------
HERE = Path(__file__).resolve().parent
DATASET = HERE.parent
SPECS = DATASET / "specs"
FAMILIES = SPECS / "families"
BUILD = DATASET / "build"
TEXTE = BUILD / "texte"
TESTKATALOG = BUILD / "testkatalog"
EXTRAKTION = BUILD / "extraktion"
INDEX_HTML = HERE / "index.html"
PROTOCOL = HERE / "protocol.json"
REVIEW_LOCK = threading.Lock()


def _read_json(path: Path):
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _read_jsonl(path: Path):
    rows = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _normalise_text(raw: str) -> str:
    """Manche Dokumenttexte sind als JSON-Array von Nachrichten (E-Mail-Threads)
    gespeichert. Diese werden fuer die Anzeige lesbar zusammengefuehrt."""
    stripped = raw.strip()
    if stripped.startswith("["):
        try:
            parts = json.loads(stripped)
            if isinstance(parts, list) and all(isinstance(p, str) for p in parts):
                sep = "\n\n" + ("\u2500" * 8) + "\n\n"
                return sep.join(p.strip() for p in parts)
        except json.JSONDecodeError:
            pass
    return raw


# ---------------------------------------------------------------------------
# Datenaggregation
# ---------------------------------------------------------------------------
def build_payload() -> dict:
    """Aggregiert alle lokalen Daten zu einem einzigen JSON-Objekt."""
    # --- Dokumente aus corpus.jsonl ---
    docs: dict[str, dict] = {}
    for row in _read_jsonl(BUILD / "corpus.jsonl"):
        doc_id = row["doc_id"]
        meta = row.get("source_metadata") or {}
        prov = meta.get("wipro_provenance") or {}
        text = row.get("text") or ""
        # Volltext bevorzugt aus texte/ (identisch, aber dort lesbar abgelegt)
        text_path = TEXTE / f"{doc_id}.txt"
        if text_path.exists():
            text = text_path.read_text(encoding="utf-8")
        docs[doc_id] = {
            "doc_id": doc_id,
            "title": row.get("title"),
            "source_type": meta.get("source_type"),
            "family": prov.get("family"),
            "event_key": prov.get("key"),
            "kind": prov.get("kind"),
            "issue_date": prov.get("issue_date"),
            "synthetic": prov.get("synthetic"),
            "text": _normalise_text(text),
        }

    # --- Extraktion (9 Kernfelder je Dokument) ---
    # Dateinamen: historisch dsid_*.json, ab v0.3.0 wipro_*.json
    extraction: dict[str, dict] = {}
    if EXTRAKTION.exists():
        paths = sorted(EXTRAKTION.glob("wipro_*.json")) or sorted(EXTRAKTION.glob("dsid_*.json"))
        if not paths:
            paths = sorted(p for p in EXTRAKTION.glob("*.json") if p.is_file())
        for path in paths:
            data = _read_json(path)
            doc_id = data.get("doc_id") or path.stem
            fields = {}
            for name, field in (data.get("fields") or {}).items():
                values = field.get("values") or []
                if not values:
                    continue
                fields[name] = {
                    "review_status": field.get("review_status"),
                    "values": [
                        {
                            "raw_value": v.get("raw_value"),
                            "assertion_status": v.get("assertion_status"),
                            "origin": v.get("origin"),
                            "evidence": v.get("evidence") or [],
                        }
                        for v in values
                    ],
                }
            extraction[doc_id] = {
                "schema_version": data.get("schema_version"),
                "fields": fields,
            }

    # --- Testkatalog (Muss/Darf/Darf-nicht mit Begruendung) ---
    katalog: dict[str, dict] = {}
    if TESTKATALOG.exists():
        for path in sorted(TESTKATALOG.glob("*.json")):
            data = _read_json(path)
            katalog[data["id"]] = data

    # --- Fragen aus questions.jsonl, angereichert mit Testkatalog ---
    questions = []
    for row in _read_jsonl(BUILD / "questions.jsonl"):
        qid = row["query_id"]
        kat = katalog.get(qid, {})
        family = _family_from_qid(qid, kat, row, docs)
        questions.append({
            "query_id": qid,
            "family": family,
            "klasse": row.get("klasse") or kat.get("klasse"),
            "query": row.get("query") or kat.get("frage"),
            "as_of": row.get("as_of") or kat.get("referenzdatum"),
            "expected_answer": row.get("expected_answer") or kat.get("benchmark_antwort"),
            "answer_facts": row.get("answer_facts") or kat.get("answer_facts") or [],
            "question_type": row.get("question_type"),
            "relevant_doc_ids": row.get("relevant_doc_ids") or [],
            "muss": kat.get("muss") or [],
            "darf": kat.get("darf") or [],
            "darf_nicht": kat.get("darf_nicht") or [],
            "begruendung": kat.get("begruendung"),
            "erwartete_antwort": kat.get("erwartete_antwort") or {},
            "herkunft": kat.get("herkunft"),
            "familie": kat.get("familie") or family,
        })

    # --- Familien-Zeitachsen aus specs/families/*.json ---
    families = []
    for path in sorted(FAMILIES.glob("*.json")):
        fam = _read_json(path)
        fam_id = fam.get("family") or path.stem
        # Dokumente dieser Familie, nach Ereignisschluessel (E01, …) gruppiert
        docs_by_event: dict[str, list[str]] = {}
        for doc_id, doc in docs.items():
            if doc.get("family") == fam_id:
                key = doc.get("event_key") or "?"
                docs_by_event.setdefault(key, []).append(doc_id)
        families.append({
            "family": fam_id,
            "domain": fam.get("domain"),
            "subject": fam.get("subject"),
            "contract_title": fam.get("contract_title"),
            "contract_type": fam.get("contract_type"),
            "parties": fam.get("parties") or [],
            "people": fam.get("people") or {},
            "attributes": fam.get("attributes") or {},
            "static": fam.get("static") or {},
            "clauses": fam.get("clauses") or [],
            "events": fam.get("events") or [],
            "monthly_invoices": fam.get("monthly_invoices") or {},
            "docs_by_event": docs_by_event,
        })

    # --- Rueckwaertsindex: Dokument -> Fragen, die es referenzieren ---
    doc_to_questions: dict[str, list[dict]] = {}
    for q in questions:
        seen: dict[str, str] = {}
        for did in q["relevant_doc_ids"]:
            seen[did] = "relevant"
        for did in q["muss"]:
            seen[did] = "muss"
        for did in q["darf"]:
            seen.setdefault(did, "darf")
        for item in q["darf_nicht"]:
            did = item.get("doc_id")
            if did:
                seen.setdefault(did, "darf_nicht")
        for did, role in seen.items():
            doc_to_questions.setdefault(did, []).append({
                "query_id": q["query_id"],
                "klasse": q["klasse"],
                "role": role,
                "family": q["family"],
            })

    manifest = _read_json(BUILD / "manifest.json") if (BUILD / "manifest.json").exists() else {}

    return {
        "meta": {
            "dataset": manifest.get("dataset", "redwood-contracts-ext"),
            "version": manifest.get("version"),
            "documents": len(docs),
            "questions": len(questions),
            "families": len(families),
            "extractions": len(extraction),
            "questions_per_class": manifest.get("questions_per_class", {}),
            # Ab v0.6.0: Familien nur fuer das Relationsgold (specs/relations/). Sie haben
            # keine Fragen und keine Zeitachse im Sinne dieser Pruefung und werden hier
            # nur gezaehlt; ihre Pruefung ist in specs/relations/README.md beschrieben.
            "relation_only_families": manifest.get("relation_only_families", []),
            "relation_only_documents": sum(
                1 for d in docs.values() if d.get("family") in set(manifest.get("relation_only_families", []))),
            "sha256": manifest.get("sha256", {}),
        },
        "families": families,
        "questions": questions,
        "documents": docs,
        "extraction": extraction,
        "doc_to_questions": doc_to_questions,
    }


def _family_from_qid(qid: str, kat: dict, row: dict, docs: dict) -> str | None:
    """Ermittelt die Familie einer Frage robust aus mehreren Quellen.

    Ab v0.3.0 liefert der Testkatalog ``familie`` (z. B. FAM-GPU-NFC); ``herkunft``
    ist nur noch der Herkunftsmarker ``eigen`` und kein Pfad mehr.
    """
    for candidate in (kat.get("familie"), row.get("familie"), row.get("family")):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    # Legacy: herkunft als Pfad „…/FAM-…“
    herkunft = kat.get("herkunft")
    if isinstance(herkunft, str) and "/" in herkunft:
        return herkunft.split("/", 1)[1]
    # Fallback: ueber ein referenziertes Dokument
    for did in row.get("relevant_doc_ids") or []:
        doc = docs.get(did)
        if doc and doc.get("family"):
            return doc["family"]
    for bucket in (kat.get("muss") or [],):
        for did in bucket:
            doc = docs.get(did)
            if doc and doc.get("family"):
                return doc["family"]
    # Fallback: Query-ID – neu Z1-CUS-HALV-01 / W-GPU-NFC-01, alt RX-GPU-NFC-… / RX-CUS-HALV-T-01
    m = re.match(r"RX-([A-Z]+)-([A-Z0-9]+)-", qid)
    if m:
        return f"FAM-{m.group(1)}-{m.group(2)}"
    m = re.match(r"[A-Z][A-Z0-9]*-([A-Z]+)-([A-Z0-9]+)-\d+", qid)
    if m:
        return f"FAM-{m.group(1)}-{m.group(2)}"
    return None


# ---------------------------------------------------------------------------
# Verifikation der Datenverknuepfung
# ---------------------------------------------------------------------------
def verify(payload: dict) -> tuple[bool, list[str]]:
    """Prueft die Verknuepfungen zwischen Fragen, Katalog und Dokumenten."""
    problems: list[str] = []
    docs = payload["documents"]
    questions = payload["questions"]

    def check_ids(qid: str, label: str, ids):
        for did in ids:
            if did not in docs:
                problems.append(f"{qid}: {label} verweist auf unbekanntes Dokument {did}")

    for q in questions:
        qid = q["query_id"]
        if not q["query"]:
            problems.append(f"{qid}: keine Fragestellung gefunden")
        if not q["family"]:
            problems.append(f"{qid}: kein Geschäftsszenario zuordenbar")
        check_ids(qid, "relevant_doc_ids", q["relevant_doc_ids"])
        check_ids(qid, "muss", q["muss"])
        check_ids(qid, "darf", q["darf"])
        check_ids(qid, "darf_nicht", [d.get("doc_id") for d in q["darf_nicht"] if d.get("doc_id")])

    known_families = {f["family"] for f in payload["families"]}
    for q in questions:
        if q["family"] and q["family"] not in known_families:
            problems.append(f"{q['query_id']}: Geschäftsszenario {q['family']} hat keine Zeitachse")

    # Jedes Dokument sollte einer bekannten Familie angehoeren (Zeitachse oder,
    # ab v0.6.0, Relationsfamilie aus manifest.json)
    relation_only = set(payload["meta"].get("relation_only_families") or [])
    for did, doc in docs.items():
        if doc.get("family") not in known_families | relation_only:
            problems.append(f"Dokument {did}: unbekanntes Geschäftsszenario {doc.get('family')}")

    extractions = payload.get("extraction") or {}
    if len(extractions) != len(docs):
        problems.append(
            f"Extraktion: {len(extractions)} Annotationen für {len(docs)} Dokumente "
            "(erwartet: eine Datei je Dokument unter build/extraktion/)"
        )
    for did in docs:
        if did not in extractions:
            problems.append(f"Dokument {did}: keine Extraktionsannotation")

    return (len(problems) == 0, problems)


# ---------------------------------------------------------------------------
# Lokales Prüfprotokoll
# ---------------------------------------------------------------------------
def empty_review(payload: dict) -> dict:
    return {"schema_version": 1, "build_sha256": payload["meta"].get("sha256", {}),
            "reviewer": "", "families": {}, "templates": {}, "sample_ids": [],
            "questions": {}, "final": {}, "updated_at": None}


def _write_protocol(review: dict) -> dict:
    review = dict(review)
    review["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    temp = PROTOCOL.with_suffix(".json.tmp")
    temp.write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(PROTOCOL)
    return review


def archive_and_reset_review(payload: dict) -> tuple[dict, str | None]:
    """Archiviert ein bestehendes Protokoll und legt ein leeres für den aktuellen Build an.

    Alte Bestätigungen werden weder still übernommen noch unwiderruflich gelöscht.
    """
    archived_name = None
    if PROTOCOL.exists():
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        archived_name = f"protocol.archived.{stamp}.json"
        shutil.copy2(PROTOCOL, HERE / archived_name)
    review = _write_protocol(empty_review(payload))
    return review, archived_name


def validate_entry(entry: dict) -> None:
    if not isinstance(entry, dict) or set(entry) - {"status", "note", "updated_at"}:
        raise ValueError("Ungültiger Prüfeintrag")
    if entry.get("status") not in (None, "open", "approved", "issue"):
        raise ValueError("Ungültiger Prüfstatus")
    if not isinstance(entry.get("note", ""), str) or len(entry.get("note", "")) > 5000:
        raise ValueError("Prüfnotiz ist zu lang")


def validate_review(review: dict, payload: dict) -> None:
    if not isinstance(review, dict) or review.get("schema_version") != 1:
        raise ValueError("Ungültiges Protokollschema")
    if review.get("build_sha256") != payload["meta"].get("sha256", {}):
        raise ValueError("Der Build hat sich geändert. Bitte das Prüfprotokoll neu beginnen.")
    if not isinstance(review.get("reviewer"), str) or len(review["reviewer"]) > 120:
        raise ValueError("Ungültiger Prüfername")
    known_families = {f["family"] for f in payload["families"]}
    known_questions = {q["query_id"] for q in payload["questions"]}
    for key, known in (("families", known_families), ("questions", known_questions)):
        items = review.get(key)
        if not isinstance(items, dict) or not set(items).issubset(known):
            raise ValueError(f"Ungültige {key}")
        for item in items.values():
            validate_entry(item)
    validate_entry(review.get("templates"))
    sample = review.get("sample_ids")
    if not isinstance(sample, list) or len(sample) > 10 or len(set(sample)) != len(sample) or not set(sample).issubset(known_questions):
        raise ValueError("Ungültige Stichprobe")
    final = review.get("final")
    if not isinstance(final, dict) or set(final) - {"confirmed_at", "reviewer"}:
        raise ValueError("Ungültige Abschlussbestätigung")
    if final.get("confirmed_at"):
        if not review["reviewer"].strip() or final.get("reviewer") != review["reviewer"].strip():
            raise ValueError("Für die Bestätigung fehlt der Prüfername")
        approved = lambda x: x.get("status") == "approved"
        if not all(approved(review["families"].get(fid, {})) for fid in known_families):
            raise ValueError("Nicht alle Geschäftsszenarien sind bestätigt")
        if not approved(review["templates"]) or len(sample) != 10 or not all(approved(review["questions"].get(qid, {})) for qid in sample):
            raise ValueError("Vorlagen oder Stichprobe sind noch nicht vollständig bestätigt")


# ---------------------------------------------------------------------------
# HTTP-Server
# ---------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    payload_json: bytes = b"{}"
    payload: dict = {}

    def log_message(self, fmt, *args):  # ruhiger Server
        sys.stderr.write("  %s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, status: int, body: bytes, content_type: str):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            try:
                body = INDEX_HTML.read_bytes()
            except FileNotFoundError:
                self._send(500, b"index.html fehlt", "text/plain; charset=utf-8")
                return
            self._send(200, body, "text/html; charset=utf-8")
        elif path == "/api/data":
            self._send(200, self.payload_json, "application/json; charset=utf-8")
        elif path == "/api/health":
            self._send(200, b'{"ok":true}', "application/json; charset=utf-8")
        elif path == "/api/review":
            with REVIEW_LOCK:
                review = _read_json(PROTOCOL) if PROTOCOL.exists() else empty_review(self.payload)
            self._send(200, json.dumps(review, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
        else:
            self._send(404, b"not found", "text/plain; charset=utf-8")

    def do_PUT(self):
        if self.path != "/api/review":
            self._send(404, b"not found", "text/plain; charset=utf-8")
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size < 1 or size > 1_000_000:
                raise ValueError("Ungültige Protokollgrösse")
            review = json.loads(self.rfile.read(size))
            validate_review(review, self.payload)
            with REVIEW_LOCK:
                review = _write_protocol(review)
        except (ValueError, json.JSONDecodeError) as exc:
            self._send(400, json.dumps({"error": str(exc)}, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
            return
        self._send(200, json.dumps(review, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path != "/api/review/archive-reset":
            self._send(404, b"not found", "text/plain; charset=utf-8")
            return
        # Body ignorieren; optional Content-Length verbrauchen
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size > 0:
                self.rfile.read(size)
            with REVIEW_LOCK:
                review, archived = archive_and_reset_review(self.payload)
        except OSError as exc:
            self._send(500, json.dumps({"error": str(exc)}, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
            return
        body = {"review": review, "archived_as": archived}
        self._send(200, json.dumps(body, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Lokaler Pruefserver fuer redwood-contracts-ext")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--check", action="store_true", help="Nur Datenverknuepfung pruefen")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    try:
        payload = build_payload()
    except FileNotFoundError as exc:
        print(f"Fehler: Datei nicht gefunden: {exc}", file=sys.stderr)
        print("Wurde 'python scripts/build.py' schon ausgefuehrt?", file=sys.stderr)
        return 2

    ok, problems = verify(payload)
    m = payload["meta"]
    print(
        f"Daten geladen: {m['families']} Geschäftsszenarien, {m['documents']} Dokumente, "
        f"{m['questions']} Fragen, {m.get('extractions', 0)} Extraktionen."
    )
    if m.get("relation_only_families"):
        print(
            f"Davon {m['relation_only_documents']} Dokumente aus {len(m['relation_only_families'])} "
            "Relationsfamilien (nur Relationsgold, nicht Teil dieser Pruefung)."
        )
    if ok:
        print("Verknuepfungspruefung: OK (alle Referenzen aufloesbar).")
    else:
        print(f"Verknuepfungspruefung: {len(problems)} Problem(e):", file=sys.stderr)
        for p in problems[:50]:
            print(f"  - {p}", file=sys.stderr)

    if args.check:
        return 0 if ok else 1

    Handler.payload_json = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    Handler.payload = payload
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    url = f"http://{args.host}:{args.port}"
    print(f"\nPruefoberflaeche laeuft auf {url}")
    print("Zum Beenden Strg+C druecken.\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer beendet.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
