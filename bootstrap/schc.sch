// Schepfung bootstrap compiler. See README.md for the arena layout.
let isEqual = function(a: Integer32, b: Integer32): Boolean {
    return !(a < b || a > b);
};

let errorNumber = function(value: Integer32): Integer32 {
    let digit: *Integer32 = value;
    let quotient: *Integer32 = 0;
    while digit >= 10 {
        digit = digit - 10;
        quotient = quotient + 1;
    }
    if quotient > 0 { errorNumber(quotient); }
    return writeErrorByte(48 + digit);
};

let reject = function(offset: Integer32, code: Integer32): Integer32 {
    errorNumber(offset);
    writeErrorByte(58);
    errorNumber(code);
    writeErrorByte(10);
    fail();
};

let isDigit = function(byte: Integer32): Boolean {
    return 48 <= byte && byte <= 57;
};

let isNameStart = function(byte: Integer32): Boolean {
    return (65 <= byte && byte <= 90) || (97 <= byte && byte <= 122) || isEqual(byte, 95);
};

let byteAt = function(mem: Buffer, offset: Integer32): Integer32 {
    if offset >= mem[0] { return -1; }
    return mem[32 + offset];
};

let loadSource = function(mem: Buffer): Integer32 {
    let byte: *Integer32 = readByte();
    while byte >= 0 {
        if mem[0] >= 131072 { reject(mem[0], 1); }
        mem[32 + mem[0]] = byte;
        mem[0] = mem[0] + 1;
        byte = readByte();
    }
    if byte < -1 { reject(mem[0], 2); }
    return 0;
};

let classifyName = function(mem: Buffer, start: Integer32, size: Integer32): Integer32 {
    // let
    if isEqual(size, 3)
        && isEqual(byteAt(mem, start + 0), 108)
        && isEqual(byteAt(mem, start + 1), 101)
        && isEqual(byteAt(mem, start + 2), 116) {
        return 259;
    }
    // function
    if isEqual(size, 8)
        && isEqual(byteAt(mem, start + 0), 102)
        && isEqual(byteAt(mem, start + 1), 117)
        && isEqual(byteAt(mem, start + 2), 110)
        && isEqual(byteAt(mem, start + 3), 99)
        && isEqual(byteAt(mem, start + 4), 116)
        && isEqual(byteAt(mem, start + 5), 105)
        && isEqual(byteAt(mem, start + 6), 111)
        && isEqual(byteAt(mem, start + 7), 110) {
        return 260;
    }
    // return
    if isEqual(size, 6)
        && isEqual(byteAt(mem, start + 0), 114)
        && isEqual(byteAt(mem, start + 1), 101)
        && isEqual(byteAt(mem, start + 2), 116)
        && isEqual(byteAt(mem, start + 3), 117)
        && isEqual(byteAt(mem, start + 4), 114)
        && isEqual(byteAt(mem, start + 5), 110) {
        return 261;
    }
    // if
    if isEqual(size, 2)
        && isEqual(byteAt(mem, start + 0), 105)
        && isEqual(byteAt(mem, start + 1), 102) {
        return 262;
    }
    // else
    if isEqual(size, 4)
        && isEqual(byteAt(mem, start + 0), 101)
        && isEqual(byteAt(mem, start + 1), 108)
        && isEqual(byteAt(mem, start + 2), 115)
        && isEqual(byteAt(mem, start + 3), 101) {
        return 263;
    }
    // while
    if isEqual(size, 5)
        && isEqual(byteAt(mem, start + 0), 119)
        && isEqual(byteAt(mem, start + 1), 104)
        && isEqual(byteAt(mem, start + 2), 105)
        && isEqual(byteAt(mem, start + 3), 108)
        && isEqual(byteAt(mem, start + 4), 101) {
        return 264;
    }
    // break
    if isEqual(size, 5)
        && isEqual(byteAt(mem, start + 0), 98)
        && isEqual(byteAt(mem, start + 1), 114)
        && isEqual(byteAt(mem, start + 2), 101)
        && isEqual(byteAt(mem, start + 3), 97)
        && isEqual(byteAt(mem, start + 4), 107) {
        return 265;
    }
    // continue
    if isEqual(size, 8)
        && isEqual(byteAt(mem, start + 0), 99)
        && isEqual(byteAt(mem, start + 1), 111)
        && isEqual(byteAt(mem, start + 2), 110)
        && isEqual(byteAt(mem, start + 3), 116)
        && isEqual(byteAt(mem, start + 4), 105)
        && isEqual(byteAt(mem, start + 5), 110)
        && isEqual(byteAt(mem, start + 6), 117)
        && isEqual(byteAt(mem, start + 7), 101) {
        return 266;
    }
    // true
    if isEqual(size, 4)
        && isEqual(byteAt(mem, start + 0), 116)
        && isEqual(byteAt(mem, start + 1), 114)
        && isEqual(byteAt(mem, start + 2), 117)
        && isEqual(byteAt(mem, start + 3), 101) {
        return 267;
    }
    // false
    if isEqual(size, 5)
        && isEqual(byteAt(mem, start + 0), 102)
        && isEqual(byteAt(mem, start + 1), 97)
        && isEqual(byteAt(mem, start + 2), 108)
        && isEqual(byteAt(mem, start + 3), 115)
        && isEqual(byteAt(mem, start + 4), 101) {
        return 268;
    }
    // Integer32
    if isEqual(size, 9)
        && isEqual(byteAt(mem, start + 0), 73)
        && isEqual(byteAt(mem, start + 1), 110)
        && isEqual(byteAt(mem, start + 2), 116)
        && isEqual(byteAt(mem, start + 3), 101)
        && isEqual(byteAt(mem, start + 4), 103)
        && isEqual(byteAt(mem, start + 5), 101)
        && isEqual(byteAt(mem, start + 6), 114)
        && isEqual(byteAt(mem, start + 7), 51)
        && isEqual(byteAt(mem, start + 8), 50) {
        return 269;
    }
    // Boolean
    if isEqual(size, 7)
        && isEqual(byteAt(mem, start + 0), 66)
        && isEqual(byteAt(mem, start + 1), 111)
        && isEqual(byteAt(mem, start + 2), 111)
        && isEqual(byteAt(mem, start + 3), 108)
        && isEqual(byteAt(mem, start + 4), 101)
        && isEqual(byteAt(mem, start + 5), 97)
        && isEqual(byteAt(mem, start + 6), 110) {
        return 270;
    }
    // print
    if isEqual(size, 5)
        && isEqual(byteAt(mem, start + 0), 112)
        && isEqual(byteAt(mem, start + 1), 114)
        && isEqual(byteAt(mem, start + 2), 105)
        && isEqual(byteAt(mem, start + 3), 110)
        && isEqual(byteAt(mem, start + 4), 116) {
        return 271;
    }
    // buffer
    if isEqual(size, 6)
        && isEqual(byteAt(mem, start + 0), 98)
        && isEqual(byteAt(mem, start + 1), 117)
        && isEqual(byteAt(mem, start + 2), 102)
        && isEqual(byteAt(mem, start + 3), 102)
        && isEqual(byteAt(mem, start + 4), 101)
        && isEqual(byteAt(mem, start + 5), 114) {
        return 272;
    }
    // readByte
    if isEqual(size, 8)
        && isEqual(byteAt(mem, start + 0), 114)
        && isEqual(byteAt(mem, start + 1), 101)
        && isEqual(byteAt(mem, start + 2), 97)
        && isEqual(byteAt(mem, start + 3), 100)
        && isEqual(byteAt(mem, start + 4), 66)
        && isEqual(byteAt(mem, start + 5), 121)
        && isEqual(byteAt(mem, start + 6), 116)
        && isEqual(byteAt(mem, start + 7), 101) {
        return 273;
    }
    // writeByte
    if isEqual(size, 9)
        && isEqual(byteAt(mem, start + 0), 119)
        && isEqual(byteAt(mem, start + 1), 114)
        && isEqual(byteAt(mem, start + 2), 105)
        && isEqual(byteAt(mem, start + 3), 116)
        && isEqual(byteAt(mem, start + 4), 101)
        && isEqual(byteAt(mem, start + 5), 66)
        && isEqual(byteAt(mem, start + 6), 121)
        && isEqual(byteAt(mem, start + 7), 116)
        && isEqual(byteAt(mem, start + 8), 101) {
        return 274;
    }
    // Buffer
    if isEqual(size, 6)
        && isEqual(byteAt(mem, start + 0), 66)
        && isEqual(byteAt(mem, start + 1), 117)
        && isEqual(byteAt(mem, start + 2), 102)
        && isEqual(byteAt(mem, start + 3), 102)
        && isEqual(byteAt(mem, start + 4), 101)
        && isEqual(byteAt(mem, start + 5), 114) {
        return 279;
    }
    // writeErrorByte
    if isEqual(size, 14)
        && isEqual(byteAt(mem, start + 0), 119)
        && isEqual(byteAt(mem, start + 1), 114)
        && isEqual(byteAt(mem, start + 2), 105)
        && isEqual(byteAt(mem, start + 3), 116)
        && isEqual(byteAt(mem, start + 4), 101)
        && isEqual(byteAt(mem, start + 5), 69)
        && isEqual(byteAt(mem, start + 6), 114)
        && isEqual(byteAt(mem, start + 7), 114)
        && isEqual(byteAt(mem, start + 8), 111)
        && isEqual(byteAt(mem, start + 9), 114)
        && isEqual(byteAt(mem, start + 10), 66)
        && isEqual(byteAt(mem, start + 11), 121)
        && isEqual(byteAt(mem, start + 12), 116)
        && isEqual(byteAt(mem, start + 13), 101) {
        return 280;
    }
    // fail
    if isEqual(size, 4)
        && isEqual(byteAt(mem, start + 0), 102)
        && isEqual(byteAt(mem, start + 1), 97)
        && isEqual(byteAt(mem, start + 2), 105)
        && isEqual(byteAt(mem, start + 3), 108) {
        return 281;
    }
    return 257;
};

let punctuation = function(byte: Integer32, next: Integer32): Integer32 {
    if isEqual(byte, 38) && isEqual(next, 38) { return 275; }
    if isEqual(byte, 124) && isEqual(next, 124) { return 276; }
    if isEqual(byte, 60) && isEqual(next, 61) { return 277; }
    if isEqual(byte, 62) && isEqual(next, 61) { return 278; }
    if isEqual(byte, 61) && isEqual(next, 61) { return 282; }
    if isEqual(byte, 33) && isEqual(next, 61) { return 283; }
    if (40 <= byte && byte <= 45)
        || (58 <= byte && byte <= 62) || isEqual(byte, 33)
        || isEqual(byte, 91) || isEqual(byte, 93) || isEqual(byte, 123) || isEqual(byte, 125) {
        return byte;
    }
    return 0;
};

let tokenize = function(mem: Buffer): Integer32 {
    let offset: *Integer32 = 0;
    let slot: *Integer32 = 131104;
    while true {
        let byte = byteAt(mem, offset);
        let next = byteAt(mem, offset + 1);
        if isEqual(byte, 32) || (9 <= byte && byte <= 13) {
            offset = offset + 1;
            continue;
        }
        if isEqual(byte, 47) && isEqual(next, 47) {
            offset = offset + 2;
            while offset < mem[0] && !isEqual(byteAt(mem, offset), 10) {
                offset = offset + 1;
            }
            continue;
        }
        let start = offset;
        let kind: *Integer32 = 256;
        if isDigit(byte) {
            while isDigit(byteAt(mem, offset)) { offset = offset + 1; }
            kind = 258;
        } else {
            if isNameStart(byte) {
                offset = offset + 1;
                while isNameStart(byteAt(mem, offset)) || isDigit(byteAt(mem, offset)) {
                    offset = offset + 1;
                }
                kind = classifyName(mem, start, offset - start);
            } else {
                if byte >= 0 {
                    kind = punctuation(byte, next);
                    if isEqual(kind, 0) { reject(start, 3); }
                    offset = offset + 1;
                    if (275 <= kind && kind <= 278) || (282 <= kind && kind <= 283) { offset = offset + 1; }
                }
            }
        }
        if slot + 3 > 262144 { reject(start, 1); }
        mem[slot] = kind;
        mem[slot + 1] = start;
        mem[slot + 2] = offset - start;
        if isEqual(kind, 256) { return slot; }
        slot = slot + 3;
    }
};

