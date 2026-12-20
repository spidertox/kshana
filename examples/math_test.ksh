# Test framework demo (v6.8): kshana test examples/math_test.ksh
# $test_*() functions + assert/assertm; FAIL par ex() message milta hai.
$add(a:i,b:i):i{^a+b}
$test_add(){assert(add(2,3)==5);assertm(add(0,0)==0,"zero")}
$test_string(){assert("namaste"=="namaste")}
