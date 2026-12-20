"""Versioned relation gold; no extraction-field-to-edge conversion or fuzzy lookup."""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = '1.0.0'


def span(text, literal):
    start = text.index(literal)
    return {'start': start, 'end': start + len(literal), 'text': literal}


def relation_id(source, typ, target, scope):
    key = json.dumps([source, typ, target, scope], sort_keys=True)
    return 'rel_' + hashlib.sha256(key.encode()).hexdigest()[:24]


def render(spec, item):
    """Render one structured event and its gold from the same assertion.

    No prose or evidence is accepted from scenario JSON. Relation types are a
    consequence of the operative action, never inferred from extraction labels.
    """
    assert spec['schema_version'] == '2.0.0', 'Unsupported scenario schema'
    assert len({d['key'] for d in spec['documents']}) == len(spec['documents']), 'Duplicate document key'
    assert len({d['identifier'] for d in spec['documents']}) == len(spec['documents']), 'Duplicate document identifier'
    action = item['action']
    assert action in {'initial', 'add', 'replace', 'draft', 'reference'}
    variant = item['template_variant']
    assert variant in (0, 1)
    parties, terms = spec['parties'], spec['terms']
    customer, provider = parties['customer'], parties['provider']
    clause = f"Clause {terms['clause_number']} ({terms['metric']})"
    annex = f"Annex {terms['annex_code']}"
    duty = f"{terms['report_frequency']} {terms['report_deliverable']}"
    metric = terms['metric']
    issue = dt.date.fromisoformat(item['issue_date'])
    effective = item.get('effective_date')
    if effective:
        assert issue <= dt.date.fromisoformat(effective), 'Execution after effective date'
    target, target_key = None, None
    if action != 'initial':
        selector = item['target']
        assert set(selector) in ({'key'}, {'external'}), 'Ambiguous target'
        if 'key' in selector:
            target_key = selector['key']
            candidates = [d for d in spec['documents'] if d['key'] == target_key]
            assert len(candidates) == 1 and target_key != item['key'], 'Invalid internal target'
            target_doc = candidates[0]
        else:
            target_doc = spec['external_targets'][selector['external']]
        target = target_doc['identifier']
        if effective:
            assert dt.date.fromisoformat(target_doc['effective_date']) < dt.date.fromisoformat(effective), 'Target not yet effective'
    scope = None
    if action in {'add', 'replace'}:
        kind = item['scope']
        scope = {'kind': kind, 'label': {'clause': clause, 'annex': annex, 'document': 'entire document'}[kind]}
    doc_type = {'initial': 'Service Agreement', 'add': 'Service Addendum',
                'replace': 'Replacement Agreement', 'draft': 'Discussion Draft',
                'reference': 'Archive Index'}[action]
    lines = [doc_type, f"Document identifier: {item['identifier']}",
             f"Issue date: {item['issue_date']}", '',
             f'Provider: {provider}', f'Customer: {customer}', '',
             f"Subject: {terms['service']}", '']
    baseline = (f"{provider} shall provide {terms['service']} to {customer}. "
                f"{clause}: {metric} shall be {terms['baseline_value']}. "
                f"{annex}: the Provider shall retain a service log and make it available to the Customer on request. "
                f"The Customer shall pay USD {terms['monthly_fee_usd']} per month, within 30 days of invoice.")
    assertion = None
    if action == 'initial':
        body = f"1. SERVICE AND PAYMENT\n{baseline}\n\n2. COMMENCEMENT\nThis agreement takes effect on {effective}. It is an initial agreement and does not replace an earlier contract."
    elif action in {'add', 'replace'}:
        label = scope['label']
        if action == 'add':
            assertion = [
                f"Effective {effective}, the parties add to {label} of {target} an obligation for the Provider to deliver the {duty} to the Customer. Existing obligations continue unchanged; this addendum does not replace them.",
                f"The parties supplement {label} of {target} from {effective}: the Provider shall submit the {duty} to the Customer. This duty is additional to all existing terms, which remain in force."
            ][variant]
            if scope['kind'] == 'document':
                assertion = [
                    f"With effect from {effective}, this addendum augments {target} across the entire document: the Provider shall deliver the {duty} to the Customer. All existing terms continue to apply.",
                    f"The parties agree on an additional reporting duty applicable to the entire document {target} from {effective}. The Provider shall submit the {duty} to the Customer; no existing term is displaced."
                ][variant]
        elif scope['kind'] == 'clause':
            assertion = [
                f"From {effective}, {clause} of {target} is deleted and replaced in full: {metric} shall be {terms['replacement_value']}. All provisions outside {clause} remain in force.",
                f"The parties replace {clause} of {target} in its entirety with effect from {effective}. The new commitment is {terms['replacement_value']} for {metric}; the rest of that agreement continues unchanged."
            ][variant]
        elif scope['kind'] == 'annex':
            assertion = [
                f"Effective {effective}, the whole of {annex} in {target} is superseded by this annex: the Provider shall deliver the {duty} to the Customer and retain each delivery record for one year. The remainder of the agreement is unaffected.",
                f"The parties substitute a new {annex} for the whole of {annex} in {target}, effective {effective}. The Provider shall deliver the {duty} to the Customer and retain each delivery record for one year. All terms outside this annex remain in force."
            ][variant]
        else:
            assertion = [
                f"This agreement takes effect on {effective} and supersedes {target} in its entirety (scope: entire document). No provision of that prior document continues in force.",
                f"With effect from {effective}, the parties replace the entire document {target} with this agreement. All prior terms of that document cease to apply."
            ][variant]
        body = '1. OPERATIVE TERMS\n' + assertion
        if action == 'replace' and scope['kind'] == 'document':
            body += (f"\n\n2. COMPLETE REPLACEMENT TERMS\n{provider} shall provide {terms['service']} to {customer}. "
                     f"The {metric} commitment is {terms['replacement_value']}. The Provider shall deliver the {duty} to the Customer. "
                     f"The Customer shall pay USD {terms['monthly_fee_usd']} monthly within 30 days of invoice. "
                     'Either party may terminate on 60 days written notice. These are the complete service, reporting, payment and termination terms; no terms are incorporated from the replaced document.')
        else:
            body += '\n\n2. IMPLEMENTATION\nThe Provider shall maintain delivery records for the obligations recorded in this instrument and supply them to the Customer on request. This instrument becomes binding upon execution by both parties.'
    elif action == 'draft':
        dt.date.fromisoformat(item['proposed_effective_date'])
        body = (f"UNSIGNED DISCUSSION DRAFT — NOT BINDING.\nFor procurement discussion only: if approved, this proposal would amend {clause} of {target} "
                f"and supersede {annex}. Proposed effective date: {item['proposed_effective_date']}. "
                f"Proposed commitment: {terms['replacement_value']}; reporting: {duty}. "
                'Neither party has accepted these terms. No amendment or replacement takes effect. Signature blocks are intentionally omitted.')
    else:
        body = (f"Archive reference only: {target}, {clause} and {annex}. "
                f"This index records the location of the executed {terms['service']} agreement in the joint contract register. "
                'It records no agreement to change or replace any obligation and is not a contractual instrument.')
    lines.append(body)
    if action not in {'draft', 'reference'}:
        lines += ['', 'SIGNATURES — executed copy',
                  f"For {provider}: {parties['provider_signer']}, authorised signatory, signed {item['issue_date']}",
                  f"For {customer}: {parties['customer_signer']}, authorised signatory, signed {item['issue_date']}"]
    text = '\n'.join(lines) + '\n'
    edges = []
    if assertion:
        typ = 'AMENDS' if action == 'add' else 'SUPERSEDES'
        # Locate nested evidence inside the rendered assertion, even when the same
        # date/identifier also occurs in a header or a signature block.
        start = text.index(assertion)
        def nested(literal):
            offset = start + assertion.index(literal)
            return [{'start': offset, 'end': offset + len(literal), 'text': literal}]
        edges.append(dict(type=typ, target_key=target_key, target_reference=target,
                          scope=scope, effective_date=effective, evidence=[span(text, assertion)],
                          target_evidence=nested(target), scope_evidence=nested(scope['label']),
                          date_evidence=nested(effective)))
    negative = {'initial': 'initial_agreement', 'draft': 'nonbinding_draft', 'reference': 'mere_reference'}
    note = {'initial': 'Standalone initial agreement; no earlier document is changed.',
            'add': 'Executed additional obligation; existing terms continue.',
            'replace': 'Executed explicit replacement of the stated scope only.',
            'draft': 'Unaccepted proposal expressly excludes binding changes.',
            'reference': 'Archive entry identifies a contract without changing it.'}[action]
    return dict(text=text, document_type=doc_type, relations=edges,
                status='positive' if edges else 'negative', review_note=note,
                **({'negative_class': negative[action]} if action in negative else {}))


