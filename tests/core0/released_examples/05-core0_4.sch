let number: *Integer32 = 0;
let total: *Integer32 = 0;

while true {
    number = number + 1;

    if number > 10 {
        break;
    }
    if number < 3 {
        continue;
    }

    total = total + number;
}

print(total);
