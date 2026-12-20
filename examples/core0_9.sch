let Entry = record {
    count: Integer32;
    readyFlag: Boolean;
};

let update = function(entries: Buffer<Entry>): Integer32 {
    let previous = entries[0];
    entries[0] = Entry { readyFlag: true, count: previous.count + 1 };
    return entries[0].count;
};

let entries = buffer<Entry>(2);
entries[0] = Entry { count: 41, readyFlag: false };
let snapshot = entries[0];
update(entries);
print(entries[0].count);
print(entries[0].readyFlag);
print(snapshot.count);