def fixture_extraction(did, d, ids, extraction, spec):
    """Partially reviewed attribute gold; absence is deliberately not annotated.

    The relation fixtures do not claim exhaustive attribute review. In particular,
    dates in drafts are proposals, not agreed effective dates. Register all local
    parties without changing the legacy world or extraction semantics.
    """
    names = [spec['parties'][role] for role in ('customer', 'provider')]
    result = extraction(did, d, ids, {}, names, [], spec['split'])
    for field in result['fields'].values():
        if field['review_status'] == 'not_stated':
            field['review_status'] = 'unreviewed'
    return result


def extend(corpus, texte, extr, extraction, Doc, did_for, split_of):
    coverage = json.loads((ROOT / 'specs/relations/legacy-coverage.json').read_text(encoding='utf-8'))['documents']
    assert set(coverage) == {d['doc_id'] for d in corpus}, 'Legacy coverage must be exhaustive'
    rows = []
    for d in corpus:
        prov = d['source_metadata']['wipro_provenance']
        rows.append(dict(annotation_version=VERSION, source_doc_id=d['doc_id'],
                         family=prov['family'], split=split_of[prov['family']],
                         text_sha256=hashlib.sha256(d['text'].encode()).hexdigest(),
                         **coverage[d['doc_id']]))
    families = []
    for path in sorted((ROOT / 'specs/relations/families').glob('*.json')):
        spec = json.loads(path.read_text(encoding='utf-8'))
        family = spec['family']
        assert family not in split_of, 'Relation-only family collides with legacy family'
        split_of[family] = spec['split']
        families.append(family)
        ids = {d['key']: did_for(family, d['key']) for d in spec['documents']}
        for item in spec['documents']:
            did = ids[item['key']]
            rendered = render(spec, item)
            text = rendered['text']
            corpus.append(dict(doc_id=did, text=text, title=item['title'], source_uri=None,
                source_metadata={'source_type': 'google_drive', 'wipro_provenance': {
                    'dataset': 'redwood-contracts-ext', 'version': '0.6.0', 'synthetic': True,
                    'generator': 'template', 'family': family, 'key': item['key'],
                    'kind': 'relation_fixture', 'issue_date': item['issue_date']}}))
            texte[did] = text
            d = Doc(item['key'], 'relation_fixture', 'google_drive', item['issue_date'])
            d.lines = text.rstrip('\n').split('\n')
            d.fact('document_identifier', item['identifier'])
            d.fact('document_type', rendered['document_type'])
            d.fact('customer_name', spec['parties']['customer'])
            if item.get('effective_date'):
                d.fact('effective_date', item['effective_date'], precision='day')
            extr[did] = fixture_extraction(did, d, ids, extraction, spec)
            row = dict(annotation_version=VERSION, source_doc_id=did, family=family,
                split=spec['split'], text_sha256=hashlib.sha256(text.encode()).hexdigest(),
                status=rendered['status'], review_note=rendered['review_note'], relations=[])
            if 'negative_class' in rendered:
                row['negative_class'] = rendered['negative_class']
            for rel in rendered['relations']:
                target = ids[rel['target_key']] if rel['target_key'] is not None else None
                edge = dict(relation_id=relation_id(did, rel['type'], rel['target_reference'], rel['scope']),
                    type=rel['type'], direction='source_to_affected_target',
                    target_reference=rel['target_reference'], target_doc_id=target,
                    target_is_external=target is None, scope=rel['scope'],
                    effective_date=rel['effective_date'])
                for field in ('evidence', 'target_evidence', 'scope_evidence', 'date_evidence'):
                    edge[field] = rel[field]
                row['relations'].append(edge)
            rows.append(row)
    return rows, families