let current = function(mem: Buffer): Integer32 {
    return mem[mem[1]];
};

let advance = function(mem: Buffer): Integer32 {
    let token = mem[1];
    mem[1] = token + 3;
    return token;
};

let accept = function(mem: Buffer, kind: Integer32): Integer32 {
    if isEqual(current(mem), kind) { return advance(mem); }
    return 0;
};

let expect = function(mem: Buffer, kind: Integer32): Integer32 {
    let token = accept(mem, kind);
    if isEqual(token, 0) { reject(mem[mem[1] + 1], 4); }
    return token;
};

let expectType = function(mem: Buffer, bufferFlag: Boolean): Integer32 {
    let kind = current(mem);
    if isEqual(kind, 269) || isEqual(kind, 270) || (bufferFlag && isEqual(kind, 279)) {
        advance(mem);
        return kind;
    }
    reject(mem[mem[1] + 1], 4);
    return 0;
};

let addNode = function(mem: Buffer, kind: Integer32, token: Integer32,
        first: Integer32, second: Integer32, third: Integer32): Integer32 {
    let slot = mem[2];
    if slot + 6 > 524288 { reject(mem[token + 1], 1); }
    mem[slot] = kind;
    mem[slot + 1] = token;
    mem[slot + 2] = first;
    mem[slot + 3] = second;
    mem[slot + 4] = third;
    mem[slot + 5] = 0;
    mem[2] = slot + 6;
    return slot;
};

let appendNode = function(mem: Buffer, head: Integer32, tail: Integer32, node: Integer32): Integer32 {
    if tail > 0 {
        mem[tail + 5] = node;
        return head;
    }
    return node;
};

let precedence = function(kind: Integer32): Integer32 {
    if isEqual(kind, 61) { return 1; }
    if isEqual(kind, 276) { return 2; }
    if isEqual(kind, 275) { return 3; }
    if isEqual(kind, 60) || isEqual(kind, 62) || isEqual(kind, 277) || isEqual(kind, 278)
        || isEqual(kind, 282) || isEqual(kind, 283) { return 4; }
    if isEqual(kind, 43) || isEqual(kind, 45) { return 5; }
    if isEqual(kind, 42) { return 6; }
    return 0;
};

let parseExpression = function(mem: Buffer, minimum: Integer32, depth: Integer32): Integer32 {
    let token = mem[1];
    let kind = current(mem);
    if depth >= 128 { reject(mem[token + 1], 1); }
    let left: *Integer32 = 0;
    if isEqual(kind, 33) || isEqual(kind, 45) {
        advance(mem);
        left = addNode(mem, 1002, token, parseExpression(mem, 7, depth + 1), 0, 0);
    } else {
        if accept(mem, 40) > 0 {
            left = parseExpression(mem, 1, depth + 1);
            expect(mem, 41);
        } else {
            let nameFlag = isEqual(kind, 257) || (271 <= kind && kind <= 274)
                || isEqual(kind, 280) || isEqual(kind, 281);
            if !(nameFlag || isEqual(kind, 258) || isEqual(kind, 267) || isEqual(kind, 268)) {
                reject(mem[token + 1], 4);
            }
            advance(mem);
            if nameFlag && accept(mem, 40) > 0 {
                let head: *Integer32 = 0;
                let tail: *Integer32 = 0;
                if !isEqual(current(mem), 41) {
                    while true {
                        let argument = parseExpression(mem, 1, depth + 1);
                        head = appendNode(mem, head, tail, argument);
                        tail = argument;
                        if isEqual(accept(mem, 44), 0) { break; }
                    }
                }
                expect(mem, 41);
                left = addNode(mem, 1004, token, head, 0, 0);
            } else {
                left = addNode(mem, 1001, token, 0, 0, 0);
            }
        }
        while isEqual(current(mem), 91) {
            let bracket = advance(mem);
            let index = parseExpression(mem, 1, depth + 1);
            expect(mem, 93);
            left = addNode(mem, 1005, bracket, left, index, 0);
        }
    }
    while precedence(current(mem)) >= minimum {
        let operator = advance(mem);
        let power = precedence(mem[operator]);
        let rightMinimum: *Integer32 = power + 1;
        if isEqual(mem[operator], 61) { rightMinimum = power; }
        let right = parseExpression(mem, rightMinimum, depth + 1);
        left = addNode(mem, 1003, operator, left, right, 0);
    }
    return left;
};

let parseStatement = function(mem: Buffer, mode: Integer32, depth: Integer32): Integer32 {
    // mode 0 is a top-level statement, 1 a nested statement, 2 a required block.
    let token = mem[1];
    let kind = current(mem);
    if depth >= 128 { reject(mem[token + 1], 1); }
    if isEqual(mode, 2) {
        expect(mem, 123);
        let head: *Integer32 = 0;
        let tail: *Integer32 = 0;
        while !isEqual(current(mem), 125) && !isEqual(current(mem), 256) {
            let statement = parseStatement(mem, 1, depth + 1);
            head = appendNode(mem, head, tail, statement);
            tail = statement;
        }
        expect(mem, 125);
        return addNode(mem, 1010, token, head, 0, 0);
    }
    if isEqual(kind, 262) || isEqual(kind, 264) {
        advance(mem);
        let condition = parseExpression(mem, 1, 0);
        let body = parseStatement(mem, 2, depth + 1);
        let alternate: *Integer32 = 0;
        if isEqual(kind, 262) && accept(mem, 263) > 0 {
            alternate = parseStatement(mem, 2, depth + 1);
        }
        return addNode(mem, kind, token, condition, body, alternate);
    }
    if isEqual(kind, 265) || isEqual(kind, 266) {
        advance(mem);
        expect(mem, 59);
        return addNode(mem, kind, token, 0, 0, 0);
    }
    if accept(mem, 259) > 0 {
        let name = expect(mem, 257);
        let annotation: *Integer32 = 0;
        let bindingKind: *Integer32 = 259;
        if accept(mem, 58) > 0 {
            if accept(mem, 42) > 0 { bindingKind = 1011; }
            annotation = expectType(mem, false);
        }
        expect(mem, 61);
        if accept(mem, 260) > 0 {
            if mode > 0 || annotation > 0 { reject(mem[name + 1], 4); }
            expect(mem, 40);
            let head: *Integer32 = 0;
            let tail: *Integer32 = 0;
            if !isEqual(current(mem), 41) {
                while true {
                    let parameter = expect(mem, 257);
                    expect(mem, 58);
                    let parameterType = expectType(mem, true);
                    let node = addNode(mem, 1012, parameter, parameterType, 0, 0);
                    head = appendNode(mem, head, tail, node);
                    tail = node;
                    if isEqual(accept(mem, 44), 0) { break; }
                }
            }
            expect(mem, 41);
            expect(mem, 58);
            let result = expectType(mem, false);
            let body = parseStatement(mem, 2, depth + 1);
            expect(mem, 59);
            return addNode(mem, 260, name, head, result, body);
        }
        let initializer = parseExpression(mem, 1, 0);
        expect(mem, 59);
        return addNode(mem, bindingKind, name, annotation, initializer, 0);
    }
    if accept(mem, 261) > 0 {
        let result = parseExpression(mem, 1, 0);
        expect(mem, 59);
        return addNode(mem, 261, token, result, 0, 0);
    }
    let expression = parseExpression(mem, 1, 0);
    if !(isEqual(mem[expression], 1004)
            || (isEqual(mem[expression], 1003) && isEqual(mem[mem[expression + 1]], 61))) {
        reject(mem[token + 1], 4);
    }
    expect(mem, 59);
    return addNode(mem, 1013, token, expression, 0, 0);
};

let parseSource = function(mem: Buffer): Integer32 {
    let head: *Integer32 = 0;
    let tail: *Integer32 = 0;
    mem[1] = 131104;
    mem[2] = 262144;
    while !isEqual(current(mem), 256) {
        let node = parseStatement(mem, 0, 0);
        head = appendNode(mem, head, tail, node);
        tail = node;
    }
    return head;
};

let emitByte = function(mem: Buffer, byte: Integer32): Integer32 {
    let slot = mem[3];
    if slot >= 1048576 { reject(mem[0], 1); }
    mem[slot] = byte;
    mem[3] = slot + 1;
    return 0;
};

let emitText = function(mem: Buffer, first: Integer32, second: Integer32, third: Integer32): Integer32 {
    emitByte(mem, first);
    if second >= 0 { emitByte(mem, second); }
    if third >= 0 { emitByte(mem, third); }
    return 0;
};

let emitNumber = function(mem: Buffer, value: Integer32): Integer32 {
    // Work in the negative range so that the signed minimum fits.
    let rest: *Integer32 = value;
    if value < 0 { emitByte(mem, 45); }
    else { rest = 0 - value; }
    let power: *Integer32 = 1000000000;
    let started: *Integer32 = 0;
    while power > 0 {
        let digit: *Integer32 = 0;
        while rest <= 0 - power {
            rest = rest + power;
            digit = digit + 1;
        }
        if digit > 0 || started > 0 || isEqual(power, 1) {
            emitByte(mem, digit + 48);
            started = 1;
        }
        // Advance through the decimal powers without a division primitive.
        if isEqual(power, 1000000000) { power = 100000000; continue; }
        if isEqual(power, 100000000) { power = 10000000; continue; }
        if isEqual(power, 10000000) { power = 1000000; continue; }
        if isEqual(power, 1000000) { power = 100000; continue; }
        if isEqual(power, 100000) { power = 10000; continue; }
        if isEqual(power, 10000) { power = 1000; continue; }
        if isEqual(power, 1000) { power = 100; continue; }
        if isEqual(power, 100) { power = 10; continue; }
        if isEqual(power, 10) { power = 1; continue; }
        power = 0;
    }
    return 0;
};

let freshId = function(mem: Buffer): Integer32 {
    mem[4] = mem[4] + 1;
    return mem[4];
};

let emitRegister = function(mem: Buffer, id: Integer32): Integer32 {
    // LLVM: '%r'
    emitText(mem, 37, 114, -1);
    return emitNumber(mem, id);
};

let startInstruction = function(mem: Buffer): Integer32 {
    let id = freshId(mem);
    // LLVM: '  '
    emitText(mem, 32, 32, -1);
    emitRegister(mem, id);
    // LLVM: ' = '
    emitText(mem, 32, 61, 32);
    return id;
};

let emitLabel = function(mem: Buffer, id: Integer32): Integer32 {
    emitByte(mem, 76);
    emitNumber(mem, id);
    // LLVM: ':\n'
    emitText(mem, 58, 10, -1);
    mem[5] = id;
    return 0;
};

let emitLabelRef = function(mem: Buffer, id: Integer32): Integer32 {
    // LLVM: '%L'
    emitText(mem, 37, 76, -1);
    return emitNumber(mem, id);
};

let jump = function(mem: Buffer, id: Integer32): Integer32 {
    // LLVM: '  br label '
    emitText(mem, 32, 32, 98);
    emitText(mem, 114, 32, 108);
    emitText(mem, 97, 98, 101);
    emitText(mem, 108, 32, -1);
    emitLabelRef(mem, id);
    return emitByte(mem, 10);
};

