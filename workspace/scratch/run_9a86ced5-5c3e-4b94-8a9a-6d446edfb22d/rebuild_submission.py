import json

mp = r'workspace/scratch/run_9a86ced5-5c3e-4b94-8a9a-6d446edfb22d/inputs/manuscript.md'
jp = r'workspace/scratch/run_9a86ced5-5c3e-4b94-8a9a-6d446edfb22d/inputs/manuscript.json'

md = open(mp, encoding='utf-8').read()
old = json.load(open(jp, encoding='utf-8'))
citations = old['citations']

# sanity: verify citation tokens in markdown all have a matching citation entry
import re
tokens_in_md = set(re.findall(r'\{\{cite:([A-Za-z][A-Za-z0-9_-]{0,63})\}\}', md))
citation_ids = set(c['citation_id'] for c in citations)
missing = tokens_in_md - citation_ids
extra = citation_ids - tokens_in_md
print('cite tokens in md:', len(tokens_in_md))
print('citation entries:', len(citation_ids))
print('tokens without entry:', missing)
print('entries without token:', extra)

# sanity: verify every paper_ref in citations is a known paper (cross-check against delivery-view)
dv = json.load(open(r'workspace/scratch/run_9a86ced5-5c3e-4b94-8a9a-6d446edfb22d/captures/report/delivery_view_pre_blind.txt', encoding='utf-8'))
papers = dv['result']['papers']
# delivery-view papers use different key; find the ref field
print('sample paper keys:', list(papers[0].keys()))
known_refs = set()
for p in papers:
    for k in ('paper_ref', 'ref', 'id'):
        if k in p and p[k]:
            known_refs.add(p[k])
            break
print('known paper refs:', len(known_refs))
bad_refs = [c['paper_ref'] for c in citations if c['paper_ref'] not in known_refs]
print('citations with unknown paper_ref:', bad_refs)

new = {'markdown': md, 'citations': citations}
json.dump(new, open(jp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('rewrote manuscript.json; markdown len', len(md), 'citations', len(citations))
