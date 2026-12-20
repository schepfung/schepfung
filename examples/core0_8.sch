let cells = buffer(21);
let end = copyBytes(cells, 0, b"27 / 10 = 2, rest 7\n");
let index: *Integer32 = 0;
while index < end {
    writeByte(cells[index]);
    index = index + 1;
}
let value: Integer32 = -27;
print(value / 10);
print(value % 10);
print(b'A');
