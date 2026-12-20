let Empty = record { reserved: Integer32; };
let Number = record { value: Integer32; };
let Row = Empty | Number;

let read = function(rows: Buffer<Row>, index: Integer32): Integer32 {
    match rows[index] {
        Empty(empty) { return empty.reserved; }
        Number(number) { return number.value; }
    }
};

let rows = buffer<Row>(2, Empty { reserved: 0 });
rows[1] = Number { value: 42 };
print(read(rows, 0));
print(read(rows, 1));
