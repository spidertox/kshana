# todo_api.ksh — real-world app example (v7.4.0): REST todo API with
# the kweb router, SQLite storage (parameterized queries), bearer-token
# auth middleware, JSON in/out, validation and proper status codes.
#
# Run:  TODO_TOKEN=secret kshana run examples/todo_api.ksh -- 8080
#       kshana run examples/todo_api.ksh -- 0 5 todo.db   (ephemeral
#       port, serve 5 requests, file-backed db; defaults: port 8080,
#       forever, :memory:)
# Try:  curl localhost:8080/health
#       curl -H "Authorization: Bearer secret" localhost:8080/todos
#       curl -X POST -H "Authorization: Bearer secret" \
#            -d '{"title":"chai piyo"}' localhost:8080/todos
#       curl -X POST -H "Authorization: Bearer secret" \
#            -d '{"done":true}' localhost:8080/todos/1/done
#       curl -X DELETE -H "Authorization: Bearer secret" \
#            localhost:8080/todos/1
# Routes: GET /health (public) · GET /todos · POST /todos {title}
#         GET /todos/:id · POST /todos/:id/done {done:bool}
#         DELETE /todos/:id        (all /todos* need the token;
#         TODO_TOKEN unset = auth disabled, local dev only)
# Concurrency: krservepool workers share one SQLite handle, so every
# handler takes todo_lock around db access (SQLite handle is not
# documented thread-safe through dlopen). Titles with tabs/newlines
# are rejected (sqlquery rows are tab-joined).
&"../stdlib/kweb.ksh"

todo_db:i:=-1
todo_lock:i:=-1
todo_token:s:=""

$todo_json(row:s):s{
f:=sp(row,"\t")
done:="false"
?f[2]=="1"{done:="true"}
^"{\"id\":"+f[0]+",\"title\":\""+jesc(f[1])+"\",\"done\":"+done+"}"
}
$todo_err(code:i,msg:s):s{
^krresp(code,"application/json","{\"error\":\""+jesc(msg)+"\"}")
}
$todo_find(id:s):s{
rows:=sqlqueryp(todo_db,"select id,title,done from todos where id=?",[id])
?|rows|==0{^""}
^rows[0]
}

%Health{tag:s}
$Health.handle(req:ms):s{
^krjson("{\"ok\":true,\"service\":\"todo\"}")
}
%ListTodos{tag:s}
$ListTodos.handle(req:ms):s{
lock(todo_lock)
rows:=sqlquery(todo_db,"select id,title,done from todos order by id")
unlock(todo_lock)
items:as:=[]
@r:rows{items<<todo_json(r)}
^krjson("{\"todos\":["+jn(items,",")+"]}")
}
%CreateTodo{tag:s}
$CreateTodo.handle(req:ms):s{
?!js(req["body"]){^todo_err(400,"body JSON nahi hai")}
title:=tr(jget(req["body"],"title"))
?title==""{^todo_err(400,"title khaali hai")}
?|title|>200{^todo_err(400,"title 200 chars se lamba hai")}
?has(title,"\t")||has(title,"\n"){^todo_err(400,"title mein tab/newline nahi chalega")}
lock(todo_lock)
okv:=sqlexecp(todo_db,"insert into todos(title,done) values(?,0)",[title])
row:=""
?okv{
ids:=sqlquery(todo_db,"select last_insert_rowid()")
row:=todo_find(ids[0])
}
unlock(todo_lock)
?!okv{^todo_err(500,"db error: "+sqlerr())}
^krresp(201,"application/json",todo_json(row))
}
%GetTodo{tag:s}
$GetTodo.handle(req:ms):s{
lock(todo_lock)
row:=todo_find(req["id"])
unlock(todo_lock)
?row==""{^todo_err(404,"todo nahi mila")}
^krjson(todo_json(row))
}
%DoneTodo{tag:s}
$DoneTodo.handle(req:ms):s{
done:="1"
?jget(req["body"],"done")=="false"{done:="0"}
lock(todo_lock)
row:=todo_find(req["id"])
?row!=""{sqlexecp(todo_db,"update todos set done=? where id=?",[done,req["id"]]);row:=todo_find(req["id"])}
unlock(todo_lock)
?row==""{^todo_err(404,"todo nahi mila")}
^krjson(todo_json(row))
}
%DeleteTodo{tag:s}
$DeleteTodo.handle(req:ms):s{
lock(todo_lock)
row:=todo_find(req["id"])
?row!=""{sqlexecp(todo_db,"delete from todos where id=?",[req["id"]])}
unlock(todo_lock)
?row==""{^todo_err(404,"todo nahi mila")}
^krresp(200,"application/json","{\"deleted\":"+req["id"]+"}")
}
%TodoAuth{tag:s}
$TodoAuth.before(req:ms):s{
?todo_token==""{^""}
?!pre(req["path"],"/todos"){^""}
?mget(req,"header:authorization","")!="Bearer "+todo_token{
^todo_err(401,"bearer token chahiye")
}
^""
}

a:=args()
port:=8080
?|a|>=1{port:=ti(a[0])}
maxconn:=-1
?|a|>=2{maxconn:=ti(a[1])}
dbpath:=":memory:"
?|a|>=3{dbpath:=a[2]}
todo_token:=env("TODO_TOKEN")
todo_db:=sqlopen(dbpath)
?todo_db<0{err("sqlite open fail: "+sqlerr());^^1}
sqlexec(todo_db,"create table if not exists todos(id integer primary key autoincrement,title text not null,done integer not null default 0)")
todo_lock:=lnew()
krget("/health",Health{"h"})
krget("/todos",ListTodos{"l"})
krpost("/todos",CreateTodo{"c"})
krget("/todos/:id",GetTodo{"g"})
krpost("/todos/:id/done",DoneTodo{"d"})
krroute("DELETE","/todos/:id",DeleteTodo{"x"})
kruse(TodoAuth{"a"})
srv:=tcplisten(port)
?srv<0{err("listen fail: "+tcperr());^^1}
!"listening "+ts(tcpport(srv))
out("")
!"served "+ts(krservepoolfd(srv,maxconn,4))
sqlclose(todo_db)
