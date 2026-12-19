let number: *Integer32 = 1;
let total: *Integer32 = 0;

while number <= 10 {
    total = total + number;
    number = number + 1;
}

print(total);
