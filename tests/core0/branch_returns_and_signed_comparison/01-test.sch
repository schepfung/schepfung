let max = function(a: Integer32, b: Integer32): Integer32 {
    if a > b {
        return a;
    } else {
        return b;
    }
};

print(max(-21, -42));
print(max(-42, -21));
