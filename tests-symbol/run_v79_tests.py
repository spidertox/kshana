#!/usr/bin/env python3
"""v7.9 tests: tcprecvt timeout, kweb SSE streaming, binary
response, kr_readtimeout slowloris drop. Both compilers
(KSHANA_BIN set ho to self binary bhi)."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = [sys.executable, str(ROOT / "bootstrap" / "compiler.py")]
BIN = os.environ.get("KSHANA_BIN", "")
passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    print(f"{'PASS' if cond else 'FAIL'} {name}"
          + (f" {detail}" if not cond else ""))
    passed, failed = passed + bool(cond), failed + (not cond)


def prog(cmd, td, name, src):
    f = Path(td) / name
    f.write_text(src.replace("STDLIB", os.path.relpath(ROOT / "stdlib", td)))
    r = subprocess.run(cmd + ["run", str(f)], capture_output=True,
                       cwd=td, timeout=120)
    r.stdout = r.stdout.decode("latin1")
    r.stderr = r.stderr.decode("latin1")
    return r


STREAM = r'''
&"STDLIB/kweb.ksh"
%Events{n:ai}
$Events.next():s{self.n[0]+=1;?self.n[0]>3{^""}^krsse("tick "+ts(self.n[0]))}
%StreamH{d:i}
$StreamH.handle(req:ms):s{^krssestream(Events{[0]})}
%BinH{d:i}
$BinH.handle(req:ms):s{^krbytesresp(200,"application/octet-stream",[0,1,2,255,10,13])}
%TxtH{d:i}
$TxtH.handle(req:ms):s{^krtext("hello")}
krget("/events",StreamH{0})
krget("/bin",BinH{0})
krget("/txt",TxtH{0})
srv:=tcplisten(0)
port:=tcpport(srv)
$serve(x:i):i{^krservefd(srv,3)}
h:=spn(serve,0)
@path:["/events","/bin","/txt"]{
cli:=tcpconnect("127.0.0.1",port)
tcpsend(cli,"GET "+path+" HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n")
out:=""
~true{c:=tcprecvb(cli,8192);?|c|==0{!!}@b:c{out+=chr(b)}}
tcpclose(cli)
!"===",path,|out|
!out
}
!join(h)
'''

SLOW = r'''
&"STDLIB/kweb.ksh"
%TxtH{d:i}
$TxtH.handle(req:ms):s{^krtext("hello")}
krget("/txt",TxtH{0})
kr_readtimeout:=300
srv:=tcplisten(0)
port:=tcpport(srv)
$serve(x:i):i{^krservefd(srv,1)}
h:=spn(serve,0)
cli:=tcpconnect("127.0.0.1",port)
tcpsend(cli,"GET /txt HTTP/1.1\r\nHost: x")
t0:=clock()
r:=tcprecv(cli,8192)
!"dropped:",r=="",clock()-t0<2000
tcpclose(cli)
cli2:=tcpconnect("127.0.0.1",port)
tcpsend(cli2,"GET /txt HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n")
out:=""
~true{c:=tcprecv(cli2,8192);?|c|==0{!!}out+=c}
!"second ok:",has(out,"hello")
tcpclose(cli2)
!join(h)
'''

RECVT = r'''
srv:=tcplisten(0)
port:=tcpport(srv)
$serve(x:i):i{c:=tcpaccept(srv);slp(300);tcpsend(c,"late");tcpclose(c);^1}
h:=spn(serve,0)
cli:=tcpconnect("127.0.0.1",port)
t0:=clock()
r:=tcprecvt(cli,8192,100)
!"timeout:",r=="",tcperr(),clock()-t0<250
!"data:",tcprecvt(cli,8192,2000),tcperr()==""
tcpclose(cli)
!join(h)
'''


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    with tempfile.TemporaryDirectory() as td:
        for label, cmd in cmds:
            r = prog(cmd, td, "stream.ksh", STREAM)
            check(f"{label} kweb sse stream + binary + text",
                  r.returncode == 0
                  and "data: tick 1" in r.stdout
                  and "data: tick 3" in r.stdout
                  and "X-Kshana-" not in r.stdout
                  and "Content-Length: 6" in r.stdout
                  and "hello" in r.stdout
                  and r.stdout.rstrip().endswith("3"),
                  f"rc={r.returncode} out={r.stdout[:400]!r} err={r.stderr[:200]}")
            r = prog(cmd, td, "slow.ksh", SLOW)
            check(f"{label} kr_readtimeout slowloris drop",
                  "dropped: true true" in r.stdout
                  and "second ok: true" in r.stdout,
                  f"rc={r.returncode} out={r.stdout!r} err={r.stderr[:200]}")
            r = prog(cmd, td, "recvt.ksh", RECVT)
            check(f"{label} tcprecvt timeout then data",
                  "timeout: true timeout true" in r.stdout
                  and "data: late true" in r.stdout,
                  f"rc={r.returncode} out={r.stdout!r} err={r.stderr[:200]}")
            msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                              "method": "initialize", "params": {}})
            inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
            r = subprocess.run(cmd + ["lsp"], input=inp,
                               capture_output=True, text=True, timeout=60)
            check(f"{label} lsp initialize v8.39.0",
                  '"version":"8.39.0"' in r.stdout.replace(" ", ""),
                  f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