def validate(rows, corpus, split_of):
    """Return all structural/identity errors. Offsets are Python Unicode code points, end exclusive."""
    errors = []
    docs = {d['doc_id']: d for d in corpus}
    seen, edge_ids = set(), set()
    def need(condition, message):
        if not condition:
            errors.append(message)
    for row in rows:
        sid = row.get('source_doc_id')
        need(sid in docs and sid not in seen, f'{sid}: missing/duplicate source')
        seen.add(sid)
        if sid not in docs:
            continue
        text = docs[sid]['text']
        family = docs[sid]['source_metadata']['wipro_provenance']['family']
        need(row.get('annotation_version') == VERSION, f'{sid}: version')
        need(row.get('text_sha256') == hashlib.sha256(text.encode()).hexdigest(), f'{sid}: text hash')
        need(row.get('family') == family, f'{sid}: source family')
        need(row.get('split') == split_of.get(family), f'{sid}: source split')
        status, edges = row.get('status'), row.get('relations', [])
        need(status in {'positive', 'negative', 'unreviewed'}, f'{sid}: coverage status')
        need(bool(row.get('review_note')), f'{sid}: review note')
        need(bool(edges) == (status == 'positive'), f'{sid}: incomplete positive or edges on excluded document')
        need(len({e.get('type') for e in edges}) <= 1, f'{sid}: mutually exclusive types')
        for edge in edges:
            typ, ref, scope = edge.get('type'), edge.get('target_reference'), edge.get('scope', {})
            need(typ in {'AMENDS', 'SUPERSEDES'}, f'{sid}: type')
            need(edge.get('direction') == 'source_to_affected_target', f'{sid}: direction')
            need(isinstance(ref, str) and bool(ref.strip()), f'{sid}: target reference')
            need(scope.get('kind') in {'clause', 'annex', 'document'} and bool(scope.get('label')), f'{sid}: scope')
            eid = edge.get('relation_id')
            need(eid == relation_id(sid, typ, ref, scope) and eid not in edge_ids, f'{sid}: relation identity')
            edge_ids.add(eid)
            for name in ('evidence', 'target_evidence', 'scope_evidence', 'date_evidence'):
                spans = edge.get(name, [])
                need(bool(spans), f'{sid}: missing {name}')
                for s in spans:
                    a, b, literal = s.get('start'), s.get('end'), s.get('text')
                    valid = type(a) is int and type(b) is int and 0 <= a < b <= len(text)
                    need(valid and text[a:b] == literal, f'{sid}: invalid {name} offsets')
                    if name == 'target_evidence':
                        need(literal == ref, f'{sid}: target evidence mismatch')
                    if name == 'scope_evidence':
                        need(literal == scope.get('label'), f'{sid}: scope evidence mismatch')
                    if name == 'date_evidence':
                        need(literal == edge.get('effective_date'), f'{sid}: date evidence mismatch')
                    if name != 'evidence' and valid:
                        need(any(s['start'] >= e['start'] and s['end'] <= e['end'] for e in edge.get('evidence', [])), f'{sid}: evidence not in assertion')
            try:
                dt.date.fromisoformat(edge.get('effective_date', ''))
            except (ValueError, TypeError):
                errors.append(f'{sid}: invalid effective date')
            target = edge.get('target_doc_id')
            identifier_line = re.compile(r'^(?:Document identifier|Contract no\.|Order Form no\.|Amendment no\.): ' + re.escape(ref or '') + r'$' , re.MULTILINE)
            matches = [d for d in corpus if identifier_line.search(d['text'])]
            if edge.get('target_is_external') is True:
                need(target is None and not matches, f'{sid}: invented external corpus ID or unresolved internal target')
            else:
                need(edge.get('target_is_external') is False and target in docs and target != sid, f'{sid}: target ID/direction')
                need(len(matches) == 1 and matches[0]['doc_id'] == target, f'{sid}: incorrect target resolution')
                if target in docs:
                    tf = docs[target]['source_metadata']['wipro_provenance']['family']
                    need(tf == family, f'{sid}: cross-family target')
                    need(split_of.get(tf) == row['split'], f'{sid}: cross-split target')
    need(seen == set(docs), 'Document coverage mismatch')
    return errors


def summary(rows):
    result = {}
    for split in ('development', 'test'):
        rs = [r for r in rows if r['split'] == split]
        positives = [r for r in rs if r['status'] == 'positive']
        result[split] = dict(documents=len(rs), coverage=dict(Counter(r['status'] for r in rs)),
            positive_relations=dict(Counter(e['type'] for r in positives for e in r['relations'])),
            positive_documents={t: sum(any(e['type'] == t for e in r['relations']) for r in positives) for t in ('AMENDS', 'SUPERSEDES')},
            negative_classes=dict(Counter(r.get('negative_class') for r in rs if r['status'] == 'negative')),
            external_relations=sum(e['target_is_external'] for r in positives for e in r['relations']))
    return result
