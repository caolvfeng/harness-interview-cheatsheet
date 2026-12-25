# -*- coding: utf-8 -*-
import re, os, glob

BASE = r"D:\日常办公\harness-tutorial"
W = r"D:\日常办公\harness-tutorial\harness_comparison_tutorial\_work"

names = {
 'pi': ('pi_agent_tutorial',),
 'da': ('deepagents_tutorial',),
 'dsh': ('dsh_tutorial',),
 'oc': ('opencode_tutorial',),
 'df': ('deerflow_tutorial',),
 'codex': ('codex_cli_tutorial',),
 'hermes': ('hermes_agent_tutorial',),
}

for k,(d,) in names.items():
    t = open(os.path.join(W,'text_%s.txt'%k), encoding='utf-8').read()
    hits = {}
    for m in re.finditer(r'\b[0-9a-f]{7,40}\b', t):
        ctx = t[max(0,m.start()-50):m.end()+50].replace('\n',' ')
        low = ctx.lower()
        if ('commit' in low) or ('基线' in ctx) or ('锁定' in ctx) or ('版本' in ctx and '#' in ctx):
            hits.setdefault(ctx.strip()[:150], 0)
            hits[ctx.strip()[:150]] += 1
    print('='*12, k, len(hits))
    for h in sorted(hits, key=lambda x:-hits[x])[:10]:
        print('   ', h)
    # README
    rd = os.path.join(BASE, d, 'README.md')
    if os.path.exists(rd):
        rt = open(rd, encoding='utf-8', errors='ignore').read()
        print('   --- README head ---')
        for ln in rt.splitlines()[:40]:
            print('   |', ln[:160])