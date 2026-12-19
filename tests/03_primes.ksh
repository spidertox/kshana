# 100 tak prime numbers gino (trial division)
kaam prime_hai(n):
    agar n < 2:
        wapas jhooth
    d = 2
    jabtak d * d <= n:
        agar n % d == 0:
            wapas jhooth
        d += 1
    wapas sach

count = 0
dohrao i in 2..100:
    agar prime_hai(i):
        count += 1
bolo count
