let outer: *Integer32 = 0;
let total: *Integer32 = 0;
while outer < 3 {
    outer = outer + 1;
    let inner: *Integer32 = 0;
    while inner < 4 {
        inner = inner + 1;
        if inner < 2 { continue; }
        if inner > 2 { break; }
        total = total + outer * 10 + inner;
    }
    print(outer);
}
print(total);
