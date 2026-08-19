import json, re

p = r'workspace/scratch/run_9a86ced5-5c3e-4b94-8a9a-6d446edfb22d/captures/report/render_preview.json'
c = json.load(open(p, encoding='utf-8'))['result']['content']
lines = c.split('\n')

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

# also scan manuscript source for the same
print()
print('=== manuscript source backslash-letter sequences ===')
mp = r'workspace/scratch/run_9a86ced5-5c3e-4b94-8a9a-6d446edfb22d/inputs/manuscript.md'
md = open(mp, encoding='utf-8').read()
mlines = md.split('\n')
mtotal = 0
for i, ln in enumerate(mlines, 1):
    for m in pat.finditer(ln):
        mtotal += 1
        s = max(0, m.start() - 20)
        e = min(len(ln), m.end() + 20)
        print(f'L{i}: [{m.group()}] ...{ln[s:e]}...')
print('total in manuscript source:', mtotal)