let jumpIf = function(mem: Buffer, condition: Integer32, yes: Integer32, no: Integer32): Integer32 {
    let bit = startInstruction(mem);
    // LLVM: 'icmp ne i32 '
    emitText(mem, 105, 99, 109);
    emitText(mem, 112, 32, 110);
    emitText(mem, 101, 32, 105);
    emitText(mem, 51, 50, 32);
    emitRegister(mem, condition);
    // LLVM: ', 0\n  br i1 '
    emitText(mem, 44, 32, 48);
    emitText(mem, 10, 32, 32);
    emitText(mem, 98, 114, 32);
    emitText(mem, 105, 49, 32);
    emitRegister(mem, bit);
    // LLVM: ', label '
    emitText(mem, 44, 32, 108);
    emitText(mem, 97, 98, 101);
    emitText(mem, 108, 32, -1);
    emitLabelRef(mem, yes);
    // LLVM: ', label '
    emitText(mem, 44, 32, 108);
    emitText(mem, 97, 98, 101);
    emitText(mem, 108, 32, -1);
    emitLabelRef(mem, no);
    return emitByte(mem, 10);
};

let integerLiteral = function(mem: Buffer, token: Integer32, negativeFlag: Boolean): Integer32 {
    let start = mem[token + 1];
    let end = start + mem[token + 2];
    let position: *Integer32 = start;
    let result: *Integer32 = 0;
    let last: *Integer32 = 7;
    if negativeFlag { last = 8; }
    while position < end {
        let digit = byteAt(mem, position) - 48;
        if result < -214748364 || (isEqual(result, -214748364) && digit > last) {
            reject(start, 5);
        }
        result = result * 10 - digit;
        position = position + 1;
    }
    if negativeFlag { return result; }
    return 0 - result;
};

let emitConstant = function(mem: Buffer, value: Integer32): Integer32 {
    let id = startInstruction(mem);
    // LLVM: 'add i32 0, '
    emitText(mem, 97, 100, 100);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 48);
    emitText(mem, 44, 32, -1);
    emitNumber(mem, value);
    emitByte(mem, 10);
    return id;
};

let sameName = function(mem: Buffer, first: Integer32, second: Integer32): Boolean {
    let size = mem[first + 2];
    if !isEqual(size, mem[second + 2]) { return false; }
    let index: *Integer32 = 0;
    while index < size {
        if !isEqual(byteAt(mem, mem[first + 1] + index), byteAt(mem, mem[second + 1] + index)) {
            return false;
        }
        index = index + 1;
    }
    return true;
};

let bind = function(mem: Buffer, token: Integer32, typeCode: Integer32,
        pointer: Integer32, mutableFlag: Integer32): Integer32 {
    let slot = mem[6];
    if slot + 4 > 557056 { reject(mem[token + 1], 1); }
    mem[slot] = token;
    mem[slot + 1] = typeCode;
    mem[slot + 2] = pointer;
    mem[slot + 3] = mutableFlag;
    mem[6] = slot + 4;
    return slot;
};

let findBinding = function(mem: Buffer, token: Integer32): Integer32 {
    let slot: *Integer32 = mem[6] - 4;
    while slot >= 524288 {
        if sameName(mem, mem[slot], token) { return slot; }
        slot = slot - 4;
    }
    return 0;
};

let findFunction = function(mem: Buffer, token: Integer32): Integer32 {
    let node: *Integer32 = mem[7];
    let result: *Integer32 = 0;
    while node > 0 && node <= mem[8] {
        if isEqual(mem[node], 260) && sameName(mem, mem[node + 1], token) {
            result = node;
        }
        node = mem[node + 5];
    }
    return result;
};

let requireType = function(mem: Buffer, node: Integer32, expected: Integer32): Integer32 {
    if !isEqual(mem[node + 4], expected) { reject(mem[mem[node + 1] + 1], 6); }
    return 0;
};

let emitStore = function(mem: Buffer, value: Integer32, pointer: Integer32): Integer32 {
    // LLVM: '  store i32 '
    emitText(mem, 32, 32, 115);
    emitText(mem, 116, 111, 114);
    emitText(mem, 101, 32, 105);
    emitText(mem, 51, 50, 32);
    emitRegister(mem, value);
    // LLVM: ', ptr '
    emitText(mem, 44, 32, 112);
    emitText(mem, 116, 114, 32);
    emitRegister(mem, pointer);
    return emitByte(mem, 10);
};

let emitSlot = function(mem: Buffer, index: Integer32): Integer32 {
    let pointer = startInstruction(mem);
    // LLVM: 'getelementptr i32, ptr %slots, i32 '
    emitText(mem, 103, 101, 116);
    emitText(mem, 101, 108, 101);
    emitText(mem, 109, 101, 110);
    emitText(mem, 116, 112, 116);
    emitText(mem, 114, 32, 105);
    emitText(mem, 51, 50, 44);
    emitText(mem, 32, 112, 116);
    emitText(mem, 114, 32, 37);
    emitText(mem, 115, 108, 111);
    emitText(mem, 116, 115, 44);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, -1);
    emitNumber(mem, index - mem[13]);
    emitByte(mem, 10);
    return pointer;
};


let emitValueType = function(mem: Buffer, code: Integer32): Integer32 {
    if isEqual(code, 279) {
        // LLVM: 'ptr '
        emitText(mem, 112, 116, 114);
        emitText(mem, 32, -1, -1);
    } else {
        // LLVM: 'i32 '
        emitText(mem, 105, 51, 50);
        emitText(mem, 32, -1, -1);
    }
    return 0;
};

let emitBufferAddress = function(mem: Buffer, bufferId: Integer32, index: Integer32): Integer32 {
    let address = startInstruction(mem);
    // LLVM: 'call ptr @sch.buffer.address(ptr '
    emitText(mem, 99, 97, 108);
    emitText(mem, 108, 32, 112);
    emitText(mem, 116, 114, 32);
    emitText(mem, 64, 115, 99);
    emitText(mem, 104, 46, 98);
    emitText(mem, 117, 102, 102);
    emitText(mem, 101, 114, 46);
    emitText(mem, 97, 100, 100);
    emitText(mem, 114, 101, 115);
    emitText(mem, 115, 40, 112);
    emitText(mem, 116, 114, 32);
    emitRegister(mem, bufferId);
    // LLVM: ', i32 '
    emitText(mem, 44, 32, 105);
    emitText(mem, 51, 50, 32);
    emitRegister(mem, index);
    // LLVM: ')\n'
    emitText(mem, 41, 10, -1);
    return address;
};

let bufferCapacity = function(mem: Buffer, declaration: Integer32): Integer32 {
    let initializer = mem[declaration + 3];
    if !isEqual(mem[initializer], 1004) || !isEqual(mem[mem[initializer + 1]], 272) {
        return 0;
    }
    let argument = mem[initializer + 2];
    let offset = mem[mem[initializer + 1] + 1];
    if !isEqual(mem[declaration], 259) || mem[declaration + 2] > 0 || isEqual(argument, 0)
            || mem[argument + 5] > 0 || !isEqual(mem[argument], 1001)
            || !isEqual(mem[mem[argument + 1]], 258) { reject(offset, 6); }
    let size = integerLiteral(mem, mem[argument + 1], false);
    if size <= 0 || size > 1048576 { reject(offset, 5); }
    return size;
};

