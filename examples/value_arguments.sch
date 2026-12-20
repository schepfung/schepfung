let Entry = record { count: Integer32; };

let increment = function(value: Entry): Integer32 {
    let local: *Entry = value;
    local.count = local.count + 1;
    return local.count;
};

let overwrite = function(rows: Buffer<Entry>): Integer32 {
    rows[0] = Entry { count: 77 };
    return rows[0].count;
};

let update = function(rows: &Buffer<Entry>): Integer32 {
    rows[0] = Entry { count: 42 };
    return rows[0].count;
};

let rows = buffer<Entry>(1);
rows[0] = Entry { count: 21 };
print(increment(rows[0])); // 22
print(overwrite(rows));    // 77
print(rows[0].count);      // 21
print(update(&rows));      // 42
print(rows[0].count);      // 42
