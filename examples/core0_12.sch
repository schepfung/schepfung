let Row = record { value: Integer32; };

let fill = function(rows: &GrowBuffer<Row>): Integer32 {
    let index: *Integer32 = 0;
    while index < 40 {
        append(&rows, Row { value: index + 1 });
        index = index + 1;
    }
    return rows.length;
};

let changeCopy = function(rows: GrowBuffer<Row>): Integer32 {
    rows[0] = Row { value: 99 };
    append(&rows, Row { value: 100 });
    return rows.length;
};

let rows = growBuffer<Row>();
print(fill(&rows));       // 40
print(changeCopy(rows));  // 41
print(rows.length);       // 40
print(rows[0].value);     // 1
print(rows[39].value);    // 40

let output = growBuffer<Integer32>();
appendBytes(&output, b"grown\n");
let index: *Integer32 = 0;
while index < output.length {
    writeByte(output[index]);
    index = index + 1;
}