let emitExpression = function(mem: Buffer, node: Integer32, depth: Integer32): Integer32 {
    let category = mem[node];
    let token = mem[node + 1];
    let kind = mem[token];
    let first = mem[node + 2];
    let second = mem[node + 3];
    if depth >= 128 { reject(mem[token + 1], 1); }
    mem[node + 4] = 269;
    if isEqual(category, 1001) {
        if isEqual(kind, 258) { return emitConstant(mem, integerLiteral(mem, token, false)); }
        if isEqual(kind, 267) || isEqual(kind, 268) {
            mem[node + 4] = 270;
            if isEqual(kind, 267) { return emitConstant(mem, 1); }
            return emitConstant(mem, 0);
        }
        let binding = findBinding(mem, token);
        if isEqual(binding, 0) { reject(mem[token + 1], 7); }
        mem[node + 4] = mem[binding + 1];
        if isEqual(mem[node + 4], 279) { return mem[binding + 2]; }
        let id = startInstruction(mem);
        // LLVM: 'load i32, ptr '
        emitText(mem, 108, 111, 97);
        emitText(mem, 100, 32, 105);
        emitText(mem, 51, 50, 44);
        emitText(mem, 32, 112, 116);
        emitText(mem, 114, 32, -1);
        emitRegister(mem, mem[binding + 2]);
        emitByte(mem, 10);
        return id;
    }
    if isEqual(category, 1005) {
        let bufferId = emitExpression(mem, first, depth + 1);
        requireType(mem, first, 279);
        let index = emitExpression(mem, second, depth + 1);
        requireType(mem, second, 269);
        let address = emitBufferAddress(mem, bufferId, index);
        let value = startInstruction(mem);
        // LLVM: 'load i32, ptr '
        emitText(mem, 108, 111, 97);
        emitText(mem, 100, 32, 105);
        emitText(mem, 51, 50, 44);
        emitText(mem, 32, 112, 116);
        emitText(mem, 114, 32, -1);
        emitRegister(mem, address);
        emitByte(mem, 10);
        return value;
    }
    if isEqual(category, 1004) {
        if isEqual(kind, 272) || isEqual(kind, 281) { reject(mem[token + 1], 6); }
        if isEqual(kind, 273) {
            if first > 0 { reject(mem[token + 1], 6); }
            let id = startInstruction(mem);
            // LLVM: 'call i32 @sch.io.readByte()\n'
            emitText(mem, 99, 97, 108);
            emitText(mem, 108, 32, 105);
            emitText(mem, 51, 50, 32);
            emitText(mem, 64, 115, 99);
            emitText(mem, 104, 46, 105);
            emitText(mem, 111, 46, 114);
            emitText(mem, 101, 97, 100);
            emitText(mem, 66, 121, 116);
            emitText(mem, 101, 40, 41);
            emitText(mem, 10, -1, -1);
            return id;
        }
        if isEqual(kind, 274) || isEqual(kind, 280) {
            if isEqual(first, 0) || mem[first + 5] > 0 { reject(mem[token + 1], 6); }
            let value = emitExpression(mem, first, depth + 1);
            requireType(mem, first, 269);
            let id = startInstruction(mem);
            // LLVM: 'call i32 @sch.io.write(i32 '
            emitText(mem, 99, 97, 108);
            emitText(mem, 108, 32, 105);
            emitText(mem, 51, 50, 32);
            emitText(mem, 64, 115, 99);
            emitText(mem, 104, 46, 105);
            emitText(mem, 111, 46, 119);
            emitText(mem, 114, 105, 116);
            emitText(mem, 101, 40, 105);
            emitText(mem, 51, 50, 32);
            if isEqual(kind, 274) { emitByte(mem, 49); }
            else { emitByte(mem, 50); }
            // LLVM: ', i32 '
            emitText(mem, 44, 32, 105);
            emitText(mem, 51, 50, 32);
            emitRegister(mem, value);
            // LLVM: ')\n'
            emitText(mem, 41, 10, -1);
            return id;
        }
        if isEqual(kind, 271) {
            if isEqual(first, 0) || mem[first + 5] > 0 { reject(mem[token + 1], 6); }
            let value = emitExpression(mem, first, depth + 1);
            if isEqual(mem[first + 4], 0) || isEqual(mem[first + 4], 279) {
                reject(mem[token + 1], 6);
            }
            if isEqual(mem[first + 4], 270) {
                let bit = startInstruction(mem);
                // LLVM: 'icmp ne i32 '
                emitText(mem, 105, 99, 109);
                emitText(mem, 112, 32, 110);
                emitText(mem, 101, 32, 105);
                emitText(mem, 51, 50, 32);
                emitRegister(mem, value);
                // LLVM: ', 0\n'
                emitText(mem, 44, 32, 48);
                emitText(mem, 10, -1, -1);
                let stringId = startInstruction(mem);
                // LLVM: 'select i1 '
                emitText(mem, 115, 101, 108);
                emitText(mem, 101, 99, 116);
                emitText(mem, 32, 105, 49);
                emitText(mem, 32, -1, -1);
                emitRegister(mem, bit);
                // LLVM: ', ptr @.true, ptr @.false\n  call i32 @puts(ptr '
                emitText(mem, 44, 32, 112);
                emitText(mem, 116, 114, 32);
                emitText(mem, 64, 46, 116);
                emitText(mem, 114, 117, 101);
                emitText(mem, 44, 32, 112);
                emitText(mem, 116, 114, 32);
                emitText(mem, 64, 46, 102);
                emitText(mem, 97, 108, 115);
                emitText(mem, 101, 10, 32);
                emitText(mem, 32, 99, 97);
                emitText(mem, 108, 108, 32);
                emitText(mem, 105, 51, 50);
                emitText(mem, 32, 64, 112);
                emitText(mem, 117, 116, 115);
                emitText(mem, 40, 112, 116);
                emitText(mem, 114, 32, -1);
                emitRegister(mem, stringId);
                // LLVM: ')\n'
                emitText(mem, 41, 10, -1);
            } else {
                // LLVM: '  call i32 (ptr, ...) @printf(ptr @.fmt, i32 '
                emitText(mem, 32, 32, 99);
                emitText(mem, 97, 108, 108);
                emitText(mem, 32, 105, 51);
                emitText(mem, 50, 32, 40);
                emitText(mem, 112, 116, 114);
                emitText(mem, 44, 32, 46);
                emitText(mem, 46, 46, 41);
                emitText(mem, 32, 64, 112);
                emitText(mem, 114, 105, 110);
                emitText(mem, 116, 102, 40);
                emitText(mem, 112, 116, 114);
                emitText(mem, 32, 64, 46);
                emitText(mem, 102, 109, 116);
                emitText(mem, 44, 32, 105);
                emitText(mem, 51, 50, 32);
                emitRegister(mem, value);
                // LLVM: ')\n'
                emitText(mem, 41, 10, -1);
            }
            mem[node + 4] = 0;
            return 0;
        }
        let functionNode = findFunction(mem, token);
        if isEqual(functionNode, 0) || findBinding(mem, token) > 0 { reject(mem[token + 1], 7); }
        let parameter: *Integer32 = mem[functionNode + 2];
        let argument: *Integer32 = first;
        while argument > 0 && parameter > 0 {
            let value = emitExpression(mem, argument, depth + 1);
            requireType(mem, argument, mem[parameter + 2]);
            // The argument subtree has been emitted. Reuse its second payload
            // cell for the register needed by the call instruction.
            mem[argument + 3] = value;
            argument = mem[argument + 5];
            parameter = mem[parameter + 5];
        }
        if argument > 0 || parameter > 0 { reject(mem[token + 1], 6); }
        let id = startInstruction(mem);
        // LLVM: 'call i32 @f'
        emitText(mem, 99, 97, 108);
        emitText(mem, 108, 32, 105);
        emitText(mem, 51, 50, 32);
        emitText(mem, 64, 102, -1);
        emitNumber(mem, functionNode);
        emitByte(mem, 40);
        argument = first;
        while argument > 0 {
            if !isEqual(argument, first) {
                // LLVM: ', '
                emitText(mem, 44, 32, -1);
            }
            emitValueType(mem, mem[argument + 4]);
            emitRegister(mem, mem[argument + 3]);
            argument = mem[argument + 5];
        }
        // LLVM: ')\n'
        emitText(mem, 41, 10, -1);
        mem[node + 4] = mem[functionNode + 3];
        return id;
    }
    if isEqual(category, 1002) {
        let innerToken = mem[first + 1];
        if isEqual(kind, 45) && isEqual(mem[first], 1001) && isEqual(mem[innerToken], 258) {
            return emitConstant(mem, integerLiteral(mem, innerToken, true));
        }
        let value = emitExpression(mem, first, depth + 1);
        let id = startInstruction(mem);
        if isEqual(kind, 33) {
            requireType(mem, first, 270);
            mem[node + 4] = 270;
            // LLVM: 'xor i32 1, '
            emitText(mem, 120, 111, 114);
            emitText(mem, 32, 105, 51);
            emitText(mem, 50, 32, 49);
            emitText(mem, 44, 32, -1);
        } else {
            requireType(mem, first, 269);
            // LLVM: 'sub i32 0, '
            emitText(mem, 115, 117, 98);
            emitText(mem, 32, 105, 51);
            emitText(mem, 50, 32, 48);
            emitText(mem, 44, 32, -1);
        }
        emitRegister(mem, value);
        emitByte(mem, 10);
        return id;
    }
    if isEqual(kind, 61) {
        if isEqual(mem[first], 1005) {
            let base = mem[first + 2];
            let indexNode = mem[first + 3];
            let bufferId = emitExpression(mem, base, depth + 1);
            requireType(mem, base, 279);
            let index = emitExpression(mem, indexNode, depth + 1);
            requireType(mem, indexNode, 269);
            let address = emitBufferAddress(mem, bufferId, index);
            let value = emitExpression(mem, second, depth + 1);
            requireType(mem, second, 269);
            emitStore(mem, value, address);
            return value;
        }
        let target = mem[first + 1];
        if !isEqual(mem[first], 1001) || !isEqual(mem[target], 257) { reject(mem[token + 1], 6); }
        let binding = findBinding(mem, target);
        if isEqual(binding, 0) || isEqual(mem[binding + 3], 0) { reject(mem[token + 1], 6); }
        let value = emitExpression(mem, second, depth + 1);
        requireType(mem, second, 269);
        emitStore(mem, value, mem[binding + 2]);
        return value;
    }
    let left = emitExpression(mem, first, depth + 1);
    if isEqual(kind, 275) || isEqual(kind, 276) {
        requireType(mem, first, 270);
        let lhsLabel = mem[5];
        let rhs = freshId(mem);
        let end = freshId(mem);
        let shortcut: *Integer32 = 0;
        if isEqual(kind, 275) { jumpIf(mem, left, rhs, end); }
        else { shortcut = 1; jumpIf(mem, left, end, rhs); }
        emitLabel(mem, rhs);
        let right = emitExpression(mem, second, depth + 1);
        requireType(mem, second, 270);
        let rhsLabel = mem[5];
        jump(mem, end);
        emitLabel(mem, end);
        let id = startInstruction(mem);
        // LLVM: 'phi i32 [ '
        emitText(mem, 112, 104, 105);
        emitText(mem, 32, 105, 51);
        emitText(mem, 50, 32, 91);
        emitText(mem, 32, -1, -1);
        emitNumber(mem, shortcut);
        // LLVM: ', '
        emitText(mem, 44, 32, -1);
        emitLabelRef(mem, lhsLabel);
        // LLVM: ' ], [ '
        emitText(mem, 32, 93, 44);
        emitText(mem, 32, 91, 32);
        emitRegister(mem, right);
        // LLVM: ', '
        emitText(mem, 44, 32, -1);
        emitLabelRef(mem, rhsLabel);
        // LLVM: ' ]\n'
        emitText(mem, 32, 93, 10);
        mem[node + 4] = 270;
        return id;
    }
    let right = emitExpression(mem, second, depth + 1);
    requireType(mem, first, 269);
    requireType(mem, second, 269);
    let id = startInstruction(mem);
    if isEqual(precedence(kind), 4) {
        if isEqual(kind, 282) {
            // LLVM: 'icmp eq i32 '
            emitText(mem, 105, 99, 109);
            emitText(mem, 112, 32, 101);
            emitText(mem, 113, 32, 105);
            emitText(mem, 51, 50, 32);
        }
        if isEqual(kind, 283) {
            // LLVM: 'icmp ne i32 '
            emitText(mem, 105, 99, 109);
            emitText(mem, 112, 32, 110);
            emitText(mem, 101, 32, 105);
            emitText(mem, 51, 50, 32);
        }
        if isEqual(kind, 60) {
            // LLVM: 'icmp slt i32 '
            emitText(mem, 105, 99, 109);
            emitText(mem, 112, 32, 115);
            emitText(mem, 108, 116, 32);
            emitText(mem, 105, 51, 50);
            emitText(mem, 32, -1, -1);
        }
        if isEqual(kind, 62) {
            // LLVM: 'icmp sgt i32 '
            emitText(mem, 105, 99, 109);
            emitText(mem, 112, 32, 115);
            emitText(mem, 103, 116, 32);
            emitText(mem, 105, 51, 50);
            emitText(mem, 32, -1, -1);
        }
        if isEqual(kind, 277) {
            // LLVM: 'icmp sle i32 '
            emitText(mem, 105, 99, 109);
            emitText(mem, 112, 32, 115);
            emitText(mem, 108, 101, 32);
            emitText(mem, 105, 51, 50);
            emitText(mem, 32, -1, -1);
        }
        if isEqual(kind, 278) {
            // LLVM: 'icmp sge i32 '
            emitText(mem, 105, 99, 109);
            emitText(mem, 112, 32, 115);
            emitText(mem, 103, 101, 32);
            emitText(mem, 105, 51, 50);
            emitText(mem, 32, -1, -1);
        }
    } else {
        if isEqual(kind, 43) {
            // LLVM: 'add i32 '
            emitText(mem, 97, 100, 100);
            emitText(mem, 32, 105, 51);
            emitText(mem, 50, 32, -1);
        }
        if isEqual(kind, 45) {
            // LLVM: 'sub i32 '
            emitText(mem, 115, 117, 98);
            emitText(mem, 32, 105, 51);
            emitText(mem, 50, 32, -1);
        }
        if isEqual(kind, 42) {
            // LLVM: 'mul i32 '
            emitText(mem, 109, 117, 108);
            emitText(mem, 32, 105, 51);
            emitText(mem, 50, 32, -1);
        }
    }
    emitRegister(mem, left);
    // LLVM: ', '
    emitText(mem, 44, 32, -1);
    emitRegister(mem, right);
    emitByte(mem, 10);
    if isEqual(precedence(kind), 4) {
        let value = startInstruction(mem);
        // LLVM: 'zext i1 '
        emitText(mem, 122, 101, 120);
        emitText(mem, 116, 32, 105);
        emitText(mem, 49, 32, -1);
        emitRegister(mem, id);
        // LLVM: ' to i32\n'
        emitText(mem, 32, 116, 111);
        emitText(mem, 32, 105, 51);
        emitText(mem, 50, 10, -1);
        mem[node + 4] = 270;
        return value;
    }
    return id;
};


let hasBreak = function(mem: Buffer, head: Integer32): Boolean {
    let node: *Integer32 = head;
    while node > 0 {
        if isEqual(mem[node], 265) { return true; }
        if isEqual(mem[node], 262) {
            let alternate = mem[node + 4];
            if hasBreak(mem, mem[mem[node + 3] + 2]) { return true; }
            if alternate > 0 && hasBreak(mem, mem[alternate + 2]) { return true; }
        }
        node = mem[node + 5];
    }
    return false;
};

