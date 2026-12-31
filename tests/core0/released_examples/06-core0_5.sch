let writeAnswer = function(cells: Buffer): Integer32 {
    return cells[1] = 42;
};

let cells = buffer(2);
writeAnswer(cells);
print(cells[1]);
