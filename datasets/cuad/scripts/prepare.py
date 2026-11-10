"""Convert CUAD v1 into extraction gold of annotation schema 1.0.0.

    python datasets/cuad/scripts/prepare.py <CUAD_v1.json> <out-dir>

Input: CUAD_v1/CUAD_v1.json from Hugging Face `theatticusproject/cuad` at the pinned revision
below (download: see ../README.md). The file hash is checked before anything is written.

Output in <out-dir> (not part of the repository, CC BY 4.0):
    corpus.jsonl            doc_id, text, title, source_uri, source_metadata (WIPRO export format)
    texte/<doc_id>.txt      contract text, byte-exact as in CUAD (offsets refer to it)
    extraktion/<doc_id>.json  schema 1.0.0; three fields from CUAD (E25), all others "unreviewed"

Only the fixed selection of 10 development and 50 test contracts is written (E25).
    manifest.json           source revision and hash, counts per field and split, output hashes

Python standard library only. Deterministic: same input gives byte-identical output.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from pathlib import Path

REPO = "theatticusproject/cuad"
REVISION = "a3c393f5d103fd0c516374e4fdff676c8176dcb1"
SOURCE_PATH = "CUAD_v1/CUAD_v1.json"
SOURCE_SHA256 = "ed0b77d85bdf4014d7495800e8e4a70565b48ee6f8a2e5dca9cf8655dbf10eae"
NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, f"https://huggingface.co/datasets/{REPO}")
VERSION = "1.1.0"

# Must match the field list of annotation schema 1.0.0 (wipro-polyrag: src/wipro/schemas/extraction-v1.json).
ALL_FIELDS = [
    "document_title", "document_type", "document_identifier", "document_version", "document_status",
    "issue_date", "effective_date", "expiration_date", "target_effective_date", "event_date",
    "organization_name", "person_name", "customer_name", "supplier_name", "product_name",
    "service_name", "project_name", "contract_name", "contract_identifier", "contract_version",
    "order_id", "supersedes_reference", "amends_reference", "references_document",
    "applicability_scope", "department_name", "responsible_party", "location_name",
    "product_version", "deadline_date", "email_address", "document_owner",
    "last_modified_date", "referenced_record_identifier",
]

# CUAD category -> schema field (E25). Document Name and Agreement Date are deliberately not mapped:
# a contract name is not a document type, and an agreement date is not a publication date.
MAPPING = {
    "Parties": "organization_name",
    "Effective Date": "effective_date",
    "Expiration Date": "expiration_date",
}

# Fixed selection (E25): the contracts with the smallest SHA-256 of SELECTION_DOMAIN + title.
# The first DEV_COUNT are development (prompt and threshold tuning), the next TEST_COUNT are test.
SELECTION_DOMAIN = b"wipro-cuad-e25-v1\0"
DEV_COUNT = 10
TEST_COUNT = 50


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def select(titles: list[str]) -> dict[str, str]:
    """title -> split for the selected contracts; ties broken by title."""
    ranked = sorted(titles, key=lambda t: (hashlib.sha256(SELECTION_DOMAIN + t.encode("utf-8")).hexdigest(), t))
    chosen = ranked[:DEV_COUNT + TEST_COUNT]
    return {t: "development" if i < DEV_COUNT else "test" for i, t in enumerate(chosen)}


def convert(contract: dict, split: str) -> tuple[dict, str, dict]:
    title = contract["title"]
    para = contract["paragraphs"]
    if len(para) != 1:
        raise ValueError(f"{title}: expected one paragraph, got {len(para)}")
    text = para[0]["context"]
    doc_id = "cuad_" + uuid.uuid5(NAMESPACE, title).hex

    fields = {f: {"review_status": "unreviewed", "values": []} for f in ALL_FIELDS}
    for qa in para[0]["qas"]:
        category = qa["id"].rsplit("__", 1)[1]
        field = MAPPING.get(category)
        if field is None:
            continue
        values = []
        for ans in qa["answers"]:
            start, span = ans["answer_start"], ans["text"]
            end = start + len(span)
            if text[start:end] != span:
                raise ValueError(f"{qa['id']}: offset {start} does not match the answer text")
            values.append({
                "raw_value": span, "subject": doc_id, "origin": "text", "assertion_status": "stated",
                "cuad_category": category,
                "evidence": [{"start": start, "end": end, "text": span}],
            })
        values.sort(key=lambda v: (v["evidence"][0]["start"], v["evidence"][0]["end"]))
        # CUAD annotators marked every category: no span means the category is absent from the contract.
        fields[field] = {"review_status": "present" if values else "not_stated", "values": values}

    ann = {
        "schema_version": "1.0.0", "doc_id": doc_id,
        "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "split": split, "gold_origin": "cuad_expert_annotation", "gold_granularity": "span",
        "fields": fields,
    }
    row = {
        "doc_id": doc_id, "text": text, "title": title,
        "source_uri": f"https://huggingface.co/datasets/{REPO}/blob/{REVISION}/{SOURCE_PATH}#{title}",
        "source_metadata": {"source": "cuad", "split": split,
                            "wipro_provenance": {"dataset": "cuad", "version": VERSION,
                                                 "revision": REVISION, "cuad_title": title}},
    }
    return row, text, ann


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, help="CUAD_v1.json")
    parser.add_argument("out", type=Path, help="output directory (outside the repository)")
    args = parser.parse_args()

    digest = sha256_file(args.source)
    if digest != SOURCE_SHA256:
        sys.exit(f"{args.source}: SHA-256 {digest} does not match the pinned revision ({SOURCE_SHA256})")
    data = json.loads(args.source.read_text(encoding="utf-8"))["data"]

    titles = [c["title"] for c in data]
    if len(set(titles)) != len(titles):
        sys.exit("CUAD titles are not unique")
    split_of = select(titles)

    rows, extr, texts = [], {}, {}
    for contract in data:
        if contract["title"] not in split_of:
            continue
        row, text, ann = convert(contract, split_of[contract["title"]])
        if row["doc_id"] in extr:
            raise ValueError(f"duplicate doc_id for {row['title']}")
        rows.append(row)
        extr[row["doc_id"]] = ann
        texts[row["doc_id"]] = text
    rows.sort(key=lambda r: r["doc_id"])

    for sub in ("texte", "extraktion"):  # remove files of an earlier run
        for old in (args.out / sub).glob("*"):
            old.unlink()
    write(args.out / "corpus.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    for did, text in texts.items():
        # texts are written byte-exact: newline="" keeps CUAD's own line endings
        p = args.out / "texte" / f"{did}.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="")
    for did, ann in extr.items():
        write(args.out / "extraktion" / f"{did}.json", json.dumps(ann, ensure_ascii=False, indent=2) + "\n")

    counts = {}
    for split in ("development", "test"):
        anns = [a for a in extr.values() if a["split"] == split]
        counts[split] = {"documents": len(anns), "fields": {
            f: {"present": sum(a["fields"][f]["review_status"] == "present" for a in anns),
                "not_stated": sum(a["fields"][f]["review_status"] == "not_stated" for a in anns),
                "spans": sum(len(a["fields"][f]["values"]) for a in anns)}
            for f in MAPPING.values()}}
    manifest = {
        "dataset": "cuad", "version": VERSION,
        "source": {"repo": REPO, "revision": REVISION, "path": SOURCE_PATH, "sha256": SOURCE_SHA256},
        "license": "CC BY 4.0", "schema_version": "1.0.0", "mapping": MAPPING,
        "selection": {"method": "lowest-sha256", "domain": SELECTION_DOMAIN.decode("utf-8").rstrip("\0") + "\\0",
                      "tie_breaker": "title lexicographic", "source_contracts": len(titles),
                      "development": DEV_COUNT, "test": TEST_COUNT,
                      "contracts": [{"doc_id": r["doc_id"], "title": r["title"],
                                     "split": r["source_metadata"]["split"]} for r in rows]},
        "documents": len(rows), "counts": counts,
        "evaluation": {"decision": "E34 (2026-11-10)", "granularity": "span",
                       "normalized_values": False,
                       "hit": "at least 50% of the predicted characters inside a gold span of the same field",
                       "organization_name_name_match": "NFKC, collapsed whitespace, lowercase; recall per distinct name"},
        "output_sha256": {"corpus.jsonl": sha256_file(args.out / "corpus.jsonl")},
    }
    write(args.out / "manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"documents": len(rows), **{s: c["documents"] for s, c in counts.items()}}))


if __name__ == "__main__":
    main()
