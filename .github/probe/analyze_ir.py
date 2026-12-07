"""Which upstream workspace functions does the root crate's LLVM IR pull in,
and from where? Entry points = functions of the middle/lower codeg crates
first reached from codeg_lib code (through std/tokio/tauri/... generics, not
through other upstream codeg functions). Each upstream-derived line is
attributed to the entry point whose BFS reaches it first."""
import re, sys, collections

ll, out = sys.argv[1], sys.argv[2]
NAME = r'("(?:[^"\\]|\\.)*"|[-a-zA-Z$._0-9]+)'
sym_re = re.compile('@' + NAME)
def_re = re.compile(r'^define [^@]*@' + NAME + r'\(')
glob_re = re.compile(r'^@' + NAME + r' = ')

defs = {}
edges = collections.defaultdict(set)
cur = None
n = 0
with open(ll, errors='replace') as f:
    for line in f:
        if cur is None:
            if line.startswith('define '):
                m = def_re.match(line)
                cur = m.group(1).strip('"')
                n = 0
            elif line.startswith('@'):
                m = glob_re.match(line)
                if m:
                    g = m.group(1).strip('"')
                    for r in sym_re.findall(line[m.end():]):
                        edges[g].add(r.strip('"'))
            continue
        if line.startswith('}'):
            defs[cur] = n
            cur = None
            continue
        n += 1
        if '@' in line:
            for r in sym_re.findall(line):
                edges[cur].add(r.strip('"'))

ESC = {'LT': '<', 'GT': '>', 'C': ',', 'RF': '&', 'BP': '*', 'SP': '@', 'LP': '(', 'RP': ')'}
def demangle(s):
    if not s.startswith('_ZN'):
        return s
    i, parts = 3, []
    while i < len(s) and s[i].isdigit():
        j = i
        while s[j].isdigit():
            j += 1
        k = int(s[i:j])
        parts.append(s[j:j + k])
        i = j + k
    if parts and re.fullmatch(r'h[0-9a-f]{16}', parts[-1]):
        parts = parts[:-1]
    def un(p):
        if p.startswith('_$'):
            p = p[1:]
        p = re.sub(r'\$u([0-9a-f]+)\$', lambda m: chr(int(m.group(1), 16)), p)
        p = re.sub(r'\$([A-Z]+)\$', lambda m: ESC.get(m.group(1), m.group(0)), p)
        return p.replace('..', '::')
    return '::'.join(un(p) for p in parts)

import subprocess
names = list(defs)
try:
    res = subprocess.run(['rustfilt'], input='\n'.join(names) + '\n', capture_output=True, text=True, check=True)
    outn = res.stdout.split('\n')
    dm = {d: outn[i] for i, d in enumerate(names)}
except Exception as e:
    print('rustfilt failed, legacy-only demangling:', e)
    dm = {d: demangle(d) for d in defs}
v0 = sum(1 for d in defs if d.startswith('_R'))
UP = re.compile(r'^<?(?:&(?:mut )?)?(codeg_(?:core|acp|work|harness|personal_agent|db_schema|protocol|base|history))::')
ROOT = re.compile(r'^<?(?:&(?:mut )?)?codeg_lib::')

total = sum(defs.values())
root_nodes = [d for d in defs if ROOT.match(dm[d])]
seen = set(root_nodes)
origin = {r: r for r in root_nodes}
q = collections.deque(root_nodes)
entry_callers = collections.defaultdict(set)
while q:
    x = q.popleft()
    for y in edges.get(x, ()):
        if y in defs and UP.match(dm[y]):
            entry_callers[y].add(origin[x])
            continue
        if (y in defs or y in edges) and y not in seen:
            seen.add(y)
            origin[y] = origin[x]
            q.append(y)
root_side = sum(defs.get(x, 0) for x in seen)

owner = {e: e for e in entry_callers}
q = collections.deque(entry_callers)
while q:
    x = q.popleft()
    for y in edges.get(x, ()):
        if (y in defs or y in edges) and y not in seen and y not in owner:
            owner[y] = owner[x]
            q.append(y)
attr = collections.Counter()
for x, e in owner.items():
    attr[e] += defs.get(x, 0)

def fn_of(name):
    return re.sub(r'(::\{\{closure\}\}|::\{closure#\d+\})+$', '', name)
by_fn = collections.Counter()
callers_by_fn = collections.defaultdict(set)
for e, v in attr.items():
    f = fn_of(dm[e])
    by_fn[f] += v
    for c in entry_callers[e]:
        cn = dm.get(c, c)
        callers_by_fn[f].add(re.sub(r'::\{(\{closure\}\}|closure#\d+\}).*', '', cn)[:140])

with open(out, 'w') as o:
    o.write(f'# total IR lines {total}; codeg_lib side (not via upstream entries) {root_side}; '
            f'upstream-derived {sum(attr.values())}; entries {len(entry_callers)} in {len(by_fn)} fns; v0 symbols {v0}\n')
    for f, v in by_fn.most_common():
        cs = sorted(callers_by_fn[f])
        o.write(f'{v}\t{f}\t{len(cs)}\t{" | ".join(cs[:4])}\n')
print(open(out).readline().strip())