let emitStatements = function(mem: Buffer, head: Integer32, loopTest: Integer32,
        loopExit: Integer32, topFlag: Boolean): Boolean {
    let node: *Integer32 = head;
    let falls: *Integer32 = 1;
    while node > 0 {
        let kind = mem[node];
        let token = mem[node + 1];
        let first = mem[node + 2];
        let second = mem[node + 3];
        let third = mem[node + 4];
        if topFlag { mem[8] = node; }
        if isEqual(kind, 260) {
            node = mem[node + 5];
            continue;
        }
        if isEqual(falls, 0) { reject(mem[token + 1], 8); }
        if isEqual(kind, 259) || isEqual(kind, 1011) {
            let capacity = bufferCapacity(mem, node);
            if capacity > 0 {
                let pointer = mem[node + 4];
                // LLVM: '  call void @sch.buffer.initialize(ptr '
                emitText(mem, 32, 32, 99);
                emitText(mem, 97, 108, 108);
                emitText(mem, 32, 118, 111);
                emitText(mem, 105, 100, 32);
                emitText(mem, 64, 115, 99);
                emitText(mem, 104, 46, 98);
                emitText(mem, 117, 102, 102);
                emitText(mem, 101, 114, 46);
                emitText(mem, 105, 110, 105);
                emitText(mem, 116, 105, 97);
                emitText(mem, 108, 105, 122);
                emitText(mem, 101, 40, 112);
                emitText(mem, 116, 114, 32);
                emitRegister(mem, pointer);
                // LLVM: ', i32 '
                emitText(mem, 44, 32, 105);
                emitText(mem, 51, 50, 32);
                emitNumber(mem, capacity);
                // LLVM: ')\n'
                emitText(mem, 41, 10, -1);
                bind(mem, token, 279, pointer, 0);
                node = mem[node + 5];
                continue;
            }
            let value = emitExpression(mem, second, 0);
            let inferred = mem[second + 4];
            if isEqual(inferred, 0) || isEqual(inferred, 279) || (first > 0 && !isEqual(first, inferred)) {
                reject(mem[token + 1], 6);
            }
            let mutableFlag: *Integer32 = 0;
            if isEqual(kind, 1011) {
                if !isEqual(inferred, 269) { reject(mem[token + 1], 6); }
                mutableFlag = 1;
            }
            let pointer = emitSlot(mem, node);
            emitStore(mem, value, pointer);
            bind(mem, token, inferred, pointer, mutableFlag);
        }
        if isEqual(kind, 1013) {
            if isEqual(mem[first], 1004) && isEqual(mem[mem[first + 1]], 281) {
                if mem[first + 2] > 0 { reject(mem[token + 1], 6); }
                // LLVM: '  call void @exit(i32 1)\n  unreachable\n'
                emitText(mem, 32, 32, 99);
                emitText(mem, 97, 108, 108);
                emitText(mem, 32, 118, 111);
                emitText(mem, 105, 100, 32);
                emitText(mem, 64, 101, 120);
                emitText(mem, 105, 116, 40);
                emitText(mem, 105, 51, 50);
                emitText(mem, 32, 49, 41);
                emitText(mem, 10, 32, 32);
                emitText(mem, 117, 110, 114);
                emitText(mem, 101, 97, 99);
                emitText(mem, 104, 97, 98);
                emitText(mem, 108, 101, 10);
                falls = 0;
            } else {
                emitExpression(mem, first, 0);
            }
        }
        if isEqual(kind, 261) {
            if isEqual(mem[9], 0) { reject(mem[token + 1], 8); }
            let result = emitExpression(mem, first, 0);
            requireType(mem, first, mem[9]);
            // LLVM: '  ret i32 '
            emitText(mem, 32, 32, 114);
            emitText(mem, 101, 116, 32);
            emitText(mem, 105, 51, 50);
            emitText(mem, 32, -1, -1);
            emitRegister(mem, result);
            emitByte(mem, 10);
            falls = 0;
        }
        if isEqual(kind, 265) || isEqual(kind, 266) {
            if isEqual(loopTest, 0) { reject(mem[token + 1], 8); }
            if isEqual(kind, 265) { jump(mem, loopExit); }
            else { jump(mem, loopTest); }
            falls = 0;
        }
        if isEqual(kind, 262) {
            let predicate = emitExpression(mem, first, 0);
            requireType(mem, first, 270);
            let yes = freshId(mem);
            let no = freshId(mem);
            let end = freshId(mem);
            jumpIf(mem, predicate, yes, no);
            let bindings = mem[6];
            emitLabel(mem, yes);
            let yesFalls = emitStatements(mem, mem[second + 2], loopTest, loopExit, false);
            mem[6] = bindings;
            if yesFalls { jump(mem, end); }
            emitLabel(mem, no);
            let noFalls: *Integer32 = 1;
            if third > 0 {
                if !emitStatements(mem, mem[third + 2], loopTest, loopExit, false) { noFalls = 0; }
            }
            mem[6] = bindings;
            if noFalls > 0 { jump(mem, end); }
            if yesFalls || noFalls > 0 { emitLabel(mem, end); }
            else { falls = 0; }
        }
        if isEqual(kind, 264) {
            let test = freshId(mem);
            let body = freshId(mem);
            let end = freshId(mem);
            jump(mem, test);
            emitLabel(mem, test);
            let predicate = emitExpression(mem, first, 0);
            requireType(mem, first, 270);
            let trueFlag = isEqual(mem[first], 1001) && isEqual(mem[mem[first + 1]], 267);
            if trueFlag { jump(mem, body); }
            else { jumpIf(mem, predicate, body, end); }
            emitLabel(mem, body);
            let bindings = mem[6];
            if emitStatements(mem, mem[second + 2], test, end, false) { jump(mem, test); }
            mem[6] = bindings;
            if !trueFlag || hasBreak(mem, mem[second + 2]) { emitLabel(mem, end); }
            else { falls = 0; }
        }
        node = mem[node + 5];
    }
    return falls > 0;
};

let emitEntry = function(mem: Buffer, base: Integer32, end: Integer32, mainFlag: Boolean): Integer32 {
    mem[4] = 0;
    mem[6] = 524288;
    mem[13] = base;
    emitLabel(mem, 0);
    // LLVM: '  %slots = alloca i32, i32 '
    emitText(mem, 32, 32, 37);
    emitText(mem, 115, 108, 111);
    emitText(mem, 116, 115, 32);
    emitText(mem, 61, 32, 97);
    emitText(mem, 108, 108, 111);
    emitText(mem, 99, 97, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 44, 32, 105);
    emitText(mem, 51, 50, 32);
    emitNumber(mem, end - base);
    emitByte(mem, 10);
    let slot: *Integer32 = base;
    let top: *Integer32 = mem[7];
    while slot < end {
        if mainFlag && top > 0 {
            if isEqual(mem[top], 260) {
                slot = top + 6;
                top = mem[top + 5];
                continue;
            }
            if isEqual(slot, top) { top = mem[top + 5]; }
        }
        if isEqual(mem[slot], 259) || isEqual(mem[slot], 1011) {
            let capacity = bufferCapacity(mem, slot);
            if capacity > 0 {
                mem[slot + 4] = startInstruction(mem);
                // LLVM: 'alloca i32, i32 '
                emitText(mem, 97, 108, 108);
                emitText(mem, 111, 99, 97);
                emitText(mem, 32, 105, 51);
                emitText(mem, 50, 44, 32);
                emitText(mem, 105, 51, 50);
                emitText(mem, 32, -1, -1);
                emitNumber(mem, capacity + 1);
                emitByte(mem, 10);
            }
        }
        slot = slot + 6;
    }
    return 0;
};

let emitFunction = function(mem: Buffer, node: Integer32, base: Integer32): Integer32 {
    mem[8] = node;
    mem[9] = mem[node + 3];
    // LLVM: 'define internal i32 @f'
    emitText(mem, 100, 101, 102);
    emitText(mem, 105, 110, 101);
    emitText(mem, 32, 105, 110);
    emitText(mem, 116, 101, 114);
    emitText(mem, 110, 97, 108);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 64);
    emitText(mem, 102, -1, -1);
    emitNumber(mem, node);
    emitByte(mem, 40);
    let parameter: *Integer32 = mem[node + 2];
    let index: *Integer32 = 0;
    while parameter > 0 {
        if index > 0 {
            // LLVM: ', '
            emitText(mem, 44, 32, -1);
        }
        emitValueType(mem, mem[parameter + 2]);
        // LLVM: '%a'
        emitText(mem, 37, 97, -1);
        emitNumber(mem, index);
        index = index + 1;
        parameter = mem[parameter + 5];
    }
    // LLVM: ') {\n'
    emitText(mem, 41, 32, 123);
    emitText(mem, 10, -1, -1);
    emitEntry(mem, base, node + 6, false);
    parameter = mem[node + 2];
    index = 0;
    while parameter > 0 {
        let token = mem[parameter + 1];
        if findBinding(mem, token) > 0 { reject(mem[token + 1], 6); }
        let code = mem[parameter + 2];
        let address: *Integer32 = 0;
        if isEqual(code, 279) {
            address = startInstruction(mem);
            // LLVM: 'getelementptr i32, ptr %a'
            emitText(mem, 103, 101, 116);
            emitText(mem, 101, 108, 101);
            emitText(mem, 109, 101, 110);
            emitText(mem, 116, 112, 116);
            emitText(mem, 114, 32, 105);
            emitText(mem, 51, 50, 44);
            emitText(mem, 32, 112, 116);
            emitText(mem, 114, 32, 37);
            emitText(mem, 97, -1, -1);
            emitNumber(mem, index);
            // LLVM: ', i32 0\n'
            emitText(mem, 44, 32, 105);
            emitText(mem, 51, 50, 32);
            emitText(mem, 48, 10, -1);
        } else {
            address = emitSlot(mem, parameter);
            // LLVM: '  store i32 %a'
            emitText(mem, 32, 32, 115);
            emitText(mem, 116, 111, 114);
            emitText(mem, 101, 32, 105);
            emitText(mem, 51, 50, 32);
            emitText(mem, 37, 97, -1);
            emitNumber(mem, index);
            // LLVM: ', ptr '
            emitText(mem, 44, 32, 112);
            emitText(mem, 116, 114, 32);
            emitRegister(mem, address);
            emitByte(mem, 10);
        }
        bind(mem, token, code, address, 0);
        index = index + 1;
        parameter = mem[parameter + 5];
    }
    let body = mem[node + 4];
    if emitStatements(mem, mem[body + 2], 0, 0, false) { reject(mem[mem[node + 1] + 1], 8); }
    // LLVM: '}\n'
    emitText(mem, 125, 10, -1);
    return 0;
};

