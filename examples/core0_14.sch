let Number = record { value: Integer32; };
let Empty = record { reserved: Integer32; };
let Result = Number | Empty;

let makeNumber = function(value: Integer32): Number {
    return Number { value: value };
};

let lookup = function(foundFlag: Boolean): Result {
    if foundFlag { return makeNumber(42); }
    return Empty { reserved: 0 };
};

let label = function(): Bytes {
    return b"found\n";
};

print(makeNumber(7).value);
match lookup(true) {
    Empty(empty) { print(empty.reserved); }
    Number(number) { print(number.value); }
}

let output = growBuffer<Integer32>();
appendBytes(&output, label());
let index: *Integer32 = 0;
while index < output.length {
    writeByte(output[index]);
    index = index + 1;
}
