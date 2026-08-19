import json, re

p = r'workspace/scratch/run_9a86ced5-5c3e-4b94-8a9a-6d446edfb22d/captures/report/render_preview_v2.json'
d = json.load(open(p, encoding='utf-8'))
c = d['result']['content']
lines = c.split('\n')

print('rendered content len:', len(c))
print('manuscript_digest:', d['result'].get('manuscript_digest'))
print('=== ALL backslash-letter sequences in rendered output ===')
pat = re.compile(r'\\[A-Za-z]+')
total = 0
for i, ln in enumerate(lines, 1):
    for m in pat.finditer(ln):
        total += 1
        s = max(0, m.start() - 20)
        e = min(len(ln), m.end() + 20)
        print(f'L{i}: [{m.group()}] ...{ln[s:e]}...')
print('total backslash-letter sequences:', total)

# verify the 3 fixed spots
print()
print('=== verify fixed lines 49, 51, 79 ===')
for n in [49, 51, 79]:
    if n <= len(lines):
        ln = lines[n-1]
        # show the math segments
        for m in re.finditer(r'\$[^$]+\$', ln):
            print(f'L{n} math: {m.group()}')
