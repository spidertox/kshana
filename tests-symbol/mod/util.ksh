%User{name:s,age:i}
$adult(u:User):b{^u.age>=18}
$greet(u:User):s{^"hi "+u.name}
