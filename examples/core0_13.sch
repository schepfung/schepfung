let writePayload = function(output: &GrowBuffer<Integer32>, payload: Bytes): Integer32 {
    appendBytes(&output, payload);
    return payload.length;
};

let payload: Bytes = b"\0\xFF";
let output = growBuffer<Integer32>();
print(writePayload(&output, payload));
print(payload[0]);
print(payload[1]);

let index: *Integer32 = 0;
while index < output.length {
    writeByte(output[index]);
    index = index + 1;
}
