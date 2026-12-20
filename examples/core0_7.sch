let n: *Integer32 = 0;
let total: *Integer32 = 0;
while n != 4 {
    n = n + 1;
    if n == 3 {
        continue;
    }
    total = total + n;
}
print(total);
