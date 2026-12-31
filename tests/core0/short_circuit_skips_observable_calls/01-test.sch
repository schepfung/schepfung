let announce = function(): Boolean {
    let marker: Integer32 = 99;
    print(marker);
    return true;
};
print(false && announce());
print(true || announce());
print(true && announce());
