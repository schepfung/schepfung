let byte: *Integer32 = readByte();
while byte >= 0 {
    if writeByte(byte) < 0 {
        fail();
    }
    byte = readByte();
}
if byte < -1 {
    writeErrorByte(33);
    writeErrorByte(10);
    fail();
}