let emitRuntime = function(mem: Buffer): Integer32 {
    // LLVM: 'declare void @exit(i32) noreturn\n'
    emitText(mem, 100, 101, 99);
    emitText(mem, 108, 97, 114);
    emitText(mem, 101, 32, 118);
    emitText(mem, 111, 105, 100);
    emitText(mem, 32, 64, 101);
    emitText(mem, 120, 105, 116);
    emitText(mem, 40, 105, 51);
    emitText(mem, 50, 41, 32);
    emitText(mem, 110, 111, 114);
    emitText(mem, 101, 116, 117);
    emitText(mem, 114, 110, 10);
    // LLVM: 'declare void @llvm.memset.p0.i64(ptr, i8, i64, i1)\n'
    emitText(mem, 100, 101, 99);
    emitText(mem, 108, 97, 114);
    emitText(mem, 101, 32, 118);
    emitText(mem, 111, 105, 100);
    emitText(mem, 32, 64, 108);
    emitText(mem, 108, 118, 109);
    emitText(mem, 46, 109, 101);
    emitText(mem, 109, 115, 101);
    emitText(mem, 116, 46, 112);
    emitText(mem, 48, 46, 105);
    emitText(mem, 54, 52, 40);
    emitText(mem, 112, 116, 114);
    emitText(mem, 44, 32, 105);
    emitText(mem, 56, 44, 32);
    emitText(mem, 105, 54, 52);
    emitText(mem, 44, 32, 105);
    emitText(mem, 49, 41, 10);
    // LLVM: 'define internal ptr @sch.buffer.address(ptr %base, i32 %index) {\n'
    emitText(mem, 100, 101, 102);
    emitText(mem, 105, 110, 101);
    emitText(mem, 32, 105, 110);
    emitText(mem, 116, 101, 114);
    emitText(mem, 110, 97, 108);
    emitText(mem, 32, 112, 116);
    emitText(mem, 114, 32, 64);
    emitText(mem, 115, 99, 104);
    emitText(mem, 46, 98, 117);
    emitText(mem, 102, 102, 101);
    emitText(mem, 114, 46, 97);
    emitText(mem, 100, 100, 114);
    emitText(mem, 101, 115, 115);
    emitText(mem, 40, 112, 116);
    emitText(mem, 114, 32, 37);
    emitText(mem, 98, 97, 115);
    emitText(mem, 101, 44, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 37, 105);
    emitText(mem, 110, 100, 101);
    emitText(mem, 120, 41, 32);
    emitText(mem, 123, 10, -1);
    // LLVM: 'entry:\n'
    emitText(mem, 101, 110, 116);
    emitText(mem, 114, 121, 58);
    emitText(mem, 10, -1, -1);
    // LLVM: '  %size = load i32, ptr %base\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 115, 105, 122);
    emitText(mem, 101, 32, 61);
    emitText(mem, 32, 108, 111);
    emitText(mem, 97, 100, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 44, 32, 112);
    emitText(mem, 116, 114, 32);
    emitText(mem, 37, 98, 97);
    emitText(mem, 115, 101, 10);
    // LLVM: '  %valid = icmp ult i32 %index, %size\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 118, 97, 108);
    emitText(mem, 105, 100, 32);
    emitText(mem, 61, 32, 105);
    emitText(mem, 99, 109, 112);
    emitText(mem, 32, 117, 108);
    emitText(mem, 116, 32, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 37, 105, 110);
    emitText(mem, 100, 101, 120);
    emitText(mem, 44, 32, 37);
    emitText(mem, 115, 105, 122);
    emitText(mem, 101, 10, -1);
    // LLVM: '  br i1 %valid, label %success, label %failure\n'
    emitText(mem, 32, 32, 98);
    emitText(mem, 114, 32, 105);
    emitText(mem, 49, 32, 37);
    emitText(mem, 118, 97, 108);
    emitText(mem, 105, 100, 44);
    emitText(mem, 32, 108, 97);
    emitText(mem, 98, 101, 108);
    emitText(mem, 32, 37, 115);
    emitText(mem, 117, 99, 99);
    emitText(mem, 101, 115, 115);
    emitText(mem, 44, 32, 108);
    emitText(mem, 97, 98, 101);
    emitText(mem, 108, 32, 37);
    emitText(mem, 102, 97, 105);
    emitText(mem, 108, 117, 114);
    emitText(mem, 101, 10, -1);
    // LLVM: 'success:\n'
    emitText(mem, 115, 117, 99);
    emitText(mem, 99, 101, 115);
    emitText(mem, 115, 58, 10);
    // LLVM: '  %offset = add i32 %index, 1\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 111, 102, 102);
    emitText(mem, 115, 101, 116);
    emitText(mem, 32, 61, 32);
    emitText(mem, 97, 100, 100);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 37);
    emitText(mem, 105, 110, 100);
    emitText(mem, 101, 120, 44);
    emitText(mem, 32, 49, 10);
    // LLVM: '  %address = getelementptr inbounds i32, ptr %base, i32 %offset\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 97, 100, 100);
    emitText(mem, 114, 101, 115);
    emitText(mem, 115, 32, 61);
    emitText(mem, 32, 103, 101);
    emitText(mem, 116, 101, 108);
    emitText(mem, 101, 109, 101);
    emitText(mem, 110, 116, 112);
    emitText(mem, 116, 114, 32);
    emitText(mem, 105, 110, 98);
    emitText(mem, 111, 117, 110);
    emitText(mem, 100, 115, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 44, 32, 112);
    emitText(mem, 116, 114, 32);
    emitText(mem, 37, 98, 97);
    emitText(mem, 115, 101, 44);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 37);
    emitText(mem, 111, 102, 102);
    emitText(mem, 115, 101, 116);
    emitText(mem, 10, -1, -1);
    // LLVM: '  ret ptr %address\n'
    emitText(mem, 32, 32, 114);
    emitText(mem, 101, 116, 32);
    emitText(mem, 112, 116, 114);
    emitText(mem, 32, 37, 97);
    emitText(mem, 100, 100, 114);
    emitText(mem, 101, 115, 115);
    emitText(mem, 10, -1, -1);
    // LLVM: 'failure:\n'
    emitText(mem, 102, 97, 105);
    emitText(mem, 108, 117, 114);
    emitText(mem, 101, 58, 10);
    // LLVM: '  call void @exit(i32 1)\n'
    emitText(mem, 32, 32, 99);
    emitText(mem, 97, 108, 108);
    emitText(mem, 32, 118, 111);
    emitText(mem, 105, 100, 32);
    emitText(mem, 64, 101, 120);
    emitText(mem, 105, 116, 40);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 49, 41);
    emitText(mem, 10, -1, -1);
    // LLVM: '  unreachable\n'
    emitText(mem, 32, 32, 117);
    emitText(mem, 110, 114, 101);
    emitText(mem, 97, 99, 104);
    emitText(mem, 97, 98, 108);
    emitText(mem, 101, 10, -1);
    // LLVM: '}\n'
    emitText(mem, 125, 10, -1);
    // LLVM: 'define internal void @sch.buffer.initialize(ptr %base, i32 %size) {\n'
    emitText(mem, 100, 101, 102);
    emitText(mem, 105, 110, 101);
    emitText(mem, 32, 105, 110);
    emitText(mem, 116, 101, 114);
    emitText(mem, 110, 97, 108);
    emitText(mem, 32, 118, 111);
    emitText(mem, 105, 100, 32);
    emitText(mem, 64, 115, 99);
    emitText(mem, 104, 46, 98);
    emitText(mem, 117, 102, 102);
    emitText(mem, 101, 114, 46);
    emitText(mem, 105, 110, 105);
    emitText(mem, 116, 105, 97);
    emitText(mem, 108, 105, 122);
    emitText(mem, 101, 40, 112);
    emitText(mem, 116, 114, 32);
    emitText(mem, 37, 98, 97);
    emitText(mem, 115, 101, 44);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 37);
    emitText(mem, 115, 105, 122);
    emitText(mem, 101, 41, 32);
    emitText(mem, 123, 10, -1);
    // LLVM: 'entry:\n'
    emitText(mem, 101, 110, 116);
    emitText(mem, 114, 121, 58);
    emitText(mem, 10, -1, -1);
    // LLVM: '  store i32 %size, ptr %base\n'
    emitText(mem, 32, 32, 115);
    emitText(mem, 116, 111, 114);
    emitText(mem, 101, 32, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 37, 115, 105);
    emitText(mem, 122, 101, 44);
    emitText(mem, 32, 112, 116);
    emitText(mem, 114, 32, 37);
    emitText(mem, 98, 97, 115);
    emitText(mem, 101, 10, -1);
    // LLVM: '  %data = getelementptr inbounds i32, ptr %base, i32 1\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 100, 97, 116);
    emitText(mem, 97, 32, 61);
    emitText(mem, 32, 103, 101);
    emitText(mem, 116, 101, 108);
    emitText(mem, 101, 109, 101);
    emitText(mem, 110, 116, 112);
    emitText(mem, 116, 114, 32);
    emitText(mem, 105, 110, 98);
    emitText(mem, 111, 117, 110);
    emitText(mem, 100, 115, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 44, 32, 112);
    emitText(mem, 116, 114, 32);
    emitText(mem, 37, 98, 97);
    emitText(mem, 115, 101, 44);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 49);
    emitText(mem, 10, -1, -1);
    // LLVM: '  %bytes = mul i32 %size, 4\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 98, 121, 116);
    emitText(mem, 101, 115, 32);
    emitText(mem, 61, 32, 109);
    emitText(mem, 117, 108, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 37, 115);
    emitText(mem, 105, 122, 101);
    emitText(mem, 44, 32, 52);
    emitText(mem, 10, -1, -1);
    // LLVM: '  %length = zext i32 %bytes to i64\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 108, 101, 110);
    emitText(mem, 103, 116, 104);
    emitText(mem, 32, 61, 32);
    emitText(mem, 122, 101, 120);
    emitText(mem, 116, 32, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 37, 98, 121);
    emitText(mem, 116, 101, 115);
    emitText(mem, 32, 116, 111);
    emitText(mem, 32, 105, 54);
    emitText(mem, 52, 10, -1);
    // LLVM: '  call void @llvm.memset.p0.i64(ptr %data, i8 0, i64 %length, i1 false)\n'
    emitText(mem, 32, 32, 99);
    emitText(mem, 97, 108, 108);
    emitText(mem, 32, 118, 111);
    emitText(mem, 105, 100, 32);
    emitText(mem, 64, 108, 108);
    emitText(mem, 118, 109, 46);
    emitText(mem, 109, 101, 109);
    emitText(mem, 115, 101, 116);
    emitText(mem, 46, 112, 48);
    emitText(mem, 46, 105, 54);
    emitText(mem, 52, 40, 112);
    emitText(mem, 116, 114, 32);
    emitText(mem, 37, 100, 97);
    emitText(mem, 116, 97, 44);
    emitText(mem, 32, 105, 56);
    emitText(mem, 32, 48, 44);
    emitText(mem, 32, 105, 54);
    emitText(mem, 52, 32, 37);
    emitText(mem, 108, 101, 110);
    emitText(mem, 103, 116, 104);
    emitText(mem, 44, 32, 105);
    emitText(mem, 49, 32, 102);
    emitText(mem, 97, 108, 115);
    emitText(mem, 101, 41, 10);
    // LLVM: '  ret void\n'
    emitText(mem, 32, 32, 114);
    emitText(mem, 101, 116, 32);
    emitText(mem, 118, 111, 105);
    emitText(mem, 100, 10, -1);
    // LLVM: '}\n'
    emitText(mem, 125, 10, -1);
    // LLVM: 'declare i64 @read(i32, ptr, i64)\n'
    emitText(mem, 100, 101, 99);
    emitText(mem, 108, 97, 114);
    emitText(mem, 101, 32, 105);
    emitText(mem, 54, 52, 32);
    emitText(mem, 64, 114, 101);
    emitText(mem, 97, 100, 40);
    emitText(mem, 105, 51, 50);
    emitText(mem, 44, 32, 112);
    emitText(mem, 116, 114, 44);
    emitText(mem, 32, 105, 54);
    emitText(mem, 52, 41, 10);
    // LLVM: 'declare i64 @write(i32, ptr, i64)\n'
    emitText(mem, 100, 101, 99);
    emitText(mem, 108, 97, 114);
    emitText(mem, 101, 32, 105);
    emitText(mem, 54, 52, 32);
    emitText(mem, 64, 119, 114);
    emitText(mem, 105, 116, 101);
    emitText(mem, 40, 105, 51);
    emitText(mem, 50, 44, 32);
    emitText(mem, 112, 116, 114);
    emitText(mem, 44, 32, 105);
    emitText(mem, 54, 52, 41);
    emitText(mem, 10, -1, -1);
    // LLVM: 'declare i32 @fflush(ptr)\n'
    emitText(mem, 100, 101, 99);
    emitText(mem, 108, 97, 114);
    emitText(mem, 101, 32, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 64, 102, 102);
    emitText(mem, 108, 117, 115);
    emitText(mem, 104, 40, 112);
    emitText(mem, 116, 114, 41);
    emitText(mem, 10, -1, -1);
    // LLVM: '\n'
    emitText(mem, 10, -1, -1);
    // LLVM: 'define internal i32 @sch.io.readByte() {\n'
    emitText(mem, 100, 101, 102);
    emitText(mem, 105, 110, 101);
    emitText(mem, 32, 105, 110);
    emitText(mem, 116, 101, 114);
    emitText(mem, 110, 97, 108);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 64);
    emitText(mem, 115, 99, 104);
    emitText(mem, 46, 105, 111);
    emitText(mem, 46, 114, 101);
    emitText(mem, 97, 100, 66);
    emitText(mem, 121, 116, 101);
    emitText(mem, 40, 41, 32);
    emitText(mem, 123, 10, -1);
    // LLVM: 'entry:\n'
    emitText(mem, 101, 110, 116);
    emitText(mem, 114, 121, 58);
    emitText(mem, 10, -1, -1);
    // LLVM: '  %storage = alloca i8\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 115, 116, 111);
    emitText(mem, 114, 97, 103);
    emitText(mem, 101, 32, 61);
    emitText(mem, 32, 97, 108);
    emitText(mem, 108, 111, 99);
    emitText(mem, 97, 32, 105);
    emitText(mem, 56, 10, -1);
    // LLVM: '  %count = call i64 @read(i32 0, ptr %storage, i64 1)\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 99, 111, 117);
    emitText(mem, 110, 116, 32);
    emitText(mem, 61, 32, 99);
    emitText(mem, 97, 108, 108);
    emitText(mem, 32, 105, 54);
    emitText(mem, 52, 32, 64);
    emitText(mem, 114, 101, 97);
    emitText(mem, 100, 40, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 48, 44, 32);
    emitText(mem, 112, 116, 114);
    emitText(mem, 32, 37, 115);
    emitText(mem, 116, 111, 114);
    emitText(mem, 97, 103, 101);
    emitText(mem, 44, 32, 105);
    emitText(mem, 54, 52, 32);
    emitText(mem, 49, 41, 10);
    // LLVM: '  %read = icmp eq i64 %count, 1\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 114, 101, 97);
    emitText(mem, 100, 32, 61);
    emitText(mem, 32, 105, 99);
    emitText(mem, 109, 112, 32);
    emitText(mem, 101, 113, 32);
    emitText(mem, 105, 54, 52);
    emitText(mem, 32, 37, 99);
    emitText(mem, 111, 117, 110);
    emitText(mem, 116, 44, 32);
    emitText(mem, 49, 10, -1);
    // LLVM: '  br i1 %read, label %success, label %no_byte\n'
    emitText(mem, 32, 32, 98);
    emitText(mem, 114, 32, 105);
    emitText(mem, 49, 32, 37);
    emitText(mem, 114, 101, 97);
    emitText(mem, 100, 44, 32);
    emitText(mem, 108, 97, 98);
    emitText(mem, 101, 108, 32);
    emitText(mem, 37, 115, 117);
    emitText(mem, 99, 99, 101);
    emitText(mem, 115, 115, 44);
    emitText(mem, 32, 108, 97);
    emitText(mem, 98, 101, 108);
    emitText(mem, 32, 37, 110);
    emitText(mem, 111, 95, 98);
    emitText(mem, 121, 116, 101);
    emitText(mem, 10, -1, -1);
    // LLVM: 'success:\n'
    emitText(mem, 115, 117, 99);
    emitText(mem, 99, 101, 115);
    emitText(mem, 115, 58, 10);
    // LLVM: '  %byte = load i8, ptr %storage\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 98, 121, 116);
    emitText(mem, 101, 32, 61);
    emitText(mem, 32, 108, 111);
    emitText(mem, 97, 100, 32);
    emitText(mem, 105, 56, 44);
    emitText(mem, 32, 112, 116);
    emitText(mem, 114, 32, 37);
    emitText(mem, 115, 116, 111);
    emitText(mem, 114, 97, 103);
    emitText(mem, 101, 10, -1);
    // LLVM: '  %value = zext i8 %byte to i32\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 118, 97, 108);
    emitText(mem, 117, 101, 32);
    emitText(mem, 61, 32, 122);
    emitText(mem, 101, 120, 116);
    emitText(mem, 32, 105, 56);
    emitText(mem, 32, 37, 98);
    emitText(mem, 121, 116, 101);
    emitText(mem, 32, 116, 111);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 10, -1);
    // LLVM: '  ret i32 %value\n'
    emitText(mem, 32, 32, 114);
    emitText(mem, 101, 116, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 37, 118);
    emitText(mem, 97, 108, 117);
    emitText(mem, 101, 10, -1);
    // LLVM: 'no_byte:\n'
    emitText(mem, 110, 111, 95);
    emitText(mem, 98, 121, 116);
    emitText(mem, 101, 58, 10);
    // LLVM: '  %eof = icmp eq i64 %count, 0\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 101, 111, 102);
    emitText(mem, 32, 61, 32);
    emitText(mem, 105, 99, 109);
    emitText(mem, 112, 32, 101);
    emitText(mem, 113, 32, 105);
    emitText(mem, 54, 52, 32);
    emitText(mem, 37, 99, 111);
    emitText(mem, 117, 110, 116);
    emitText(mem, 44, 32, 48);
    emitText(mem, 10, -1, -1);
    // LLVM: '  %status = select i1 %eof, i32 -1, i32 -2\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 115, 116, 97);
    emitText(mem, 116, 117, 115);
    emitText(mem, 32, 61, 32);
    emitText(mem, 115, 101, 108);
    emitText(mem, 101, 99, 116);
    emitText(mem, 32, 105, 49);
    emitText(mem, 32, 37, 101);
    emitText(mem, 111, 102, 44);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 45);
    emitText(mem, 49, 44, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 45, 50);
    emitText(mem, 10, -1, -1);
    // LLVM: '  ret i32 %status\n'
    emitText(mem, 32, 32, 114);
    emitText(mem, 101, 116, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 37, 115);
    emitText(mem, 116, 97, 116);
    emitText(mem, 117, 115, 10);
    // LLVM: '}\n'
    emitText(mem, 125, 10, -1);
    // LLVM: '\n'
    emitText(mem, 10, -1, -1);
    // LLVM: 'define internal i32 @sch.io.write(i32 %fd, i32 %value) {\n'
    emitText(mem, 100, 101, 102);
    emitText(mem, 105, 110, 101);
    emitText(mem, 32, 105, 110);
    emitText(mem, 116, 101, 114);
    emitText(mem, 110, 97, 108);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 64);
    emitText(mem, 115, 99, 104);
    emitText(mem, 46, 105, 111);
    emitText(mem, 46, 119, 114);
    emitText(mem, 105, 116, 101);
    emitText(mem, 40, 105, 51);
    emitText(mem, 50, 32, 37);
    emitText(mem, 102, 100, 44);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 37);
    emitText(mem, 118, 97, 108);
    emitText(mem, 117, 101, 41);
    emitText(mem, 32, 123, 10);
    // LLVM: 'entry:\n'
    emitText(mem, 101, 110, 116);
    emitText(mem, 114, 121, 58);
    emitText(mem, 10, -1, -1);
    // LLVM: '  %valid = icmp ult i32 %value, 256\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 118, 97, 108);
    emitText(mem, 105, 100, 32);
    emitText(mem, 61, 32, 105);
    emitText(mem, 99, 109, 112);
    emitText(mem, 32, 117, 108);
    emitText(mem, 116, 32, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 37, 118, 97);
    emitText(mem, 108, 117, 101);
    emitText(mem, 44, 32, 50);
    emitText(mem, 53, 54, 10);
    // LLVM: '  br i1 %valid, label %flush, label %failure\n'
    emitText(mem, 32, 32, 98);
    emitText(mem, 114, 32, 105);
    emitText(mem, 49, 32, 37);
    emitText(mem, 118, 97, 108);
    emitText(mem, 105, 100, 44);
    emitText(mem, 32, 108, 97);
    emitText(mem, 98, 101, 108);
    emitText(mem, 32, 37, 102);
    emitText(mem, 108, 117, 115);
    emitText(mem, 104, 44, 32);
    emitText(mem, 108, 97, 98);
    emitText(mem, 101, 108, 32);
    emitText(mem, 37, 102, 97);
    emitText(mem, 105, 108, 117);
    emitText(mem, 114, 101, 10);
    // LLVM: 'flush:\n'
    emitText(mem, 102, 108, 117);
    emitText(mem, 115, 104, 58);
    emitText(mem, 10, -1, -1);
    // LLVM: '  %flushed = call i32 @fflush(ptr null)\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 102, 108, 117);
    emitText(mem, 115, 104, 101);
    emitText(mem, 100, 32, 61);
    emitText(mem, 32, 99, 97);
    emitText(mem, 108, 108, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 64, 102);
    emitText(mem, 102, 108, 117);
    emitText(mem, 115, 104, 40);
    emitText(mem, 112, 116, 114);
    emitText(mem, 32, 110, 117);
    emitText(mem, 108, 108, 41);
    emitText(mem, 10, -1, -1);
    // LLVM: '  %ready = icmp eq i32 %flushed, 0\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 114, 101, 97);
    emitText(mem, 100, 121, 32);
    emitText(mem, 61, 32, 105);
    emitText(mem, 99, 109, 112);
    emitText(mem, 32, 101, 113);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 37);
    emitText(mem, 102, 108, 117);
    emitText(mem, 115, 104, 101);
    emitText(mem, 100, 44, 32);
    emitText(mem, 48, 10, -1);
    // LLVM: '  br i1 %ready, label %output, label %failure\n'
    emitText(mem, 32, 32, 98);
    emitText(mem, 114, 32, 105);
    emitText(mem, 49, 32, 37);
    emitText(mem, 114, 101, 97);
    emitText(mem, 100, 121, 44);
    emitText(mem, 32, 108, 97);
    emitText(mem, 98, 101, 108);
    emitText(mem, 32, 37, 111);
    emitText(mem, 117, 116, 112);
    emitText(mem, 117, 116, 44);
    emitText(mem, 32, 108, 97);
    emitText(mem, 98, 101, 108);
    emitText(mem, 32, 37, 102);
    emitText(mem, 97, 105, 108);
    emitText(mem, 117, 114, 101);
    emitText(mem, 10, -1, -1);
    // LLVM: 'output:\n'
    emitText(mem, 111, 117, 116);
    emitText(mem, 112, 117, 116);
    emitText(mem, 58, 10, -1);
    // LLVM: '  %storage = alloca i8\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 115, 116, 111);
    emitText(mem, 114, 97, 103);
    emitText(mem, 101, 32, 61);
    emitText(mem, 32, 97, 108);
    emitText(mem, 108, 111, 99);
    emitText(mem, 97, 32, 105);
    emitText(mem, 56, 10, -1);
    // LLVM: '  %byte = trunc i32 %value to i8\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 98, 121, 116);
    emitText(mem, 101, 32, 61);
    emitText(mem, 32, 116, 114);
    emitText(mem, 117, 110, 99);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 37);
    emitText(mem, 118, 97, 108);
    emitText(mem, 117, 101, 32);
    emitText(mem, 116, 111, 32);
    emitText(mem, 105, 56, 10);
    // LLVM: '  store i8 %byte, ptr %storage\n'
    emitText(mem, 32, 32, 115);
    emitText(mem, 116, 111, 114);
    emitText(mem, 101, 32, 105);
    emitText(mem, 56, 32, 37);
    emitText(mem, 98, 121, 116);
    emitText(mem, 101, 44, 32);
    emitText(mem, 112, 116, 114);
    emitText(mem, 32, 37, 115);
    emitText(mem, 116, 111, 114);
    emitText(mem, 97, 103, 101);
    emitText(mem, 10, -1, -1);
    // LLVM: '  %count = call i64 @write(i32 %fd, ptr %storage, i64 1)\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 99, 111, 117);
    emitText(mem, 110, 116, 32);
    emitText(mem, 61, 32, 99);
    emitText(mem, 97, 108, 108);
    emitText(mem, 32, 105, 54);
    emitText(mem, 52, 32, 64);
    emitText(mem, 119, 114, 105);
    emitText(mem, 116, 101, 40);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 37, 102);
    emitText(mem, 100, 44, 32);
    emitText(mem, 112, 116, 114);
    emitText(mem, 32, 37, 115);
    emitText(mem, 116, 111, 114);
    emitText(mem, 97, 103, 101);
    emitText(mem, 44, 32, 105);
    emitText(mem, 54, 52, 32);
    emitText(mem, 49, 41, 10);
    // LLVM: '  %written = icmp eq i64 %count, 1\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 119, 114, 105);
    emitText(mem, 116, 116, 101);
    emitText(mem, 110, 32, 61);
    emitText(mem, 32, 105, 99);
    emitText(mem, 109, 112, 32);
    emitText(mem, 101, 113, 32);
    emitText(mem, 105, 54, 52);
    emitText(mem, 32, 37, 99);
    emitText(mem, 111, 117, 110);
    emitText(mem, 116, 44, 32);
    emitText(mem, 49, 10, -1);
    // LLVM: '  %status = select i1 %written, i32 0, i32 -2\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 115, 116, 97);
    emitText(mem, 116, 117, 115);
    emitText(mem, 32, 61, 32);
    emitText(mem, 115, 101, 108);
    emitText(mem, 101, 99, 116);
    emitText(mem, 32, 105, 49);
    emitText(mem, 32, 37, 119);
    emitText(mem, 114, 105, 116);
    emitText(mem, 116, 101, 110);
    emitText(mem, 44, 32, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 48, 44, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 45, 50);
    emitText(mem, 10, -1, -1);
    // LLVM: '  ret i32 %status\n'
    emitText(mem, 32, 32, 114);
    emitText(mem, 101, 116, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 37, 115);
    emitText(mem, 116, 97, 116);
    emitText(mem, 117, 115, 10);
    // LLVM: 'failure:\n'
    emitText(mem, 102, 97, 105);
    emitText(mem, 108, 117, 114);
    emitText(mem, 101, 58, 10);
    // LLVM: '  ret i32 -2\n'
    emitText(mem, 32, 32, 114);
    emitText(mem, 101, 116, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 45, 50);
    emitText(mem, 10, -1, -1);
    // LLVM: '}\n'
    emitText(mem, 125, 10, -1);
    // LLVM: '\n'
    emitText(mem, 10, -1, -1);
    // LLVM: 'define internal i32 @sch.io.writeByte(i32 %value) {\n'
    emitText(mem, 100, 101, 102);
    emitText(mem, 105, 110, 101);
    emitText(mem, 32, 105, 110);
    emitText(mem, 116, 101, 114);
    emitText(mem, 110, 97, 108);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 64);
    emitText(mem, 115, 99, 104);
    emitText(mem, 46, 105, 111);
    emitText(mem, 46, 119, 114);
    emitText(mem, 105, 116, 101);
    emitText(mem, 66, 121, 116);
    emitText(mem, 101, 40, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 37, 118, 97);
    emitText(mem, 108, 117, 101);
    emitText(mem, 41, 32, 123);
    emitText(mem, 10, -1, -1);
    // LLVM: 'entry:\n'
    emitText(mem, 101, 110, 116);
    emitText(mem, 114, 121, 58);
    emitText(mem, 10, -1, -1);
    // LLVM: '  %status = call i32 @sch.io.write(i32 1, i32 %value)\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 115, 116, 97);
    emitText(mem, 116, 117, 115);
    emitText(mem, 32, 61, 32);
    emitText(mem, 99, 97, 108);
    emitText(mem, 108, 32, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 64, 115, 99);
    emitText(mem, 104, 46, 105);
    emitText(mem, 111, 46, 119);
    emitText(mem, 114, 105, 116);
    emitText(mem, 101, 40, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 49, 44, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 37, 118);
    emitText(mem, 97, 108, 117);
    emitText(mem, 101, 41, 10);
    // LLVM: '  ret i32 %status\n'
    emitText(mem, 32, 32, 114);
    emitText(mem, 101, 116, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 37, 115);
    emitText(mem, 116, 97, 116);
    emitText(mem, 117, 115, 10);
    // LLVM: '}\n'
    emitText(mem, 125, 10, -1);
    // LLVM: '\n'
    emitText(mem, 10, -1, -1);
    // LLVM: 'define internal i32 @sch.io.writeErrorByte(i32 %value) {\n'
    emitText(mem, 100, 101, 102);
    emitText(mem, 105, 110, 101);
    emitText(mem, 32, 105, 110);
    emitText(mem, 116, 101, 114);
    emitText(mem, 110, 97, 108);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 64);
    emitText(mem, 115, 99, 104);
    emitText(mem, 46, 105, 111);
    emitText(mem, 46, 119, 114);
    emitText(mem, 105, 116, 101);
    emitText(mem, 69, 114, 114);
    emitText(mem, 111, 114, 66);
    emitText(mem, 121, 116, 101);
    emitText(mem, 40, 105, 51);
    emitText(mem, 50, 32, 37);
    emitText(mem, 118, 97, 108);
    emitText(mem, 117, 101, 41);
    emitText(mem, 32, 123, 10);
    // LLVM: 'entry:\n'
    emitText(mem, 101, 110, 116);
    emitText(mem, 114, 121, 58);
    emitText(mem, 10, -1, -1);
    // LLVM: '  %status = call i32 @sch.io.write(i32 2, i32 %value)\n'
    emitText(mem, 32, 32, 37);
    emitText(mem, 115, 116, 97);
    emitText(mem, 116, 117, 115);
    emitText(mem, 32, 61, 32);
    emitText(mem, 99, 97, 108);
    emitText(mem, 108, 32, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 64, 115, 99);
    emitText(mem, 104, 46, 105);
    emitText(mem, 111, 46, 119);
    emitText(mem, 114, 105, 116);
    emitText(mem, 101, 40, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 50, 44, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 37, 118);
    emitText(mem, 97, 108, 117);
    emitText(mem, 101, 41, 10);
    // LLVM: '  ret i32 %status\n'
    emitText(mem, 32, 32, 114);
    emitText(mem, 101, 116, 32);
    emitText(mem, 105, 51, 50);
    emitText(mem, 32, 37, 115);
    emitText(mem, 116, 97, 116);
    emitText(mem, 117, 115, 10);
    // LLVM: '}\n'
    emitText(mem, 125, 10, -1);
    return 0;
};

