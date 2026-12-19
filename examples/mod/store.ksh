%Task{title:s,done:b,mins:i}
$label(t:Task):s{?t.done{^"[x] "+t.title}:{^"[ ] "+t.title}}
