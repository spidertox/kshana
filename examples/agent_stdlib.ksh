# v5.1 agent stdlib demo: JSON in, decide, JSON out (offline-safe).
resp:="{\"model\":\"x\",\"choices\":[{\"text\":\"done\"}],\"usage\":{\"tokens\":42}}"
!js(resp),jget(resp,"choices.0.text"),jnum(resp,"usage.tokens"),jkeys(resp)
!rxm(today(),"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"),sh("echo agent-ready")
out:=jobj(["status","tokens","date"],["ok",ts(ti(jnum(resp,"usage.tokens"))),today()])
!out,js(out)
# Real HTTP (needs curl + network): body:=hget("https://example.com")
# reply:=hpost("https://api.example.com/v1",out); code:=hcode("https://example.com")
