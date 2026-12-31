let fill = function(cells: Buffer, index: Integer32): Integer32 {
    return cells[index] = 42;
};
let forward = function(cells: Buffer): Integer32 {
    return fill(cells, 1);
};
let iteration: *Integer32 = 0;
while iteration < 2 {
    let cells = buffer(2);
    print(cells[1]);
    print(forward(cells));
    print(cells[1]);
    iteration = iteration + 1;
}
