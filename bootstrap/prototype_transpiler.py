#!/usr/bin/env python3
"""Kshana - chhoti, tez computer language. Kshana code ko Python mein badal kar chalata hai."""
import sys, re, time

def transpile(src):
    out=[]
    for line in src.splitlines():
        s=line.strip()
        if not s or s.startswith('#'): continue
        indent=len(line)-len(line.lstrip())
        pad=' '*indent
        # bolo x  -> print(x)
        s=re.sub(r'^bolo\s+', 'print(', s)+(')' if s.startswith('bolo ') else '')
        # dohrao i in 1..10:  -> for i in range(1,11):
        m=re.match(r'dohrao\s+(\w+)\s+in\s+(\d+)\.\.(\d+)\s*:', s)
        if m: s=f"for {m.group(1)} in range({m.group(2)},{int(m.group(3))+1}):"
        s=s.replace('agar ','if ').replace('warna:','else:').replace('jabtak ','while ')
        s=re.sub(r'\bkaam\s+(\w+)\((.*?)\)\s*:', r'def \1(\2):', s)
        s=re.sub(r'\bwapas\s+', 'return ', s)
        out.append(pad+s)
    return '\n'.join(out)

if __name__=='__main__':
    src=open(sys.argv[1]).read()
    code=transpile(src)
    if '--show' in sys.argv: print(code); print('---')
    t=time.time(); exec(compile(code,sys.argv[1],'exec'),{}); print(f'[Kshana: {(time.time()-t)*1000:.1f} ms]')
