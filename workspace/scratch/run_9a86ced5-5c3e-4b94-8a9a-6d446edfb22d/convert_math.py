import re, io, sys

p = r'workspace/scratch/run_9a86ced5-5c3e-4b94-8a9a-6d446edfb22d/inputs/manuscript.md'
md = open(p, encoding='utf-8').read()

def latex_to_plain(m):
    s = m.group(1)
    # \frac{a}{b} -> (a)/(b)
    s = re.sub(r'\\frac\{([^{}]+)\}\{([^{}]+)\}', r'(\1)/(\2)', s)
    # \text{...} -> content
    s = re.sub(r'\\text\{([^{}]*)\}', r'\1', s)
    s = re.sub(r'\\mathcal\{([^{}]*)\}', r'\1', s)
    s = re.sub(r'\\mathbb\{([^{}]*)\}', r'\1', s)
    # hats/tilde/bars
    s = re.sub(r'\\hat\{([A-Za-z]+)\}', r'\1^', s)
    s = re.sub(r'\\tilde\{([A-Za-z]+)\}', r'\1~', s)
    s = re.sub(r'\\bar\{([A-Za-z]+)\}', r'\1bar', s)
    s = re.sub(r'\\overline\{([A-Za-z]+)\}', r'\1bar', s)
    # greek letters
    greek = {
        '\\sigma': 'σ', '\\mu': 'μ', '\\delta': 'δ', '\\lambda': 'λ', '\\gamma': 'γ',
        '\\omega': 'ω', '\\alpha': 'α', '\\beta': 'β', '\\pi': 'π', '\\Phi': 'Φ',
        '\\phi': 'φ', '\\Delta': 'Δ', '\\varepsilon': 'ε', '\\epsilon': 'ε',
        '\\rho': 'ρ', '\\tau': 'τ', '\\eta': 'η', '\\theta': 'θ', '\\Sigma': 'Σ',
        '\\Omega': 'Ω', '\\Gamma': 'Γ', '\\Lambda': 'Λ', '\\xi': 'ξ', '\\kappa': 'κ',
    }
    for k, v in greek.items():
        s = s.replace(k, v)
    # operators
    ops = {
        '\\sum': 'Σ', '\\sqrt': '√', '\\cdot': '·', '\\log': 'log', '\\exp': 'exp',
        '\\min': 'min', '\\max': 'max', '\\cup': '∪', '\\cap': '∩', '\\tanh': 'tanh',
        '\\leq': '≤', '\\geq': '≥', '\\neq': '≠', '\\rightarrow': '→', '\\to': '→',
        '\\approx': '≈', '\\propto': '∝', '\\argmax': 'argmax', '\\argmin': 'argmin',
        '\\forall': '∀', '\\exists': '∃', '\\in': '∈',
    }
    for k, v in ops.items():
        s = s.replace(k, v)
    # \| -> ‖
    s = s.replace('\\|', '‖')
    # sub/sup braces: _{...} -> _..., ^{...} -> ^...
    s = re.sub(r'_\{([^{}]+)\}', r'_\1', s)
    s = re.sub(r'\^\{([^{}]+)\}', r'^\1', s)
    # remove any remaining braces
    s = s.replace('{', '').replace('}', '')
    # collapse double spaces
    s = re.sub(r'  +', ' ', s)
    return '$' + s.strip() + '$'

# convert all $...$ (non-greedy, single-line, no nested $)
new = re.sub(r'\$([^$\n]+?)\$', latex_to_plain, md)
io.open(p, 'w', encoding='utf-8').write(new)
print('converted math; length', len(new))

# verify no stray {{ or }} outside citation tokens
probe = re.sub(r'\{\{cite:[A-Za-z][A-Za-z0-9_-]{0,63}\}\}', '', new)
probe = re.sub(r'\{\{paper:[A-Za-z][A-Za-z0-9_-]{0,63}\|[^{}|\r\n]+\}\}', '', probe)
stray = re.findall(r'\{\{|\}\}', probe)
print('stray {{ or }}:', len(stray))