let emitProgram = function(mem: Buffer, head: Integer32): Integer32 {
    mem[3] = 557056;
    mem[7] = head;
    emitRuntime(mem);
    // LLVM: '@.fmt = private constant [4 x i8] c"%d\\0A\\00"\n'
    emitText(mem, 64, 46, 102);
    emitText(mem, 109, 116, 32);
    emitText(mem, 61, 32, 112);
    emitText(mem, 114, 105, 118);
    emitText(mem, 97, 116, 101);
    emitText(mem, 32, 99, 111);
    emitText(mem, 110, 115, 116);
    emitText(mem, 97, 110, 116);
    emitText(mem, 32, 91, 52);
    emitText(mem, 32, 120, 32);
    emitText(mem, 105, 56, 93);
    emitText(mem, 32, 99, 34);
    emitText(mem, 37, 100, 92);
    emitText(mem, 48, 65, 92);
    emitText(mem, 48, 48, 34);
    emitText(mem, 10, -1, -1);
    // LLVM: '@.true = private constant [5 x i8] c"true\\00"\n'
    emitText(mem, 64, 46, 116);
    emitText(mem, 114, 117, 101);
    emitText(mem, 32, 61, 32);
    emitText(mem, 112, 114, 105);
    emitText(mem, 118, 97, 116);
    emitText(mem, 101, 32, 99);
    emitText(mem, 111, 110, 115);
    emitText(mem, 116, 97, 110);
    emitText(mem, 116, 32, 91);
    emitText(mem, 53, 32, 120);
    emitText(mem, 32, 105, 56);
    emitText(mem, 93, 32, 99);
    emitText(mem, 34, 116, 114);
    emitText(mem, 117, 101, 92);
    emitText(mem, 48, 48, 34);
    emitText(mem, 10, -1, -1);
    // LLVM: '@.false = private constant [6 x i8] c"false\\00"\n'
    emitText(mem, 64, 46, 102);
    emitText(mem, 97, 108, 115);
    emitText(mem, 101, 32, 61);
    emitText(mem, 32, 112, 114);
    emitText(mem, 105, 118, 97);
    emitText(mem, 116, 101, 32);
    emitText(mem, 99, 111, 110);
    emitText(mem, 115, 116, 97);
    emitText(mem, 110, 116, 32);
    emitText(mem, 91, 54, 32);
    emitText(mem, 120, 32, 105);
    emitText(mem, 56, 93, 32);
    emitText(mem, 99, 34, 102);
    emitText(mem, 97, 108, 115);
    emitText(mem, 101, 92, 48);
    emitText(mem, 48, 34, 10);
    // LLVM: 'declare i32 @printf(ptr, ...)\ndeclare i32 @puts(ptr)\n'
    emitText(mem, 100, 101, 99);
    emitText(mem, 108, 97, 114);
    emitText(mem, 101, 32, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 64, 112, 114);
    emitText(mem, 105, 110, 116);
    emitText(mem, 102, 40, 112);
    emitText(mem, 116, 114, 44);
    emitText(mem, 32, 46, 46);
    emitText(mem, 46, 41, 10);
    emitText(mem, 100, 101, 99);
    emitText(mem, 108, 97, 114);
    emitText(mem, 101, 32, 105);
    emitText(mem, 51, 50, 32);
    emitText(mem, 64, 112, 117);
    emitText(mem, 116, 115, 40);
    emitText(mem, 112, 116, 114);
    emitText(mem, 41, 10, -1);
    let node: *Integer32 = head;
    let base: *Integer32 = 262144;
    while node > 0 {
        if isEqual(mem[node], 260) { emitFunction(mem, node, base); }
        base = node + 6;
        node = mem[node + 5];
    }
    // LLVM: 'define i32 @main() {\n'
    emitText(mem, 100, 101, 102);
    emitText(mem, 105, 110, 101);
    emitText(mem, 32, 105, 51);
    emitText(mem, 50, 32, 64);
    emitText(mem, 109, 97, 105);
    emitText(mem, 110, 40, 41);
    emitText(mem, 32, 123, 10);
    emitEntry(mem, 262144, mem[2], true);
    mem[9] = 0;
    if emitStatements(mem, head, 0, 0, true) {
        // LLVM: '  ret i32 0\n'
        emitText(mem, 32, 32, 114);
        emitText(mem, 101, 116, 32);
        emitText(mem, 105, 51, 50);
        emitText(mem, 32, 48, 10);
    }
    // LLVM: '}\n'
    emitText(mem, 125, 10, -1);
    return 0;
};

let flushOutput = function(mem: Buffer): Integer32 {
    let slot: *Integer32 = 557056;
    while slot < mem[3] {
        if writeByte(mem[slot]) < 0 { fail(); }
        slot = slot + 1;
    }
    return 0;
};

let arena = buffer(1048576);
loadSource(arena);
tokenize(arena);
let program = parseSource(arena);
emitProgram(arena, program);
flushOutput(arena);
