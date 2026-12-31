let number: *Integer32 = 0;
let snapshot = number;
while number < 3 {
    let local: *Integer32 = 10;
    print(local = local + number);
    number = number + 1;
}
print(number);
print(snapshot);
