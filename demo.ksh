# Kshana demo
kaam fib(n):
    agar n < 2:
        wapas n
    wapas fib(n-1) + fib(n-2)

bolo "Namaste Kshana!"
dohrao i in 1..10:
    bolo fib(i)

total = 0
dohrao i in 1..1000000:
    total = total + i
bolo total
