# Real-world examples (verified on v6.0.0)

Both programs pass `kshana check --canonical` and were run end-to-end with
the v6.0.0 binary; outputs below are the real outputs (dates/pids will
differ on your machine).

## `file-processor.ksh` — log/text file processing

Reads a file, counts lines/words/chars and `ERROR`/`WARN`/`INFO` lines,
finds the most frequent word (parallel arrays + `idx()`, since KSHANA has
no map/dict type yet), writes a report file and prints it. Missing input is
an error *value*, not a crash: message on stderr, exit 1.

```bash
kshana run file-processor.ksh                        # demo with sample log
kshana run file-processor.ksh -- input.log report.txt
```

Verified output (demo mode):

```text
no input given, wrote sample log to /tmp/kshana_demo.log
file: /tmp/kshana_demo.log
lines: 8
words: 28
chars: 168
ERROR: 2
WARN: 2
INFO: 4
unique words: 18
top word: info (4x)

report written to /tmp/kshana_report.txt
```

Also verified: a custom input (`hello world hello / KSHANA hello` →
`top word: hello (3x)`, 2 lines, 5 words) and a missing input
(`input not found: ...` on stderr, exit 1).

Limitations: whole file is read into memory (`fr()`), word splitting is
space-based with ASCII punctuation stripping, case folding is ASCII-only,
and word frequency is O(words × unique) via linear `idx()` — fine for
agent-sized logs, not a streaming log pipeline.

## `web-server.ksh` — static web server, honestly

**KSHANA v6.0.0 has an HTTP client (`hget`/`hpost`/`hcode` via curl) but no
socket/listen/accept builtin**, so a KSHANA program cannot accept TCP
connections or run request handlers itself. This program does everything
else in KSHANA — generates `index.html` + `status.json` (`fw()`/`jobj()`),
starts `python3 -m http.server` as a detached child via `sh()`, self-tests
over real HTTP with `hcode()`/`hget()` before reporting success, and prints
the exact stop command. The server keeps running after the program exits
because it is a separate process.

```bash
kshana run web-server.ksh                  # http://127.0.0.1:8080/
kshana run web-server.ksh -- 18096         # custom port
kshana run web-server.ksh -- 18096 /tmp/mysite
```

Verified output and external checks (port 18095):

```text
server up: http://127.0.0.1:18095/
pid: 27453  self-test: hcode=200, index contains KSHANA = sach
try:  curl http://127.0.0.1:18095/status.json
stop: kill 27453
```

```bash
curl http://127.0.0.1:18095/status.json
# {"status":"ok","date":"2026-12-20","port":18095,"server":"kshana+python3-http.server"}
curl -o /dev/null -w '%{http_code}\n' http://127.0.0.1:18095/nope   # 404
kill 27453   # then curl fails: connection refused (stopped)
```

Also verified: a non-numeric port is rejected (`port must be a number`,
exit 1) — important because the port is interpolated into a shell command.

Limitations: static files only, serving done by Python (requires `python3`
on PATH), binds `127.0.0.1` only, no TLS/auth/logging control, and no
dynamic routing until the language grows a socket builtin. A one-shot
`nc`-based responder is possible via `sh()` (pipe a hand-built HTTP response
into `nc -l`), but it serves exactly one request, blocks, and `nc` flags
differ across variants — the `python3 http.server` route above is the
reliable one today.
