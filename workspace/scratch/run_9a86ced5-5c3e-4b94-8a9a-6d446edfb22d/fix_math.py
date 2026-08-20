import re

p = r'workspace/scratch/run_9a86ced5-5c3e-4b94-8a9a-6d446edfb22d/inputs/manuscript.md'
md = open(p, encoding='utf-8').read()

# Extract inline math spans $...$
i = 0
spans = []
while True:
    a = md.find('$', i)
    if a < 0:
        break
    b = md.find('$', a + 1)
    if b < 0:
        break
    spans.append(md[a:b + 1])
    i = b + 1

print('inline math spans:', len(spans))
problems = []
for s in spans:
    if '{{' in s or '}}' in s:
        problems.append(s)
for s in problems:
    print('PROBLEM SPAN:', s.encode('unicode_escape').decode('ascii'))

# Fix: replace p_{\text{teacher}} with p_\text{teacher} (drop outer subscript braces)
# This removes the adjacent }} . Apply only to the known problematic phrase.
before = md
md = md.replace(r'p_{\text{teacher}}', r'p_\text{teacher}')
print('replaced p_{\\text{teacher}}:', before != md)

# Re-scan after fix
i = 0
spans2 = []
while True:
    a = md.find('$', i)
    if a < 0:
        break
    b = md.find('$', a + 1)
    if b < 0:
        break
    spans2.append(md[a:b + 1])
    i = b + 1
problems2 = [s for s in spans2 if '{{' in s or '}}' in s]
print('problems after fix:', len(problems2))

# Final whole-document check after removing valid tokens
_CITATION_PLACEHOLDER = re.compile(r'\{\{cite:([A-Za-z][A-Za-z0-9_-]{0,63})\}\}')
_PAPER_NAVIGATION_PLACEHOLDER = re.compile(r'\{\{paper:([A-Za-z][A-Za-z0-9_-]{0,63})\|([^{}|\r\n]+)\}\}')
probe = _CITATION_PLACEHOLDER.sub('', md)
probe = _PAPER_NAVIGATION_PLACEHOLDER.sub('', probe)
print('remaining {{ in probe:', probe.count('{{'))
print('remaining }} in probe:', probe.count('}}'))

open(p, 'w', encoding='utf-8').write(md)
print('wrote fixed manuscript.md')
