let Counter = record {
    count: Integer32;
    readyFlag: Boolean;
};

let advance = function(counter: &*Counter): Integer32 {
    (*counter).count = (*counter).count + 1;
    (*counter).readyFlag = true;
    return (*counter).count;
};

let forward = function(counter: &*Counter): Integer32 {
    return advance(counter);
};

let counter: *Counter = Counter { count: 40, readyFlag: false };
counter.count = 41;
let snapshot = counter;
forward(&counter);
print(counter.count);
print(counter.readyFlag);
print(snapshot.count);
