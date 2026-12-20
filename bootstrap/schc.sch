// Schepfung bootstrap compiler. See README.md for the arena layout.
let Token = record {
    kind: Integer32;
    byteOffset: Integer32;
    byteLength: Integer32;
};

let Binding = record {
    token: Integer32;
    typeCode: Integer32;
    registerId: Integer32;
    mutableFlag: Boolean;
};

let EmptyNode = record { reserved: Integer32; };
let IfNode = record {
    condition: Integer32;
    thenBlock: Integer32;
    elseBlock: Integer32;
};
let WhileNode = record { condition: Integer32; body: Integer32; };
let CallNode = record { arguments: Integer32; bufferType: Integer32; };
let BinaryNode = record { left: Integer32; right: Integer32; };
let SyntaxNode = EmptyNode | IfNode | WhileNode | CallNode | BinaryNode;

let ExpressionInfo = record { typeCode: Integer32; argumentRegister: Integer32; };

let errorNumber = function(value: Integer32): Integer32 {
    let quotient = value / 10;
    if quotient > 0 { errorNumber(quotient); }
    return writeErrorByte(b'0' + value % 10);
};

let reject = function(offset: Integer32, code: Integer32): Integer32 {
    errorNumber(offset);
    writeErrorByte(b':');
    errorNumber(code);
    writeErrorByte(b'\n');
    fail();
};

let isDigit = function(byte: Integer32): Boolean {
    return b'0' <= byte && byte <= b'9';
};

let isNameStart = function(byte: Integer32): Boolean {
    return (b'A' <= byte && byte <= b'Z') || (b'a' <= byte && byte <= b'z') || (byte == b'_');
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
    if (size == 3)
        && (byteAt(mem, start + 0) == b'l')
        && (byteAt(mem, start + 1) == b'e')
        && (byteAt(mem, start + 2) == b't') {
        return 259;
    }
    // function
    if (size == 8)
        && (byteAt(mem, start + 0) == b'f')
        && (byteAt(mem, start + 1) == b'u')
        && (byteAt(mem, start + 2) == b'n')
        && (byteAt(mem, start + 3) == b'c')
        && (byteAt(mem, start + 4) == b't')
        && (byteAt(mem, start + 5) == b'i')
        && (byteAt(mem, start + 6) == b'o')
        && (byteAt(mem, start + 7) == b'n') {
        return 260;
    }
    // return
    if (size == 6)
        && (byteAt(mem, start + 0) == b'r')
        && (byteAt(mem, start + 1) == b'e')
        && (byteAt(mem, start + 2) == b't')
        && (byteAt(mem, start + 3) == b'u')
        && (byteAt(mem, start + 4) == b'r')
        && (byteAt(mem, start + 5) == b'n') {
        return 261;
    }
    // if
    if (size == 2)
        && (byteAt(mem, start + 0) == b'i')
        && (byteAt(mem, start + 1) == b'f') {
        return 262;
    }
    // else
    if (size == 4)
        && (byteAt(mem, start + 0) == b'e')
        && (byteAt(mem, start + 1) == b'l')
        && (byteAt(mem, start + 2) == b's')
        && (byteAt(mem, start + 3) == b'e') {
        return 263;
    }
    // while
    if (size == 5)
        && (byteAt(mem, start + 0) == b'w')
        && (byteAt(mem, start + 1) == b'h')
        && (byteAt(mem, start + 2) == b'i')
        && (byteAt(mem, start + 3) == b'l')
        && (byteAt(mem, start + 4) == b'e') {
        return 264;
    }
    // break
    if (size == 5)
        && (byteAt(mem, start + 0) == b'b')
        && (byteAt(mem, start + 1) == b'r')
        && (byteAt(mem, start + 2) == b'e')
        && (byteAt(mem, start + 3) == b'a')
        && (byteAt(mem, start + 4) == b'k') {
        return 265;
    }
    // continue
    if (size == 8)
        && (byteAt(mem, start + 0) == b'c')
        && (byteAt(mem, start + 1) == b'o')
        && (byteAt(mem, start + 2) == b'n')
        && (byteAt(mem, start + 3) == b't')
        && (byteAt(mem, start + 4) == b'i')
        && (byteAt(mem, start + 5) == b'n')
        && (byteAt(mem, start + 6) == b'u')
        && (byteAt(mem, start + 7) == b'e') {
        return 266;
    }
    // true
    if (size == 4)
        && (byteAt(mem, start + 0) == b't')
        && (byteAt(mem, start + 1) == b'r')
        && (byteAt(mem, start + 2) == b'u')
        && (byteAt(mem, start + 3) == b'e') {
        return 267;
    }
    // false
    if (size == 5)
        && (byteAt(mem, start + 0) == b'f')
        && (byteAt(mem, start + 1) == b'a')
        && (byteAt(mem, start + 2) == b'l')
        && (byteAt(mem, start + 3) == b's')
        && (byteAt(mem, start + 4) == b'e') {
        return 268;
    }
    // Integer32
    if (size == 9)
        && (byteAt(mem, start + 0) == b'I')
        && (byteAt(mem, start + 1) == b'n')
        && (byteAt(mem, start + 2) == b't')
        && (byteAt(mem, start + 3) == b'e')
        && (byteAt(mem, start + 4) == b'g')
        && (byteAt(mem, start + 5) == b'e')
        && (byteAt(mem, start + 6) == b'r')
        && (byteAt(mem, start + 7) == b'3')
        && (byteAt(mem, start + 8) == b'2') {
        return 269;
    }
    // Boolean
    if (size == 7)
        && (byteAt(mem, start + 0) == b'B')
        && (byteAt(mem, start + 1) == b'o')
        && (byteAt(mem, start + 2) == b'o')
        && (byteAt(mem, start + 3) == b'l')
        && (byteAt(mem, start + 4) == b'e')
        && (byteAt(mem, start + 5) == b'a')
        && (byteAt(mem, start + 6) == b'n') {
        return 270;
    }
    // print
    if (size == 5)
        && (byteAt(mem, start + 0) == b'p')
        && (byteAt(mem, start + 1) == b'r')
        && (byteAt(mem, start + 2) == b'i')
        && (byteAt(mem, start + 3) == b'n')
        && (byteAt(mem, start + 4) == b't') {
        return 271;
    }
    // buffer
    if (size == 6)
        && (byteAt(mem, start + 0) == b'b')
        && (byteAt(mem, start + 1) == b'u')
        && (byteAt(mem, start + 2) == b'f')
        && (byteAt(mem, start + 3) == b'f')
        && (byteAt(mem, start + 4) == b'e')
        && (byteAt(mem, start + 5) == b'r') {
        return 272;
    }
    // readByte
    if (size == 8)
        && (byteAt(mem, start + 0) == b'r')
        && (byteAt(mem, start + 1) == b'e')
        && (byteAt(mem, start + 2) == b'a')
        && (byteAt(mem, start + 3) == b'd')
        && (byteAt(mem, start + 4) == b'B')
        && (byteAt(mem, start + 5) == b'y')
        && (byteAt(mem, start + 6) == b't')
        && (byteAt(mem, start + 7) == b'e') {
        return 273;
    }
    // writeByte
    if (size == 9)
        && (byteAt(mem, start + 0) == b'w')
        && (byteAt(mem, start + 1) == b'r')
        && (byteAt(mem, start + 2) == b'i')
        && (byteAt(mem, start + 3) == b't')
        && (byteAt(mem, start + 4) == b'e')
        && (byteAt(mem, start + 5) == b'B')
        && (byteAt(mem, start + 6) == b'y')
        && (byteAt(mem, start + 7) == b't')
        && (byteAt(mem, start + 8) == b'e') {
        return 274;
    }
    // Buffer
    if (size == 6)
        && (byteAt(mem, start + 0) == b'B')
        && (byteAt(mem, start + 1) == b'u')
        && (byteAt(mem, start + 2) == b'f')
        && (byteAt(mem, start + 3) == b'f')
        && (byteAt(mem, start + 4) == b'e')
        && (byteAt(mem, start + 5) == b'r') {
        return 279;
    }
    // writeErrorByte
    if (size == 14)
        && (byteAt(mem, start + 0) == b'w')
        && (byteAt(mem, start + 1) == b'r')
        && (byteAt(mem, start + 2) == b'i')
        && (byteAt(mem, start + 3) == b't')
        && (byteAt(mem, start + 4) == b'e')
        && (byteAt(mem, start + 5) == b'E')
        && (byteAt(mem, start + 6) == b'r')
        && (byteAt(mem, start + 7) == b'r')
        && (byteAt(mem, start + 8) == b'o')
        && (byteAt(mem, start + 9) == b'r')
        && (byteAt(mem, start + 10) == b'B')
        && (byteAt(mem, start + 11) == b'y')
        && (byteAt(mem, start + 12) == b't')
        && (byteAt(mem, start + 13) == b'e') {
        return 280;
    }
    // fail
    if (size == 4)
        && (byteAt(mem, start + 0) == b'f')
        && (byteAt(mem, start + 1) == b'a')
        && (byteAt(mem, start + 2) == b'i')
        && (byteAt(mem, start + 3) == b'l') {
        return 281;
    }
    // copyBytes
    if (size == 9)
        && (byteAt(mem, start + 0) == b'c')
        && (byteAt(mem, start + 1) == b'o')
        && (byteAt(mem, start + 2) == b'p')
        && (byteAt(mem, start + 3) == b'y')
        && (byteAt(mem, start + 4) == b'B')
        && (byteAt(mem, start + 5) == b'y')
        && (byteAt(mem, start + 6) == b't')
        && (byteAt(mem, start + 7) == b'e')
        && (byteAt(mem, start + 8) == b's') {
        return 286;
    }
    if size == 6 && byteAt(mem, start) == b'r' && byteAt(mem, start + 1) == b'e'
        && byteAt(mem, start + 2) == b'c' && byteAt(mem, start + 3) == b'o'
        && byteAt(mem, start + 4) == b'r' && byteAt(mem, start + 5) == b'd' {
        return 287;
    }
    if size == 5 && byteAt(mem, start) == b'm' && byteAt(mem, start + 1) == b'a'
        && byteAt(mem, start + 2) == b't' && byteAt(mem, start + 3) == b'c'
        && byteAt(mem, start + 4) == b'h' {
        return 288;
    }
    return 257;
};

let punctuation = function(byte: Integer32, next: Integer32): Integer32 {
    if (byte == b'&') && (next == b'&') { return 275; }
    if (byte == b'|') && (next == b'|') { return 276; }
    if (byte == b'<') && (next == b'=') { return 277; }
    if (byte == b'>') && (next == b'=') { return 278; }
    if (byte == b'=') && (next == b'=') { return 282; }
    if (byte == b'!') && (next == b'=') { return 283; }
    if (byte == b'&') || (byte == b'%') || (byte == b'/') || (byte == b'.') || (byte == b'|') { return byte; }
    if (b'(' <= byte && byte <= b'-')
        || (b':' <= byte && byte <= b'>') || (byte == b'!')
        || (byte == b'[') || (byte == b']') || (byte == b'{') || (byte == b'}') {
        return byte;
    }
    return 0;
};

let hexDigit = function(byte: Integer32): Integer32 {
    if isDigit(byte) { return byte - b'0'; }
    if b'A' <= byte && byte <= b'F' { return byte - b'A' + 10; }
    if b'a' <= byte && byte <= b'f' { return byte - b'a' + 10; }
    return -1;
};

let literalByte = function(mem: Buffer, offset: Integer32): Integer32 {
    let byte = byteAt(mem, offset);
    if byte < 32 || byte > b'~' { reject(offset, 3); }
    if (byte != b'\\') { return byte; }
    let escape = byteAt(mem, offset + 1);
    if (escape == b'n') { return b'\n'; }
    if (escape == b'r') { return b'\r'; }
    if (escape == b't') { return b'\t'; }
    if (escape == b'0') { return 0; }
    if (escape == b'\\') || (escape == b'\'') || (escape == b'"') { return escape; }
    if (escape == b'x') {
        let high = hexDigit(byteAt(mem, offset + 2));
        let low = hexDigit(byteAt(mem, offset + 3));
        if high >= 0 && low >= 0 { return high * 16 + low; }
    }
    reject(offset, 3);
    return 0;
};

let literalWidth = function(mem: Buffer, offset: Integer32): Integer32 {
    if (byteAt(mem, offset) != b'\\') { return 1; }
    if (byteAt(mem, offset + 1) == b'x') { return 4; }
    return 2;
};

let tokenize = function(mem: Buffer,
        tokens: Buffer<Token>): Integer32 {
    let offset: *Integer32 = 0;
    let slot: *Integer32 = 1;
    while true {
        let byte = byteAt(mem, offset);
        let next = byteAt(mem, offset + 1);
        if (byte == b' ') || (b'\t' <= byte && byte <= b'\r') {
            offset = offset + 1;
            continue;
        }
        if (byte == b'/') && (next == b'/') {
            offset = offset + 2;
            while offset < mem[0] && (byteAt(mem, offset) != b'\n') {
                offset = offset + 1;
            }
            continue;
        }
        let start = offset;
        let kind: *Integer32 = 256;
        if (byte == b'b') && ((next == b'\'') || (next == b'"')) {
            offset = offset + 2;
            let size: *Integer32 = 0;
            while (byteAt(mem, offset) != next) {
                literalByte(mem, offset);
                size = size + 1;
                offset = offset + literalWidth(mem, offset);
            }
            offset = offset + 1;
            kind = 285;
            if (next == b'\'') {
                if (size != 1) { reject(start, 3); }
                kind = 284;
            }
        } else {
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
                        if (kind == 0) { reject(start, 3); }
                        offset = offset + 1;
                        if (275 <= kind && kind <= 278) || (282 <= kind && kind <= 283) { offset = offset + 1; }
                    }
                }
            }
        }
        if slot >= 43681 { reject(start, 1); }
        tokens[slot] = Token { kind: kind, byteOffset: start, byteLength: offset - start };
        if (kind == 256) { return slot; }
        slot = slot + 1;
    }
};

let current = function(mem: Buffer,
        tokens: Buffer<Token>): Integer32 {
    return tokens[mem[1]].kind;
};

let advance = function(mem: Buffer): Integer32 {
    let token = mem[1];
    mem[1] = token + 1;
    return token;
};

let accept = function(mem: Buffer,
        tokens: Buffer<Token>, kind: Integer32): Integer32 {
    if (current(mem, tokens) == kind) { return advance(mem); }
    return 0;
};

let expect = function(mem: Buffer,
        tokens: Buffer<Token>, kind: Integer32): Integer32 {
    let token = accept(mem, tokens, kind);
    if (token == 0) { reject(tokens[mem[1]].byteOffset, 4); }
    return token;
};

let expectType = function(mem: Buffer,
        tokens: Buffer<Token>, bufferFlag: Boolean): Integer32 {
    if bufferFlag && accept(mem, tokens, 38) > 0 {
        expect(mem, tokens, 42);
        return 2000000 + expect(mem, tokens, 257);
    }
    let kind = current(mem, tokens);
    if (kind == 269) || (kind == 270) || (bufferFlag && (kind == 279)) {
        advance(mem);
        if kind == 279 && accept(mem, tokens, 60) > 0 {
            let name = expect(mem, tokens, 257);
            expect(mem, tokens, 62);
            return 0 - name;
        }
        return kind;
    }
    reject(tokens[mem[1]].byteOffset, 4);
    return 0;
};

let nodeIndex = function(node: Integer32): Integer32 {
    return (node - 262144) / 6;
};

let addNode = function(mem: Buffer,
        syntax: Buffer<SyntaxNode>,
        tokens: Buffer<Token>, kind: Integer32, token: Integer32,
        first: Integer32, second: Integer32, third: Integer32): Integer32 {
    let slot = mem[2];
    if slot + 6 > 450000 { reject(tokens[token].byteOffset, 1); }
    mem[slot] = kind;
    mem[slot + 1] = token;
    let index = nodeIndex(slot);
    if kind == 262 {
        syntax[index] = IfNode { condition: first, thenBlock: second, elseBlock: third };
    } else {
        if kind == 264 {
            syntax[index] = WhileNode { condition: first, body: second };
        } else {
            if kind == 1004 {
                syntax[index] = CallNode { arguments: first, bufferType: second };
            } else {
                if kind == 1003 {
                    syntax[index] = BinaryNode { left: first, right: second };
                } else {
                    mem[slot + 2] = first;
                    mem[slot + 3] = second;
                    mem[slot + 4] = third;
                }
            }
        }
    }
    mem[slot + 5] = 0;
    mem[2] = slot + 6;
    return slot;
};

let nodePart = function(mem: Buffer,
        syntax: Buffer<SyntaxNode>, node: Integer32, part: Integer32): Integer32 {
    let kind = mem[node];
    if kind != 262 && kind != 264 && kind != 1004 && kind != 1003 {
        return mem[node + 2 + part];
    }
    match syntax[nodeIndex(node)] {
        EmptyNode(empty) { return empty.reserved; }
        IfNode(branch) {
            if part == 0 { return branch.condition; }
            if part == 1 { return branch.thenBlock; }
            return branch.elseBlock;
        }
        WhileNode(loop) {
            if part == 0 { return loop.condition; }
            return loop.body;
        }
        CallNode(call) {
            if part == 0 { return call.arguments; }
            return call.bufferType;
        }
        BinaryNode(binary) {
            if part == 0 { return binary.left; }
            return binary.right;
        }
    }
};

let appendNode = function(mem: Buffer, head: Integer32, tail: Integer32, node: Integer32): Integer32 {
    if tail > 0 {
        mem[tail + 5] = node;
        return head;
    }
    return node;
};

let precedence = function(kind: Integer32): Integer32 {
    if (kind == 61) { return 1; }
    if (kind == 276) { return 2; }
    if (kind == 275) { return 3; }
    if (kind == 60) || (kind == 62) || (kind == 277) || (kind == 278)
        || (kind == 282) || (kind == 283) { return 4; }
    if (kind == 43) || (kind == 45) { return 5; }
    if (kind == 42) || (kind == 47) || (kind == 37) { return 6; }
    return 0;
};

let parseExpression = function(mem: Buffer,
        syntax: Buffer<SyntaxNode>,
        tokens: Buffer<Token>, minimum: Integer32, depth: Integer32): Integer32 {
    let token = mem[1];
    let kind = current(mem, tokens);
    if depth >= 128 { reject(tokens[token].byteOffset, 1); }
    let left: *Integer32 = 0;
    if kind == 33 || kind == 45 || kind == 38 || kind == 42 {
        advance(mem);
        left = addNode(mem, syntax, tokens, 1002, token, parseExpression(mem, syntax, tokens, 7, depth + 1), 0, 0);
    } else {
        if accept(mem, tokens, 40) > 0 {
            left = parseExpression(mem, syntax, tokens, 1, depth + 1);
            expect(mem, tokens, 41);
        } else {
            let nameFlag = (kind == 257) || (271 <= kind && kind <= 274)
                || (kind == 280) || (kind == 281) || (kind == 286);
            if !(nameFlag || (kind == 258) || (kind == 267) || (kind == 268)
                    || (kind == 284) || (kind == 285)) {
                reject(tokens[token].byteOffset, 4);
            }
            advance(mem);
            let bufferType: *Integer32 = 0;
            if kind == 272 && accept(mem, tokens, 60) > 0 {
                bufferType = expect(mem, tokens, 257);
                expect(mem, tokens, 62);
                if current(mem, tokens) != 40 { reject(tokens[token].byteOffset, 4); }
            }
            if kind == 257 && current(mem, tokens) == 123
                    && tokens[mem[1] + 1].kind == 257 && tokens[mem[1] + 2].kind == 58 {
                advance(mem);
                let fields: *Integer32 = 0;
                let last: *Integer32 = 0;
                while true {
                    let field = expect(mem, tokens, 257);
                    expect(mem, tokens, 58);
                    let value = parseExpression(mem, syntax, tokens, 1, depth + 1);
                    let initializer = addNode(mem, syntax, tokens, 1016, field, value, 0, 0);
                    fields = appendNode(mem, fields, last, initializer);
                    last = initializer;
                    if accept(mem, tokens, 44) == 0 { break; }
                    if current(mem, tokens) == 125 { break; }
                }
                expect(mem, tokens, 125);
                left = addNode(mem, syntax, tokens, 1015, token, fields, 0, 0);
            } else {
                if nameFlag && accept(mem, tokens, 40) > 0 {
                    let head: *Integer32 = 0;
                    let tail: *Integer32 = 0;
                    if (current(mem, tokens) != 41) {
                        while true {
                            let argument = parseExpression(mem, syntax, tokens, 1, depth + 1);
                            head = appendNode(mem, head, tail, argument);
                            tail = argument;
                            if (accept(mem, tokens, 44) == 0) { break; }
                        }
                    }
                    expect(mem, tokens, 41);
                    left = addNode(mem, syntax, tokens, 1004, token, head, bufferType, 0);
                } else {
                    left = addNode(mem, syntax, tokens, 1001, token, 0, 0, 0);
                }
            }
        }
        while current(mem, tokens) == 91 || current(mem, tokens) == 46 {
            if accept(mem, tokens, 46) > 0 {
                let field = expect(mem, tokens, 257);
                left = addNode(mem, syntax, tokens, 1017, field, left, 0, 0);
            } else {
                let bracket = advance(mem);
                let index = parseExpression(mem, syntax, tokens, 1, depth + 1);
                expect(mem, tokens, 93);
                left = addNode(mem, syntax, tokens, 1005, bracket, left, index, 0);
            }
        }
    }
    while precedence(current(mem, tokens)) >= minimum {
        let operator = advance(mem);
        let power = precedence(tokens[operator].kind);
        let rightMinimum: *Integer32 = power + 1;
        if (tokens[operator].kind == 61) { rightMinimum = power; }
        let right = parseExpression(mem, syntax, tokens, rightMinimum, depth + 1);
        left = addNode(mem, syntax, tokens, 1003, operator, left, right, 0);
    }
    return left;
};

let parseStatement = function(mem: Buffer,
        syntax: Buffer<SyntaxNode>,
        tokens: Buffer<Token>, mode: Integer32, depth: Integer32): Integer32 {
    // mode 0 is a top-level statement, 1 a nested statement, 2 a required block.
    let token = mem[1];
    let kind = current(mem, tokens);
    if depth >= 128 { reject(tokens[token].byteOffset, 1); }
    if (mode == 2) {
        expect(mem, tokens, 123);
        let head: *Integer32 = 0;
        let tail: *Integer32 = 0;
        while (current(mem, tokens) != 125) && (current(mem, tokens) != 256) {
            let statement = parseStatement(mem, syntax, tokens, 1, depth + 1);
            head = appendNode(mem, head, tail, statement);
            tail = statement;
        }
        expect(mem, tokens, 125);
        return addNode(mem, syntax, tokens, 1010, token, head, 0, 0);
    }
    if (kind == 262) || (kind == 264) {
        advance(mem);
        let condition = parseExpression(mem, syntax, tokens, 1, 0);
        let body = parseStatement(mem, syntax, tokens, 2, depth + 1);
        let alternate: *Integer32 = 0;
        if (kind == 262) && accept(mem, tokens, 263) > 0 {
            alternate = parseStatement(mem, syntax, tokens, 2, depth + 1);
        }
        return addNode(mem, syntax, tokens, kind, token, condition, body, alternate);
    }
    if kind == 288 {
        advance(mem);
        let value = parseExpression(mem, syntax, tokens, 1, 0);
        expect(mem, tokens, 123);
        let head: *Integer32 = 0;
        let tail: *Integer32 = 0;
        while current(mem, tokens) != 125 {
            let typeName = expect(mem, tokens, 257);
            expect(mem, tokens, 40);
            let binding = expect(mem, tokens, 257);
            expect(mem, tokens, 41);
            let block = parseStatement(mem, syntax, tokens, 2, depth + 1);
            let arm = addNode(mem, syntax, tokens, 1020, typeName, binding, block, 0);
            head = appendNode(mem, head, tail, arm);
            tail = arm;
        }
        expect(mem, tokens, 125);
        return addNode(mem, syntax, tokens, 288, token, value, head, 0);
    }
    if (kind == 265) || (kind == 266) {
        advance(mem);
        expect(mem, tokens, 59);
        return addNode(mem, syntax, tokens, kind, token, 0, 0, 0);
    }
    if accept(mem, tokens, 259) > 0 {
        let name = expect(mem, tokens, 257);
        let annotation: *Integer32 = 0;
        let bindingKind: *Integer32 = 259;
        if accept(mem, tokens, 58) > 0 {
            if accept(mem, tokens, 42) > 0 { bindingKind = 1011; }
            if current(mem, tokens) == 257 {
                annotation = 100000 + advance(mem);
            } else {
                annotation = expectType(mem, tokens, false);
            }
        }
        expect(mem, tokens, 61);
        if accept(mem, tokens, 287) > 0 {
            if mode > 0 || annotation > 0 { reject(tokens[name].byteOffset, 4); }
            expect(mem, tokens, 123);
            let fields: *Integer32 = 0;
            let last: *Integer32 = 0;
            let count: *Integer32 = 0;
            while current(mem, tokens) != 125 {
                let field = expect(mem, tokens, 257);
                expect(mem, tokens, 58);
                let code = expectType(mem, tokens, false);
                expect(mem, tokens, 59);
                let node = addNode(mem, syntax, tokens, 1018, field, code, count, 0);
                count = count + 1;
                fields = appendNode(mem, fields, last, node);
                last = node;
            }
            expect(mem, tokens, 125);
            expect(mem, tokens, 59);
            if count == 0 { reject(tokens[name].byteOffset, 6); }
            return addNode(mem, syntax, tokens, 287, name, fields, count, 0);
        }
        if accept(mem, tokens, 260) > 0 {
            if mode > 0 || annotation > 0 { reject(tokens[name].byteOffset, 4); }
            expect(mem, tokens, 40);
            let head: *Integer32 = 0;
            let tail: *Integer32 = 0;
            if (current(mem, tokens) != 41) {
                while true {
                    let parameter = expect(mem, tokens, 257);
                    expect(mem, tokens, 58);
                    let parameterType = expectType(mem, tokens, true);
                    let node = addNode(mem, syntax, tokens, 1012, parameter, parameterType, 0, 0);
                    head = appendNode(mem, head, tail, node);
                    tail = node;
                    if (accept(mem, tokens, 44) == 0) { break; }
                }
            }
            expect(mem, tokens, 41);
            expect(mem, tokens, 58);
            let result = expectType(mem, tokens, false);
            let body = parseStatement(mem, syntax, tokens, 2, depth + 1);
            expect(mem, tokens, 59);
            return addNode(mem, syntax, tokens, 260, name, head, result, body);
        }
        if current(mem, tokens) == 257 && tokens[mem[1] + 1].kind == 124 {
            if mode > 0 || annotation > 0 { reject(tokens[name].byteOffset, 4); }
            let head: *Integer32 = 0;
            let tail: *Integer32 = 0;
            while true {
                let member = expect(mem, tokens, 257);
                let entry = addNode(mem, syntax, tokens, 1021, member, 0, 0, 0);
                head = appendNode(mem, head, tail, entry);
                tail = entry;
                if accept(mem, tokens, 124) == 0 { break; }
            }
            expect(mem, tokens, 59);
            return addNode(mem, syntax, tokens, 1022, name, head, 0, 0);
        }
        let initializer = parseExpression(mem, syntax, tokens, 1, 0);
        expect(mem, tokens, 59);
        return addNode(mem, syntax, tokens, bindingKind, name, annotation, initializer, 0);
    }
    if accept(mem, tokens, 261) > 0 {
        let result = parseExpression(mem, syntax, tokens, 1, 0);
        expect(mem, tokens, 59);
        return addNode(mem, syntax, tokens, 261, token, result, 0, 0);
    }
    let expression = parseExpression(mem, syntax, tokens, 1, 0);
    if !((mem[expression] == 1004)
            || ((mem[expression] == 1003) && (tokens[mem[expression + 1]].kind == 61))) {
        reject(tokens[token].byteOffset, 4);
    }
    expect(mem, tokens, 59);
    return addNode(mem, syntax, tokens, 1013, token, expression, 0, 0);
};

let parseSource = function(mem: Buffer,
        syntax: Buffer<SyntaxNode>,
        tokens: Buffer<Token>): Integer32 {
    let head: *Integer32 = 0;
    let tail: *Integer32 = 0;
    mem[1] = 1;
    mem[2] = 262144;
    while (current(mem, tokens) != 256) {
        let node = parseStatement(mem, syntax, tokens, 0, 0);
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

let emitDigits = function(mem: Buffer, negative: Integer32): Integer32 {
    let quotient = negative / 10;
    if quotient != 0 { emitDigits(mem, quotient); }
    return emitByte(mem, b'0' - (negative % 10));
};

let emitNumber = function(mem: Buffer, value: Integer32): Integer32 {
    // The negative range holds the signed minimum without overflow.
    if value < 0 {
        emitByte(mem, b'-');
        return emitDigits(mem, value);
    }
    return emitDigits(mem, 0 - value);
};

let freshId = function(mem: Buffer): Integer32 {
    mem[4] = mem[4] + 1;
    return mem[4];
};

let emitRegister = function(mem: Buffer, id: Integer32): Integer32 {
    mem[3] = copyBytes(mem, mem[3], b"%r");
    return emitNumber(mem, id);
};

let startInstruction = function(mem: Buffer): Integer32 {
    let id = freshId(mem);
    mem[3] = copyBytes(mem, mem[3], b"  ");
    emitRegister(mem, id);
    mem[3] = copyBytes(mem, mem[3], b" = ");
    return id;
};

let emitLabel = function(mem: Buffer, id: Integer32): Integer32 {
    emitByte(mem, b'L');
    emitNumber(mem, id);
    mem[3] = copyBytes(mem, mem[3], b":\n");
    mem[5] = id;
    return 0;
};

let emitLabelRef = function(mem: Buffer, id: Integer32): Integer32 {
    mem[3] = copyBytes(mem, mem[3], b"%L");
    return emitNumber(mem, id);
};

let jump = function(mem: Buffer, id: Integer32): Integer32 {
    mem[3] = copyBytes(mem, mem[3], b"  br label ");
    emitLabelRef(mem, id);
    return emitByte(mem, b'\n');
};

let jumpIf = function(mem: Buffer, condition: Integer32, yes: Integer32, no: Integer32): Integer32 {
    let bit = startInstruction(mem);
    mem[3] = copyBytes(mem, mem[3], b"icmp ne i32 ");
    emitRegister(mem, condition);
    mem[3] = copyBytes(mem, mem[3], b", 0\n  br i1 ");
    emitRegister(mem, bit);
    mem[3] = copyBytes(mem, mem[3], b", label ");
    emitLabelRef(mem, yes);
    mem[3] = copyBytes(mem, mem[3], b", label ");
    emitLabelRef(mem, no);
    return emitByte(mem, b'\n');
};

let integerLiteral = function(mem: Buffer,
        tokens: Buffer<Token>, token: Integer32, negativeFlag: Boolean): Integer32 {
    let start = tokens[token].byteOffset;
    let end = start + tokens[token].byteLength;
    let position: *Integer32 = start;
    let result: *Integer32 = 0;
    let last: *Integer32 = 7;
    if negativeFlag { last = 8; }
    while position < end {
        let digit = byteAt(mem, position) - b'0';
        if result < -214748364 || ((result == -214748364) && digit > last) {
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
    mem[3] = copyBytes(mem, mem[3], b"add i32 0, ");
    emitNumber(mem, value);
    emitByte(mem, b'\n');
    return id;
};

let sameName = function(mem: Buffer,
        tokens: Buffer<Token>, first: Integer32, second: Integer32): Boolean {
    let size = tokens[first].byteLength;
    if (size != tokens[second].byteLength) { return false; }
    let index: *Integer32 = 0;
    while index < size {
        if (byteAt(mem, tokens[first].byteOffset + index) != byteAt(mem, tokens[second].byteOffset + index)) {
            return false;
        }
        index = index + 1;
    }
    return true;
};

let bind = function(mem: Buffer,
        tokens: Buffer<Token>,
        bindings: Buffer<Binding>, token: Integer32, typeCode: Integer32,
        pointer: Integer32, mutableFlag: Boolean): Integer32 {
    let slot = mem[6];
    if slot >= 8193 { reject(tokens[token].byteOffset, 1); }
    bindings[slot] = Binding {
        token: token, typeCode: typeCode, registerId: pointer, mutableFlag: mutableFlag,
    };
    mem[6] = slot + 1;
    return slot;
};

let findBinding = function(mem: Buffer,
        tokens: Buffer<Token>,
        bindings: Buffer<Binding>, token: Integer32): Integer32 {
    let slot: *Integer32 = mem[6] - 1;
    while slot > 0 {
        if sameName(mem, tokens, bindings[slot].token, token) { return slot; }
        slot = slot - 1;
    }
    return 0;
};

// A type code above one million denotes a borrowed named record.
let isBorrow = function(code: Integer32): Boolean {
    return code >= 1000000;
};

let isAggregate = function(code: Integer32): Boolean {
    return 262144 <= code && code < 1000000;
};

let findFunction = function(mem: Buffer,
        tokens: Buffer<Token>, token: Integer32): Integer32 {
    let node: *Integer32 = mem[7];
    let result: *Integer32 = 0;
    while node > 0 && node <= mem[8] {
        if (mem[node] == 260) && sameName(mem, tokens, mem[node + 1], token) {
            result = node;
        }
        node = mem[node + 5];
    }
    return result;
};

// Record declarations use their AST node as a nominal type code.
// Negative record codes denote a buffer borrowing that record type.
let findRecord = function(mem: Buffer,
        tokens: Buffer<Token>, token: Integer32, limit: Integer32): Integer32 {
    let node: *Integer32 = mem[7];
    while node > 0 && node < limit {
        if (mem[node] == 287 || mem[node] == 1022) && sameName(mem, tokens, mem[node + 1], token) { return node; }
        node = mem[node + 5];
    }
    return 0;
};

let requireRecord = function(mem: Buffer,
        tokens: Buffer<Token>, token: Integer32, limit: Integer32): Integer32 {
    let recordNode = findRecord(mem, tokens, token, limit);
    if recordNode == 0 { reject(tokens[token].byteOffset, 7); }
    return recordNode;
};

let findField = function(mem: Buffer,
        tokens: Buffer<Token>, recordNode: Integer32, token: Integer32): Integer32 {
    let field: *Integer32 = mem[recordNode + 2];
    while field > 0 {
        if sameName(mem, tokens, mem[field + 1], token) { return field; }
        field = mem[field + 5];
    }
    return 0;
};

let hasMember = function(mem: Buffer, unionType: Integer32, recordType: Integer32): Boolean {
    if !isAggregate(unionType) || mem[unionType] != 1022 { return false; }
    let member: *Integer32 = mem[unionType + 2];
    while member > 0 {
        if mem[member + 2] == recordType { return true; }
        member = mem[member + 5];
    }
    return false;
};

let setExpressionType = function(expressionInfo: Buffer<ExpressionInfo>, node: Integer32, code: Integer32): Integer32 {
    expressionInfo[nodeIndex(node)] = ExpressionInfo { typeCode: code, argumentRegister: 0 };
    return code;
};

let requireType = function(mem: Buffer,
        expressionInfo: Buffer<ExpressionInfo>,
        tokens: Buffer<Token>, node: Integer32, expected: Integer32): Integer32 {
    if (expressionInfo[nodeIndex(node)].typeCode != expected) { reject(tokens[mem[node + 1]].byteOffset, 6); }
    return 0;
};

let emitStore = function(mem: Buffer, value: Integer32, pointer: Integer32): Integer32 {
    mem[3] = copyBytes(mem, mem[3], b"  store i32 ");
    emitRegister(mem, value);
    mem[3] = copyBytes(mem, mem[3], b", ptr ");
    emitRegister(mem, pointer);
    return emitByte(mem, b'\n');
};

let emitSlot = function(mem: Buffer, index: Integer32): Integer32 {
    let pointer = startInstruction(mem);
    mem[3] = copyBytes(mem, mem[3], b"getelementptr i32, ptr %slots, i32 ");
    emitNumber(mem, index - mem[13]);
    emitByte(mem, b'\n');
    return pointer;
};


let emitValueType = function(mem: Buffer, code: Integer32): Integer32 {
    if isAggregate(code) {
        emitByte(mem, b'[');
        emitNumber(mem, mem[code + 3]);
        mem[3] = copyBytes(mem, mem[3], b" x i32] ");
    } else {
        if code == 279 || code < 0 || isBorrow(code) {
            mem[3] = copyBytes(mem, mem[3], b"ptr ");
        } else {
            mem[3] = copyBytes(mem, mem[3], b"i32 ");
        }
    }
    return 0;
};

let emitBufferAddress = function(mem: Buffer, bufferId: Integer32, index: Integer32, code: Integer32): Integer32 {
    let address = startInstruction(mem);
    if code < 0 {
        mem[3] = copyBytes(mem, mem[3], b"call ptr @sch.record.address(ptr ");
    } else {
        mem[3] = copyBytes(mem, mem[3], b"call ptr @sch.buffer.address(ptr ");
    }
    emitRegister(mem, bufferId);
    mem[3] = copyBytes(mem, mem[3], b", i32 ");
    emitRegister(mem, index);
    if code < 0 {
        mem[3] = copyBytes(mem, mem[3], b", i32 ");
        emitNumber(mem, mem[0 - code + 3]);
    }
    mem[3] = copyBytes(mem, mem[3], b")\n");
    return address;
};

let bufferCapacity = function(mem: Buffer,
        syntax: Buffer<SyntaxNode>,
        tokens: Buffer<Token>, declaration: Integer32): Integer32 {
    let initializer = mem[declaration + 3];
    if (mem[initializer] != 1004) || (tokens[mem[initializer + 1]].kind != 272) {
        return 0;
    }
    let argument = nodePart(mem, syntax, initializer, 0);
    let offset = tokens[mem[initializer + 1]].byteOffset;
    if (mem[declaration] != 259) || mem[declaration + 2] > 0 || (argument == 0)
            || (mem[argument] != 1001)
            || (tokens[mem[argument + 1]].kind != 258) { reject(offset, 6); }
    let size = integerLiteral(mem, tokens, mem[argument + 1], false);
    if size <= 0 || size > 1048576 { reject(offset, 5); }
    return size;
};

let allocationCode = function(mem: Buffer,
        syntax: Buffer<SyntaxNode>,
        tokens: Buffer<Token>, declaration: Integer32): Integer32 {
    let name = nodePart(mem, syntax, mem[declaration + 3], 1);
    if name == 0 { return 279; }
    return 0 - requireRecord(mem, tokens, name, declaration);
};

let allocationWidth = function(mem: Buffer, code: Integer32): Integer32 {
    if code < 0 { return mem[0 - code + 3]; }
    return 1;
};

let extractCell = function(mem: Buffer, code: Integer32, value: Integer32, index: Integer32): Integer32 {
    let result = startInstruction(mem);
    mem[3] = copyBytes(mem, mem[3], b"extractvalue ");
    emitValueType(mem, code);
    emitRegister(mem, value);
    mem[3] = copyBytes(mem, mem[3], b", ");
    emitNumber(mem, index);
    emitByte(mem, b'\n');
    return result;
};

let insertCell = function(mem: Buffer, code: Integer32, value: Integer32,
        item: Integer32, index: Integer32): Integer32 {
    let result = startInstruction(mem);
    mem[3] = copyBytes(mem, mem[3], b"insertvalue ");
    emitValueType(mem, code);
    if value == 0 { mem[3] = copyBytes(mem, mem[3], b"zeroinitializer"); }
    else { emitRegister(mem, value); }
    mem[3] = copyBytes(mem, mem[3], b", i32 ");
    emitRegister(mem, item);
    mem[3] = copyBytes(mem, mem[3], b", ");
    emitNumber(mem, index);
    emitByte(mem, b'\n');
    return result;
};

let convertAggregate = function(mem: Buffer, tokens: Buffer<Token>, value: Integer32,
        actual: Integer32, expected: Integer32, token: Integer32): Integer32 {
    if actual == expected { return value; }
    if !hasMember(mem, expected, actual) { reject(tokens[token].byteOffset, 6); }
    let tag = emitConstant(mem, actual);
    let result: *Integer32 = insertCell(mem, expected, 0, tag, 0);
    let index: *Integer32 = 0;
    while index < mem[actual + 3] {
        let item = extractCell(mem, actual, value, index);
        result = insertCell(mem, expected, result, item, index + 1);
        index = index + 1;
    }
    return result;
};

let unpackRecord = function(mem: Buffer, value: Integer32, unionType: Integer32,
        recordType: Integer32): Integer32 {
    let result: *Integer32 = 0;
    let index: *Integer32 = 0;
    while index < mem[recordType + 3] {
        let item = extractCell(mem, unionType, value, index + 1);
        result = insertCell(mem, recordType, result, item, index);
        index = index + 1;
    }
    return result;
};

let fillUnion = function(mem: Buffer, pointer: Integer32, capacity: Integer32,
        code: Integer32, value: Integer32): Integer32 {
    let entry = mem[5];
    let loop = freshId(mem);
    let end = freshId(mem);
    let next = freshId(mem);
    jump(mem, loop);
    emitLabel(mem, loop);
    let index = startInstruction(mem);
    mem[3] = copyBytes(mem, mem[3], b"phi i32 [ 0, ");
    emitLabelRef(mem, entry);
    mem[3] = copyBytes(mem, mem[3], b" ], [ ");
    emitRegister(mem, next);
    mem[3] = copyBytes(mem, mem[3], b", ");
    emitLabelRef(mem, loop);
    mem[3] = copyBytes(mem, mem[3], b" ]\n");
    let address = emitBufferAddress(mem, pointer, index, 0 - code);
    mem[3] = copyBytes(mem, mem[3], b"  store ");
    emitValueType(mem, code);
    emitRegister(mem, value);
    mem[3] = copyBytes(mem, mem[3], b", ptr ");
    emitRegister(mem, address);
    mem[3] = copyBytes(mem, mem[3], b"\n  ");
    emitRegister(mem, next);
    mem[3] = copyBytes(mem, mem[3], b" = add i32 ");
    emitRegister(mem, index);
    mem[3] = copyBytes(mem, mem[3], b", 1\n");
    let more = startInstruction(mem);
    mem[3] = copyBytes(mem, mem[3], b"icmp ult i32 ");
    emitRegister(mem, next);
    mem[3] = copyBytes(mem, mem[3], b", ");
    emitNumber(mem, capacity);
    mem[3] = copyBytes(mem, mem[3], b"\n  br i1 ");
    emitRegister(mem, more);
    mem[3] = copyBytes(mem, mem[3], b", label ");
    emitLabelRef(mem, loop);
    mem[3] = copyBytes(mem, mem[3], b", label ");
    emitLabelRef(mem, end);
    emitByte(mem, b'\n');
    return emitLabel(mem, end);
};

let emitByteCopy = function(mem: Buffer,
        tokens: Buffer<Token>, bufferId: Integer32, index: Integer32,
        token: Integer32): Integer32 {
    let start = tokens[token].byteOffset + 2;
    let end = tokens[token].byteOffset + tokens[token].byteLength - 1;
    let offset: *Integer32 = start;
    let size: *Integer32 = 0;
    while offset < end {
        size = size + 1;
        offset = offset + literalWidth(mem, offset);
    }
    let address = startInstruction(mem);
    mem[3] = copyBytes(mem, mem[3], b"call ptr @sch.buffer.range(ptr ");
    emitRegister(mem, bufferId);
    mem[3] = copyBytes(mem, mem[3], b", i32 ");
    emitRegister(mem, index);
    mem[3] = copyBytes(mem, mem[3], b", i32 ");
    emitNumber(mem, size);
    mem[3] = copyBytes(mem, mem[3], b")\n");
    if size > 0 {
        mem[3] = copyBytes(mem, mem[3], b"  store [");
        emitNumber(mem, size);
        mem[3] = copyBytes(mem, mem[3], b" x i32] [");
        offset = start;
        while offset < end {
            if offset > start {
            mem[3] = copyBytes(mem, mem[3], b", ");
            }
            mem[3] = copyBytes(mem, mem[3], b"i32 ");
            emitNumber(mem, literalByte(mem, offset));
            offset = offset + literalWidth(mem, offset);
        }
        mem[3] = copyBytes(mem, mem[3], b"], ptr ");
        emitRegister(mem, address);
        emitByte(mem, b'\n');
    }
    let result = startInstruction(mem);
    mem[3] = copyBytes(mem, mem[3], b"add i32 ");
    emitRegister(mem, index);
    mem[3] = copyBytes(mem, mem[3], b", ");
    emitNumber(mem, size);
    emitByte(mem, b'\n');
    return result;
};

// Return the record binding that owns the storage of a writable expression.
let recordLocation = function(mem: Buffer, tokens: Buffer<Token>, bindings: Buffer<Binding>,
        node: Integer32): Integer32 {
    let target: *Integer32 = node;
    let dereferenced = mem[node] == 1002 && tokens[mem[node + 1]].kind == 42;
    if dereferenced { target = mem[node + 2]; }
    if mem[target] != 1001 || tokens[mem[target + 1]].kind != 257 { return 0; }
    let binding = findBinding(mem, tokens, bindings, mem[target + 1]);
    if binding == 0 { return 0; }
    let code = bindings[binding].typeCode;
    if dereferenced {
        if isBorrow(code) { return binding; }
        return 0;
    }
    if isAggregate(code) && bindings[binding].mutableFlag { return binding; }
    return 0;
};

let locationType = function(bindings: Buffer<Binding>, binding: Integer32): Integer32 {
    let code = bindings[binding].typeCode;
    if isBorrow(code) { return code - 1000000; }
    return code;
};

let emitFieldAddress = function(mem: Buffer, pointer: Integer32, field: Integer32): Integer32 {
    let address = startInstruction(mem);
    mem[3] = copyBytes(mem, mem[3], b"getelementptr i32, ptr ");
    emitRegister(mem, pointer);
    mem[3] = copyBytes(mem, mem[3], b", i32 ");
    emitNumber(mem, field);
    emitByte(mem, b'\n');
    return address;
};

let emitLoad = function(mem: Buffer, code: Integer32, pointer: Integer32): Integer32 {
    let id = startInstruction(mem);
    mem[3] = copyBytes(mem, mem[3], b"load ");
    emitValueType(mem, code);
    mem[3] = copyBytes(mem, mem[3], b", ptr ");
    emitRegister(mem, pointer);
    emitByte(mem, b'\n');
    return id;
};

let emitRecordStore = function(mem: Buffer, code: Integer32,
        value: Integer32, pointer: Integer32): Integer32 {
    mem[3] = copyBytes(mem, mem[3], b"  store ");
    emitValueType(mem, code);
    emitRegister(mem, value);
    mem[3] = copyBytes(mem, mem[3], b", ptr ");
    emitRegister(mem, pointer);
    return emitByte(mem, b'\n');
};

let emitExpression = function(mem: Buffer,
        syntax: Buffer<SyntaxNode>,
        expressionInfo: Buffer<ExpressionInfo>,
        tokens: Buffer<Token>,
        bindings: Buffer<Binding>, node: Integer32, depth: Integer32): Integer32 {
    let category = mem[node];
    let token = mem[node + 1];
    let kind = tokens[token].kind;
    let first = nodePart(mem, syntax, node, 0);
    let second = nodePart(mem, syntax, node, 1);
    if depth >= 128 { reject(tokens[token].byteOffset, 1); }
    setExpressionType(expressionInfo, node, 269);
    if (category == 1001) {
        if (kind == 284) { return emitConstant(mem, literalByte(mem, tokens[token].byteOffset + 2)); }
        if (kind == 285) { reject(tokens[token].byteOffset, 6); }
        if (kind == 258) { return emitConstant(mem, integerLiteral(mem, tokens, token, false)); }
        if (kind == 267) || (kind == 268) {
            setExpressionType(expressionInfo, node, 270);
            if (kind == 267) { return emitConstant(mem, 1); }
            return emitConstant(mem, 0);
        }
        let binding = findBinding(mem, tokens, bindings, token);
        if (binding == 0) { reject(tokens[token].byteOffset, 7); }
        let code = bindings[binding].typeCode;
        setExpressionType(expressionInfo, node, code);
        if code == 279 || code < 0 || isBorrow(code)
                || (isAggregate(code) && !bindings[binding].mutableFlag) {
            return bindings[binding].registerId;
        }
        return emitLoad(mem, code, bindings[binding].registerId);
    }
    if category == 1015 {
        let recordNode = requireRecord(mem, tokens, token, mem[8]);
        if mem[recordNode] != 287 { reject(tokens[token].byteOffset, 6); }
        let initializer: *Integer32 = first;
        let value: *Integer32 = 0;
        let count: *Integer32 = 0;
        while initializer > 0 {
            let name = mem[initializer + 1];
            let field = findField(mem, tokens, recordNode, name);
            if field == 0 { reject(tokens[name].byteOffset, 6); }
            let previous: *Integer32 = first;
            while previous < initializer {
                if sameName(mem, tokens, mem[previous + 1], name) { reject(tokens[name].byteOffset, 6); }
                previous = mem[previous + 5];
            }
            let expression = mem[initializer + 2];
            let item = emitExpression(mem, syntax, expressionInfo, tokens, bindings, expression, depth + 1);
            requireType(mem, expressionInfo, tokens, expression, mem[field + 2]);
            let result = startInstruction(mem);
            mem[3] = copyBytes(mem, mem[3], b"insertvalue ");
            emitValueType(mem, recordNode);
            if value == 0 { mem[3] = copyBytes(mem, mem[3], b"poison"); }
            else { emitRegister(mem, value); }
            mem[3] = copyBytes(mem, mem[3], b", i32 ");
            emitRegister(mem, item);
            mem[3] = copyBytes(mem, mem[3], b", ");
            emitNumber(mem, mem[field + 3]);
            emitByte(mem, b'\n');
            value = result;
            count = count + 1;
            initializer = mem[initializer + 5];
        }
        if count != mem[recordNode + 3] { reject(tokens[token].byteOffset, 6); }
        setExpressionType(expressionInfo, node, recordNode);
        return value;
    }
    if category == 1017 {
        let location = recordLocation(mem, tokens, bindings, first);
        if location > 0 {
            let field = findField(mem, tokens, locationType(bindings, location), token);
            if field == 0 { reject(tokens[token].byteOffset, 6); }
            let address = emitFieldAddress(mem, bindings[location].registerId, mem[field + 3]);
            setExpressionType(expressionInfo, node, mem[field + 2]);
            return emitLoad(mem, mem[field + 2], address);
        }
        let value = emitExpression(mem, syntax, expressionInfo, tokens, bindings, first, depth + 1);
        let recordNode = expressionInfo[nodeIndex(first)].typeCode;
        if !isAggregate(recordNode) || mem[recordNode] != 287 { reject(tokens[token].byteOffset, 6); }
        let field = findField(mem, tokens, recordNode, token);
        if field == 0 { reject(tokens[token].byteOffset, 6); }
        let result = startInstruction(mem);
        mem[3] = copyBytes(mem, mem[3], b"extractvalue ");
        emitValueType(mem, recordNode);
        emitRegister(mem, value);
        mem[3] = copyBytes(mem, mem[3], b", ");
        emitNumber(mem, mem[field + 3]);
        emitByte(mem, b'\n');
        setExpressionType(expressionInfo, node, mem[field + 2]);
        return result;
    }
    if (category == 1005) {
        let bufferId = emitExpression(mem, syntax, expressionInfo, tokens, bindings, first, depth + 1);
        let code = expressionInfo[nodeIndex(first)].typeCode;
        if code != 279 && code >= 0 { reject(tokens[token].byteOffset, 6); }
        if code < 0 { setExpressionType(expressionInfo, node, 0 - code); }
        let index = emitExpression(mem, syntax, expressionInfo, tokens, bindings, second, depth + 1);
        requireType(mem, expressionInfo, tokens, second, 269);
        let address = emitBufferAddress(mem, bufferId, index, code);
        let value = startInstruction(mem);
        mem[3] = copyBytes(mem, mem[3], b"load ");
        emitValueType(mem, expressionInfo[nodeIndex(node)].typeCode);
        mem[3] = copyBytes(mem, mem[3], b", ptr ");
        emitRegister(mem, address);
        emitByte(mem, b'\n');
        return value;
    }
    if (category == 1004) {
        if (kind == 272) || (kind == 281) { reject(tokens[token].byteOffset, 6); }
        if (kind == 286) {
            if (first == 0) { reject(tokens[token].byteOffset, 6); }
            let start = mem[first + 5];
            if (start == 0) { reject(tokens[token].byteOffset, 6); }
            let bytes = mem[start + 5];
            if (bytes == 0) || mem[bytes + 5] > 0 || (mem[bytes] != 1001)
                    || (tokens[mem[bytes + 1]].kind != 285) {
                reject(tokens[token].byteOffset, 6);
            }
            let bufferId = emitExpression(mem, syntax, expressionInfo, tokens, bindings, first, depth + 1);
            requireType(mem, expressionInfo, tokens, first, 279);
            let index = emitExpression(mem, syntax, expressionInfo, tokens, bindings, start, depth + 1);
            requireType(mem, expressionInfo, tokens, start, 269);
            return emitByteCopy(mem, tokens, bufferId, index, mem[bytes + 1]);
        }
        if (kind == 273) {
            if first > 0 { reject(tokens[token].byteOffset, 6); }
            let id = startInstruction(mem);
            mem[3] = copyBytes(mem, mem[3], b"call i32 @sch.io.readByte()\n");
            return id;
        }
        if (kind == 274) || (kind == 280) {
            if (first == 0) || mem[first + 5] > 0 { reject(tokens[token].byteOffset, 6); }
            let value = emitExpression(mem, syntax, expressionInfo, tokens, bindings, first, depth + 1);
            requireType(mem, expressionInfo, tokens, first, 269);
            let id = startInstruction(mem);
            mem[3] = copyBytes(mem, mem[3], b"call i32 @sch.io.write(i32 ");
            if (kind == 274) { emitByte(mem, b'1'); }
            else { emitByte(mem, b'2'); }
            mem[3] = copyBytes(mem, mem[3], b", i32 ");
            emitRegister(mem, value);
            mem[3] = copyBytes(mem, mem[3], b")\n");
            return id;
        }
        if (kind == 271) {
            if (first == 0) || mem[first + 5] > 0 { reject(tokens[token].byteOffset, 6); }
            let value = emitExpression(mem, syntax, expressionInfo, tokens, bindings, first, depth + 1);
            if expressionInfo[nodeIndex(first)].typeCode != 269 && expressionInfo[nodeIndex(first)].typeCode != 270 {
                reject(tokens[token].byteOffset, 6);
            }
            if (expressionInfo[nodeIndex(first)].typeCode == 270) {
                let bit = startInstruction(mem);
                mem[3] = copyBytes(mem, mem[3], b"icmp ne i32 ");
                emitRegister(mem, value);
                mem[3] = copyBytes(mem, mem[3], b", 0\n");
                let stringId = startInstruction(mem);
                mem[3] = copyBytes(mem, mem[3], b"select i1 ");
                emitRegister(mem, bit);
                mem[3] = copyBytes(mem, mem[3], b", ptr @.true, ptr @.false\n  call i32 @puts(ptr ");
                emitRegister(mem, stringId);
                mem[3] = copyBytes(mem, mem[3], b")\n");
            } else {
                mem[3] = copyBytes(mem, mem[3], b"  call i32 (ptr, ...) @printf(ptr @.fmt, i32 ");
                emitRegister(mem, value);
                mem[3] = copyBytes(mem, mem[3], b")\n");
            }
            setExpressionType(expressionInfo, node, 0);
            return 0;
        }
        let functionNode = findFunction(mem, tokens, token);
        if (functionNode == 0) || findBinding(mem, tokens, bindings, token) > 0 { reject(tokens[token].byteOffset, 7); }
        let parameter: *Integer32 = mem[functionNode + 2];
        let argument: *Integer32 = first;
        while argument > 0 && parameter > 0 {
            let value = emitExpression(mem, syntax, expressionInfo, tokens, bindings, argument, depth + 1);
            requireType(mem, expressionInfo, tokens, argument, mem[parameter + 2]);
            expressionInfo[nodeIndex(argument)] = ExpressionInfo {
                typeCode: expressionInfo[nodeIndex(argument)].typeCode, argumentRegister: value,
            };
            argument = mem[argument + 5];
            parameter = mem[parameter + 5];
        }
        if argument > 0 || parameter > 0 { reject(tokens[token].byteOffset, 6); }
        let id = startInstruction(mem);
        mem[3] = copyBytes(mem, mem[3], b"call i32 @f");
        emitNumber(mem, functionNode);
        emitByte(mem, b'(');
        argument = first;
        while argument > 0 {
            if (argument != first) {
                mem[3] = copyBytes(mem, mem[3], b", ");
            }
            emitValueType(mem, expressionInfo[nodeIndex(argument)].typeCode);
            emitRegister(mem, expressionInfo[nodeIndex(argument)].argumentRegister);
            argument = mem[argument + 5];
        }
        mem[3] = copyBytes(mem, mem[3], b")\n");
        setExpressionType(expressionInfo, node, mem[functionNode + 3]);
        return id;
    }
    if (category == 1002) {
        if kind == 38 {
            if mem[first] != 1001 { reject(tokens[token].byteOffset, 6); }
            let binding = recordLocation(mem, tokens, bindings, first);
            if binding == 0 { reject(tokens[token].byteOffset, 6); }
            setExpressionType(expressionInfo, node, bindings[binding].typeCode + 1000000);
            return bindings[binding].registerId;
        }
        if kind == 42 {
            let binding = recordLocation(mem, tokens, bindings, node);
            if binding == 0 { reject(tokens[token].byteOffset, 6); }
            let code = locationType(bindings, binding);
            setExpressionType(expressionInfo, node, code);
            return emitLoad(mem, code, bindings[binding].registerId);
        }
        let innerToken = mem[first + 1];
        if (kind == 45) && (mem[first] == 1001) && (tokens[innerToken].kind == 258) {
            return emitConstant(mem, integerLiteral(mem, tokens, innerToken, true));
        }
        let value = emitExpression(mem, syntax, expressionInfo, tokens, bindings, first, depth + 1);
        let id = startInstruction(mem);
        if (kind == 33) {
            requireType(mem, expressionInfo, tokens, first, 270);
            setExpressionType(expressionInfo, node, 270);
            mem[3] = copyBytes(mem, mem[3], b"xor i32 1, ");
        } else {
            requireType(mem, expressionInfo, tokens, first, 269);
            mem[3] = copyBytes(mem, mem[3], b"sub i32 0, ");
        }
        emitRegister(mem, value);
        emitByte(mem, b'\n');
        return id;
    }
    if (kind == 61) {
        if mem[first] == 1017 {
            let location = recordLocation(mem, tokens, bindings, mem[first + 2]);
            if location == 0 { reject(tokens[token].byteOffset, 6); }
            let fieldName = mem[first + 1];
            let field = findField(mem, tokens, locationType(bindings, location), fieldName);
            if field == 0 { reject(tokens[fieldName].byteOffset, 6); }
            let value = emitExpression(mem, syntax, expressionInfo, tokens, bindings, second, depth + 1);
            let code = mem[field + 2];
            requireType(mem, expressionInfo, tokens, second, code);
            let address = emitFieldAddress(mem, bindings[location].registerId, mem[field + 3]);
            emitStore(mem, value, address);
            setExpressionType(expressionInfo, node, code);
            return value;
        }
        let location = recordLocation(mem, tokens, bindings, first);
        if location > 0 {
            let code = locationType(bindings, location);
            let value = emitExpression(mem, syntax, expressionInfo, tokens, bindings, second, depth + 1);
            requireType(mem, expressionInfo, tokens, second, code);
            emitRecordStore(mem, code, value, bindings[location].registerId);
            setExpressionType(expressionInfo, node, code);
            return value;
        }
        if (mem[first] == 1005) {
            let base = mem[first + 2];
            let indexNode = mem[first + 3];
            let bufferId = emitExpression(mem, syntax, expressionInfo, tokens, bindings, base, depth + 1);
            let code = expressionInfo[nodeIndex(base)].typeCode;
            if code != 279 && code >= 0 { reject(tokens[token].byteOffset, 6); }
            let index = emitExpression(mem, syntax, expressionInfo, tokens, bindings, indexNode, depth + 1);
            requireType(mem, expressionInfo, tokens, indexNode, 269);
            let address = emitBufferAddress(mem, bufferId, index, code);
            let value = emitExpression(mem, syntax, expressionInfo, tokens, bindings, second, depth + 1);
            if code < 0 {
                let recordNode = 0 - code;
                let stored = convertAggregate(mem, tokens, value, expressionInfo[nodeIndex(second)].typeCode, recordNode, token);
                mem[3] = copyBytes(mem, mem[3], b"  store ");
                emitValueType(mem, recordNode);
                emitRegister(mem, stored);
                mem[3] = copyBytes(mem, mem[3], b", ptr ");
                emitRegister(mem, address);
                emitByte(mem, b'\n');
                setExpressionType(expressionInfo, node, recordNode);
                return stored;
            } else {
                requireType(mem, expressionInfo, tokens, second, 269);
                emitStore(mem, value, address);
            }
            return value;
        }
        let target = mem[first + 1];
        if (mem[first] != 1001) || (tokens[target].kind != 257) { reject(tokens[token].byteOffset, 6); }
        let binding = findBinding(mem, tokens, bindings, target);
        if (binding == 0) || !bindings[binding].mutableFlag { reject(tokens[token].byteOffset, 6); }
        let value = emitExpression(mem, syntax, expressionInfo, tokens, bindings, second, depth + 1);
        requireType(mem, expressionInfo, tokens, second, 269);
        emitStore(mem, value, bindings[binding].registerId);
        return value;
    }
    let left = emitExpression(mem, syntax, expressionInfo, tokens, bindings, first, depth + 1);
    if (kind == 275) || (kind == 276) {
        requireType(mem, expressionInfo, tokens, first, 270);
        let lhsLabel = mem[5];
        let rhs = freshId(mem);
        let end = freshId(mem);
        let shortcut: *Integer32 = 0;
        if (kind == 275) { jumpIf(mem, left, rhs, end); }
        else { shortcut = 1; jumpIf(mem, left, end, rhs); }
        emitLabel(mem, rhs);
        let right = emitExpression(mem, syntax, expressionInfo, tokens, bindings, second, depth + 1);
        requireType(mem, expressionInfo, tokens, second, 270);
        let rhsLabel = mem[5];
        jump(mem, end);
        emitLabel(mem, end);
        let id = startInstruction(mem);
        mem[3] = copyBytes(mem, mem[3], b"phi i32 [ ");
        emitNumber(mem, shortcut);
        mem[3] = copyBytes(mem, mem[3], b", ");
        emitLabelRef(mem, lhsLabel);
        mem[3] = copyBytes(mem, mem[3], b" ], [ ");
        emitRegister(mem, right);
        mem[3] = copyBytes(mem, mem[3], b", ");
        emitLabelRef(mem, rhsLabel);
        mem[3] = copyBytes(mem, mem[3], b" ]\n");
        setExpressionType(expressionInfo, node, 270);
        return id;
    }
    let right = emitExpression(mem, syntax, expressionInfo, tokens, bindings, second, depth + 1);
    requireType(mem, expressionInfo, tokens, first, 269);
    requireType(mem, expressionInfo, tokens, second, 269);
    let id = startInstruction(mem);
    if (kind == 47) || (kind == 37) {
        mem[3] = copyBytes(mem, mem[3], b"call i32 @sch.int.divide(i32 ");
        emitRegister(mem, left);
        mem[3] = copyBytes(mem, mem[3], b", i32 ");
        emitRegister(mem, right);
        mem[3] = copyBytes(mem, mem[3], b", i1 ");
        if (kind == 37) {
            mem[3] = copyBytes(mem, mem[3], b"true)\n");
        } else {
            mem[3] = copyBytes(mem, mem[3], b"false)\n");
        }
        return id;
    }
    if (precedence(kind) == 4) {
        if (kind == 282) {
            mem[3] = copyBytes(mem, mem[3], b"icmp eq i32 ");
        }
        if (kind == 283) {
            mem[3] = copyBytes(mem, mem[3], b"icmp ne i32 ");
        }
        if (kind == 60) {
            mem[3] = copyBytes(mem, mem[3], b"icmp slt i32 ");
        }
        if (kind == 62) {
            mem[3] = copyBytes(mem, mem[3], b"icmp sgt i32 ");
        }
        if (kind == 277) {
            mem[3] = copyBytes(mem, mem[3], b"icmp sle i32 ");
        }
        if (kind == 278) {
            mem[3] = copyBytes(mem, mem[3], b"icmp sge i32 ");
        }
    } else {
        if (kind == 43) {
            mem[3] = copyBytes(mem, mem[3], b"add i32 ");
        }
        if (kind == 45) {
            mem[3] = copyBytes(mem, mem[3], b"sub i32 ");
        }
        if (kind == 42) {
            mem[3] = copyBytes(mem, mem[3], b"mul i32 ");
        }
    }
    emitRegister(mem, left);
    mem[3] = copyBytes(mem, mem[3], b", ");
    emitRegister(mem, right);
    emitByte(mem, b'\n');
    if (precedence(kind) == 4) {
        let value = startInstruction(mem);
        mem[3] = copyBytes(mem, mem[3], b"zext i1 ");
        emitRegister(mem, id);
        mem[3] = copyBytes(mem, mem[3], b" to i32\n");
        setExpressionType(expressionInfo, node, 270);
        return value;
    }
    return id;
};


let hasBreak = function(mem: Buffer,
        syntax: Buffer<SyntaxNode>, head: Integer32): Boolean {
    let node: *Integer32 = head;
    while node > 0 {
        if (mem[node] == 265) { return true; }
        if mem[node] == 288 {
            let arm: *Integer32 = mem[node + 3];
            while arm > 0 {
                if hasBreak(mem, syntax, mem[mem[arm + 3] + 2]) { return true; }
                arm = mem[arm + 5];
            }
        }
        if (mem[node] == 262) {
            let alternate = nodePart(mem, syntax, node, 2);
            if hasBreak(mem, syntax, mem[nodePart(mem, syntax, node, 1) + 2]) { return true; }
            if alternate > 0 && hasBreak(mem, syntax, mem[alternate + 2]) { return true; }
        }
        node = mem[node + 5];
    }
    return false;
};

let emitStatements = function(mem: Buffer,
        syntax: Buffer<SyntaxNode>,
        expressionInfo: Buffer<ExpressionInfo>,
        tokens: Buffer<Token>,
        bindings: Buffer<Binding>, head: Integer32, loopTest: Integer32,
        loopExit: Integer32, topFlag: Boolean): Boolean {
    let node: *Integer32 = head;
    let falls: *Integer32 = 1;
    while node > 0 {
        let kind = mem[node];
        let token = mem[node + 1];
        let first = nodePart(mem, syntax, node, 0);
        let second = nodePart(mem, syntax, node, 1);
        let third: *Integer32 = 0;
        if kind == 262 { third = nodePart(mem, syntax, node, 2); }
        if topFlag { mem[8] = node; }
        if kind == 260 || kind == 287 || kind == 1022 {
            node = mem[node + 5];
            continue;
        }
        if (falls == 0) { reject(tokens[token].byteOffset, 8); }
        if (kind == 259) || (kind == 1011) {
            let capacity = bufferCapacity(mem, syntax, tokens, node);
            if capacity > 0 {
                let pointer = mem[node + 4];
                let code = allocationCode(mem, syntax, tokens, node);
                mem[3] = copyBytes(mem, mem[3], b"  call void @sch.buffer.initialize(ptr ");
                emitRegister(mem, pointer);
                mem[3] = copyBytes(mem, mem[3], b", i32 ");
                emitNumber(mem, capacity * allocationWidth(mem, code));
                mem[3] = copyBytes(mem, mem[3], b")\n");
                if code < 0 {
                    mem[3] = copyBytes(mem, mem[3], b"  store i32 ");
                    emitNumber(mem, capacity);
                    mem[3] = copyBytes(mem, mem[3], b", ptr ");
                    emitRegister(mem, pointer);
                    emitByte(mem, b'\n');
                }
                let initializer = mem[nodePart(mem, syntax, second, 0) + 5];
                if code < 0 && mem[0 - code] == 1022 {
                    if initializer == 0 || mem[initializer + 5] > 0 { reject(tokens[token].byteOffset, 6); }
                    let item = emitExpression(mem, syntax, expressionInfo, tokens, bindings, initializer, 0);
                    let packed = convertAggregate(mem, tokens, item, expressionInfo[nodeIndex(initializer)].typeCode, 0 - code, token);
                    fillUnion(mem, pointer, capacity, 0 - code, packed);
                } else {
                    if initializer > 0 { reject(tokens[token].byteOffset, 6); }
                }
                bind(mem, tokens, bindings, token, code, pointer, false);
                node = mem[node + 5];
                continue;
            }
            let raw = emitExpression(mem, syntax, expressionInfo, tokens, bindings, second, 0);
            let inferred: *Integer32 = expressionInfo[nodeIndex(second)].typeCode;
            let value: *Integer32 = raw;
            if first >= 100000 {
                let declared = requireRecord(mem, tokens, first - 100000, mem[8]);
                value = convertAggregate(mem, tokens, raw, inferred, declared, token);
                inferred = declared;
            }
            if inferred <= 0 || inferred == 279 || isBorrow(inferred) || (first > 0 && first < 100000 && first != inferred) {
                reject(tokens[token].byteOffset, 6);
            }
            let mutableFlag = kind == 1011;
            if mutableFlag && inferred != 269 && (!isAggregate(inferred) || mem[inferred] != 287) {
                reject(tokens[token].byteOffset, 6);
            }
            if isAggregate(inferred) {
                if mutableFlag {
                    let pointer = mem[node + 4];
                    emitRecordStore(mem, inferred, value, pointer);
                    bind(mem, tokens, bindings, token, inferred, pointer, true);
                } else {
                    bind(mem, tokens, bindings, token, inferred, value, false);
                }
            } else {
                let pointer = emitSlot(mem, node);
                emitStore(mem, value, pointer);
                bind(mem, tokens, bindings, token, inferred, pointer, mutableFlag);
            }
        }
        if (kind == 1013) {
            if (mem[first] == 1004) && (tokens[mem[first + 1]].kind == 281) {
                if nodePart(mem, syntax, first, 0) > 0 { reject(tokens[token].byteOffset, 6); }
                mem[3] = copyBytes(mem, mem[3], b"  call void @exit(i32 1)\n  unreachable\n");
                falls = 0;
            } else {
                emitExpression(mem, syntax, expressionInfo, tokens, bindings, first, 0);
                if isBorrow(expressionInfo[nodeIndex(first)].typeCode) { reject(tokens[token].byteOffset, 6); }
            }
        }
        if (kind == 261) {
            if (mem[9] == 0) { reject(tokens[token].byteOffset, 8); }
            let result = emitExpression(mem, syntax, expressionInfo, tokens, bindings, first, 0);
            requireType(mem, expressionInfo, tokens, first, mem[9]);
            mem[3] = copyBytes(mem, mem[3], b"  ret i32 ");
            emitRegister(mem, result);
            emitByte(mem, b'\n');
            falls = 0;
        }
        if (kind == 265) || (kind == 266) {
            if (loopTest == 0) { reject(tokens[token].byteOffset, 8); }
            if (kind == 265) { jump(mem, loopExit); }
            else { jump(mem, loopTest); }
            falls = 0;
        }
        if kind == 288 {
            let value = emitExpression(mem, syntax, expressionInfo, tokens, bindings, first, 0);
            let unionType = expressionInfo[nodeIndex(first)].typeCode;
            if unionType < 262144 || mem[unionType] != 1022 { reject(tokens[token].byteOffset, 6); }
            let tag = extractCell(mem, unionType, value, 0);
            let end = freshId(mem);
            let bindingBase = mem[6];
            let arm: *Integer32 = second;
            let count: *Integer32 = 0;
            let fallsCount: *Integer32 = 0;
            while arm > 0 {
                let name = mem[arm + 1];
                let recordType = requireRecord(mem, tokens, name, mem[8]);
                if !hasMember(mem, unionType, recordType) { reject(tokens[name].byteOffset, 6); }
                let previous: *Integer32 = second;
                while previous < arm {
                    if sameName(mem, tokens, mem[previous + 1], name) { reject(tokens[name].byteOffset, 6); }
                    previous = mem[previous + 5];
                }
                let yes = freshId(mem);
                let next = freshId(mem);
                let equal = startInstruction(mem);
                mem[3] = copyBytes(mem, mem[3], b"icmp eq i32 ");
                emitRegister(mem, tag);
                mem[3] = copyBytes(mem, mem[3], b", ");
                emitNumber(mem, recordType);
                mem[3] = copyBytes(mem, mem[3], b"\n  br i1 ");
                emitRegister(mem, equal);
                mem[3] = copyBytes(mem, mem[3], b", label ");
                emitLabelRef(mem, yes);
                mem[3] = copyBytes(mem, mem[3], b", label ");
                emitLabelRef(mem, next);
                emitByte(mem, b'\n');
                emitLabel(mem, yes);
                let narrowed = unpackRecord(mem, value, unionType, recordType);
                bind(mem, tokens, bindings, mem[arm + 2], recordType, narrowed, false);
                if emitStatements(mem, syntax, expressionInfo, tokens, bindings, mem[mem[arm + 3] + 2], loopTest, loopExit, false) {
                    jump(mem, end);
                    fallsCount = fallsCount + 1;
                }
                mem[6] = bindingBase;
                emitLabel(mem, next);
                arm = mem[arm + 5];
                count = count + 1;
            }
            if count != mem[unionType + 4] { reject(tokens[token].byteOffset, 9); }
            mem[3] = copyBytes(mem, mem[3], b"  unreachable\n");
            if fallsCount > 0 { emitLabel(mem, end); }
            else { falls = 0; }
        }
        if (kind == 262) {
            let predicate = emitExpression(mem, syntax, expressionInfo, tokens, bindings, first, 0);
            requireType(mem, expressionInfo, tokens, first, 270);
            let yes = freshId(mem);
            let no = freshId(mem);
            let end = freshId(mem);
            jumpIf(mem, predicate, yes, no);
            let bindingBase = mem[6];
            emitLabel(mem, yes);
            let yesFalls = emitStatements(mem, syntax, expressionInfo, tokens, bindings, mem[second + 2], loopTest, loopExit, false);
            mem[6] = bindingBase;
            if yesFalls { jump(mem, end); }
            emitLabel(mem, no);
            let noFalls: *Integer32 = 1;
            if third > 0 {
                if !emitStatements(mem, syntax, expressionInfo, tokens, bindings, mem[third + 2], loopTest, loopExit, false) { noFalls = 0; }
            }
            mem[6] = bindingBase;
            if noFalls > 0 { jump(mem, end); }
            if yesFalls || noFalls > 0 { emitLabel(mem, end); }
            else { falls = 0; }
        }
        if (kind == 264) {
            let test = freshId(mem);
            let body = freshId(mem);
            let end = freshId(mem);
            jump(mem, test);
            emitLabel(mem, test);
            let predicate = emitExpression(mem, syntax, expressionInfo, tokens, bindings, first, 0);
            requireType(mem, expressionInfo, tokens, first, 270);
            let trueFlag = (mem[first] == 1001) && (tokens[mem[first + 1]].kind == 267);
            if trueFlag { jump(mem, body); }
            else { jumpIf(mem, predicate, body, end); }
            emitLabel(mem, body);
            let bindingBase = mem[6];
            if emitStatements(mem, syntax, expressionInfo, tokens, bindings, mem[second + 2], test, end, false) { jump(mem, test); }
            mem[6] = bindingBase;
            if !trueFlag || hasBreak(mem, syntax, mem[second + 2]) { emitLabel(mem, end); }
            else { falls = 0; }
        }
        node = mem[node + 5];
    }
    return falls > 0;
};

let emitEntry = function(mem: Buffer,
        syntax: Buffer<SyntaxNode>,
        tokens: Buffer<Token>, base: Integer32, end: Integer32, mainFlag: Boolean): Integer32 {
    mem[4] = 0;
    mem[6] = 1;
    mem[13] = base;
    emitLabel(mem, 0);
    mem[3] = copyBytes(mem, mem[3], b"  %slots = alloca i32, i32 ");
    emitNumber(mem, end - base);
    emitByte(mem, b'\n');
    let slot: *Integer32 = base;
    let top: *Integer32 = mem[7];
    while slot < end {
        if mainFlag && top > 0 {
            if (mem[top] == 260) {
                slot = top + 6;
                top = mem[top + 5];
                continue;
            }
            if (slot == top) { top = mem[top + 5]; }
        }
        if (mem[slot] == 259) || (mem[slot] == 1011) {
            let capacity = bufferCapacity(mem, syntax, tokens, slot);
            if mem[slot] == 1011 && mem[slot + 2] >= 100000 {
                let code = requireRecord(mem, tokens, mem[slot + 2] - 100000, slot);
                if mem[code] != 287 { reject(tokens[mem[slot + 1]].byteOffset, 6); }
                mem[slot + 4] = startInstruction(mem);
                mem[3] = copyBytes(mem, mem[3], b"alloca i32, i32 ");
                emitNumber(mem, mem[code + 3]);
                emitByte(mem, b'\n');
            }
            if capacity > 0 {
                mem[slot + 4] = startInstruction(mem);
                mem[3] = copyBytes(mem, mem[3], b"alloca i32, i32 ");
                let width = allocationWidth(mem, allocationCode(mem, syntax, tokens, slot));
                if capacity > 1048576 / width { reject(tokens[mem[slot + 1]].byteOffset, 5); }
                emitNumber(mem, capacity * width + 1);
                emitByte(mem, b'\n');
            }
        }
        slot = slot + 6;
    }
    return 0;
};

let emitFunction = function(mem: Buffer,
        syntax: Buffer<SyntaxNode>,
        expressionInfo: Buffer<ExpressionInfo>,
        tokens: Buffer<Token>,
        bindings: Buffer<Binding>, node: Integer32, base: Integer32): Integer32 {
    mem[8] = node;
    mem[9] = mem[node + 3];
    mem[3] = copyBytes(mem, mem[3], b"define internal i32 @f");
    emitNumber(mem, node);
    emitByte(mem, b'(');
    let parameter: *Integer32 = mem[node + 2];
    let index: *Integer32 = 0;
    while parameter > 0 {
        if index > 0 {
            mem[3] = copyBytes(mem, mem[3], b", ");
        }
        let code = mem[parameter + 2];
        if code < 0 {
            mem[parameter + 2] = 0 - requireRecord(mem, tokens, 0 - code, node);
        }
        if code >= 2000000 {
            let typeName = code - 2000000;
            let recordNode = requireRecord(mem, tokens, typeName, node);
            if mem[recordNode] != 287 { reject(tokens[typeName].byteOffset, 6); }
            mem[parameter + 2] = 1000000 + recordNode;
        }
        emitValueType(mem, mem[parameter + 2]);
        mem[3] = copyBytes(mem, mem[3], b"%a");
        emitNumber(mem, index);
        index = index + 1;
        parameter = mem[parameter + 5];
    }
    mem[3] = copyBytes(mem, mem[3], b") {\n");
    emitEntry(mem, syntax, tokens, base, node + 6, false);
    parameter = mem[node + 2];
    index = 0;
    while parameter > 0 {
        let token = mem[parameter + 1];
        if findBinding(mem, tokens, bindings, token) > 0 { reject(tokens[token].byteOffset, 6); }
        let code = mem[parameter + 2];
        let address: *Integer32 = 0;
        if code == 279 || code < 0 || isBorrow(code) {
            address = startInstruction(mem);
            mem[3] = copyBytes(mem, mem[3], b"getelementptr i32, ptr %a");
            emitNumber(mem, index);
            mem[3] = copyBytes(mem, mem[3], b", i32 0\n");
        } else {
            address = emitSlot(mem, parameter);
            mem[3] = copyBytes(mem, mem[3], b"  store i32 %a");
            emitNumber(mem, index);
            mem[3] = copyBytes(mem, mem[3], b", ptr ");
            emitRegister(mem, address);
            emitByte(mem, b'\n');
        }
        bind(mem, tokens, bindings, token, code, address, false);
        index = index + 1;
        parameter = mem[parameter + 5];
    }
    let body = mem[node + 4];
    if emitStatements(mem, syntax, expressionInfo, tokens, bindings, mem[body + 2], 0, 0, false) { reject(tokens[mem[node + 1]].byteOffset, 8); }
    mem[3] = copyBytes(mem, mem[3], b"}\n");
    return 0;
};

let emitRuntime = function(mem: Buffer): Integer32 {
    mem[3] = copyBytes(mem, mem[3], b"define internal ptr @sch.record.address(ptr %base, i32 %row, i32 %width) {\n");
    mem[3] = copyBytes(mem, mem[3], b"entry:\n  %size = load i32, ptr %base\n");
    mem[3] = copyBytes(mem, mem[3], b"  %valid = icmp ult i32 %row, %size\n");
    mem[3] = copyBytes(mem, mem[3], b"  br i1 %valid, label %access, label %failure\n");
    mem[3] = copyBytes(mem, mem[3], b"access:\n  %flat = mul i32 %row, %width\n  %offset = add i32 %flat, 1\n");
    mem[3] = copyBytes(mem, mem[3], b"  %address = getelementptr inbounds i32, ptr %base, i32 %offset\n");
    mem[3] = copyBytes(mem, mem[3], b"  ret ptr %address\nfailure:\n  call void @exit(i32 1)\n  unreachable\n}\n");

    mem[3] = copyBytes(mem, mem[3], b"define internal i32 @sch.int.divide(i32 %left, i32 %right, i1 %remainder) {\n");
    mem[3] = copyBytes(mem, mem[3], b"entry:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %zero = icmp eq i32 %right, 0\n");
    mem[3] = copyBytes(mem, mem[3], b"  br i1 %zero, label %failure, label %calculate\n");
    mem[3] = copyBytes(mem, mem[3], b"failure:\n");
    mem[3] = copyBytes(mem, mem[3], b"  call void @exit(i32 1)\n");
    mem[3] = copyBytes(mem, mem[3], b"  unreachable\n");
    mem[3] = copyBytes(mem, mem[3], b"calculate:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %lhs = sext i32 %left to i64\n");
    mem[3] = copyBytes(mem, mem[3], b"  %rhs = sext i32 %right to i64\n");
    mem[3] = copyBytes(mem, mem[3], b"  %quotient = sdiv i64 %lhs, %rhs\n");
    mem[3] = copyBytes(mem, mem[3], b"  %rest = srem i64 %lhs, %rhs\n");
    mem[3] = copyBytes(mem, mem[3], b"  %result = select i1 %remainder, i64 %rest, i64 %quotient\n");
    mem[3] = copyBytes(mem, mem[3], b"  %value = trunc i64 %result to i32\n");
    mem[3] = copyBytes(mem, mem[3], b"  ret i32 %value\n");
    mem[3] = copyBytes(mem, mem[3], b"}\n");
    mem[3] = copyBytes(mem, mem[3], b"define internal ptr @sch.buffer.range(ptr %base, i32 %index, i32 %length) {\n");
    mem[3] = copyBytes(mem, mem[3], b"entry:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %size = load i32, ptr %base\n");
    mem[3] = copyBytes(mem, mem[3], b"  %start_ok = icmp ule i32 %index, %size\n");
    mem[3] = copyBytes(mem, mem[3], b"  %available = sub i32 %size, %index\n");
    mem[3] = copyBytes(mem, mem[3], b"  %length_ok = icmp ule i32 %length, %available\n");
    mem[3] = copyBytes(mem, mem[3], b"  %valid = and i1 %start_ok, %length_ok\n");
    mem[3] = copyBytes(mem, mem[3], b"  br i1 %valid, label %access, label %failure\n");
    mem[3] = copyBytes(mem, mem[3], b"access:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %offset = add i32 %index, 1\n");
    mem[3] = copyBytes(mem, mem[3], b"  %address = getelementptr inbounds i32, ptr %base, i32 %offset\n");
    mem[3] = copyBytes(mem, mem[3], b"  ret ptr %address\n");
    mem[3] = copyBytes(mem, mem[3], b"failure:\n");
    mem[3] = copyBytes(mem, mem[3], b"  call void @exit(i32 1)\n");
    mem[3] = copyBytes(mem, mem[3], b"  unreachable\n");
    mem[3] = copyBytes(mem, mem[3], b"}\n");
    mem[3] = copyBytes(mem, mem[3], b"declare void @exit(i32) noreturn\n");
    mem[3] = copyBytes(mem, mem[3], b"declare void @llvm.memset.p0.i64(ptr, i8, i64, i1)\n");
    mem[3] = copyBytes(mem, mem[3], b"define internal ptr @sch.buffer.address(ptr %base, i32 %index) {\n");
    mem[3] = copyBytes(mem, mem[3], b"entry:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %size = load i32, ptr %base\n");
    mem[3] = copyBytes(mem, mem[3], b"  %valid = icmp ult i32 %index, %size\n");
    mem[3] = copyBytes(mem, mem[3], b"  br i1 %valid, label %success, label %failure\n");
    mem[3] = copyBytes(mem, mem[3], b"success:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %offset = add i32 %index, 1\n");
    mem[3] = copyBytes(mem, mem[3], b"  %address = getelementptr inbounds i32, ptr %base, i32 %offset\n");
    mem[3] = copyBytes(mem, mem[3], b"  ret ptr %address\n");
    mem[3] = copyBytes(mem, mem[3], b"failure:\n");
    mem[3] = copyBytes(mem, mem[3], b"  call void @exit(i32 1)\n");
    mem[3] = copyBytes(mem, mem[3], b"  unreachable\n");
    mem[3] = copyBytes(mem, mem[3], b"}\n");
    mem[3] = copyBytes(mem, mem[3], b"define internal void @sch.buffer.initialize(ptr %base, i32 %size) {\n");
    mem[3] = copyBytes(mem, mem[3], b"entry:\n");
    mem[3] = copyBytes(mem, mem[3], b"  store i32 %size, ptr %base\n");
    mem[3] = copyBytes(mem, mem[3], b"  %data = getelementptr inbounds i32, ptr %base, i32 1\n");
    mem[3] = copyBytes(mem, mem[3], b"  %bytes = mul i32 %size, 4\n");
    mem[3] = copyBytes(mem, mem[3], b"  %length = zext i32 %bytes to i64\n");
    mem[3] = copyBytes(mem, mem[3], b"  call void @llvm.memset.p0.i64(ptr %data, i8 0, i64 %length, i1 false)\n");
    mem[3] = copyBytes(mem, mem[3], b"  ret void\n");
    mem[3] = copyBytes(mem, mem[3], b"}\n");
    mem[3] = copyBytes(mem, mem[3], b"declare i64 @read(i32, ptr, i64)\n");
    mem[3] = copyBytes(mem, mem[3], b"declare i64 @write(i32, ptr, i64)\n");
    mem[3] = copyBytes(mem, mem[3], b"declare i32 @fflush(ptr)\n");
    mem[3] = copyBytes(mem, mem[3], b"\n");
    mem[3] = copyBytes(mem, mem[3], b"define internal i32 @sch.io.readByte() {\n");
    mem[3] = copyBytes(mem, mem[3], b"entry:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %storage = alloca i8\n");
    mem[3] = copyBytes(mem, mem[3], b"  %count = call i64 @read(i32 0, ptr %storage, i64 1)\n");
    mem[3] = copyBytes(mem, mem[3], b"  %read = icmp eq i64 %count, 1\n");
    mem[3] = copyBytes(mem, mem[3], b"  br i1 %read, label %success, label %no_byte\n");
    mem[3] = copyBytes(mem, mem[3], b"success:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %byte = load i8, ptr %storage\n");
    mem[3] = copyBytes(mem, mem[3], b"  %value = zext i8 %byte to i32\n");
    mem[3] = copyBytes(mem, mem[3], b"  ret i32 %value\n");
    mem[3] = copyBytes(mem, mem[3], b"no_byte:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %eof = icmp eq i64 %count, 0\n");
    mem[3] = copyBytes(mem, mem[3], b"  %status = select i1 %eof, i32 -1, i32 -2\n");
    mem[3] = copyBytes(mem, mem[3], b"  ret i32 %status\n");
    mem[3] = copyBytes(mem, mem[3], b"}\n");
    mem[3] = copyBytes(mem, mem[3], b"\n");
    mem[3] = copyBytes(mem, mem[3], b"define internal i32 @sch.io.write(i32 %fd, i32 %value) {\n");
    mem[3] = copyBytes(mem, mem[3], b"entry:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %valid = icmp ult i32 %value, 256\n");
    mem[3] = copyBytes(mem, mem[3], b"  br i1 %valid, label %flush, label %failure\n");
    mem[3] = copyBytes(mem, mem[3], b"flush:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %flushed = call i32 @fflush(ptr null)\n");
    mem[3] = copyBytes(mem, mem[3], b"  %ready = icmp eq i32 %flushed, 0\n");
    mem[3] = copyBytes(mem, mem[3], b"  br i1 %ready, label %output, label %failure\n");
    mem[3] = copyBytes(mem, mem[3], b"output:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %storage = alloca i8\n");
    mem[3] = copyBytes(mem, mem[3], b"  %byte = trunc i32 %value to i8\n");
    mem[3] = copyBytes(mem, mem[3], b"  store i8 %byte, ptr %storage\n");
    mem[3] = copyBytes(mem, mem[3], b"  %count = call i64 @write(i32 %fd, ptr %storage, i64 1)\n");
    mem[3] = copyBytes(mem, mem[3], b"  %written = icmp eq i64 %count, 1\n");
    mem[3] = copyBytes(mem, mem[3], b"  %status = select i1 %written, i32 0, i32 -2\n");
    mem[3] = copyBytes(mem, mem[3], b"  ret i32 %status\n");
    mem[3] = copyBytes(mem, mem[3], b"failure:\n");
    mem[3] = copyBytes(mem, mem[3], b"  ret i32 -2\n");
    mem[3] = copyBytes(mem, mem[3], b"}\n");
    mem[3] = copyBytes(mem, mem[3], b"\n");
    mem[3] = copyBytes(mem, mem[3], b"define internal i32 @sch.io.writeByte(i32 %value) {\n");
    mem[3] = copyBytes(mem, mem[3], b"entry:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %status = call i32 @sch.io.write(i32 1, i32 %value)\n");
    mem[3] = copyBytes(mem, mem[3], b"  ret i32 %status\n");
    mem[3] = copyBytes(mem, mem[3], b"}\n");
    mem[3] = copyBytes(mem, mem[3], b"\n");
    mem[3] = copyBytes(mem, mem[3], b"define internal i32 @sch.io.writeErrorByte(i32 %value) {\n");
    mem[3] = copyBytes(mem, mem[3], b"entry:\n");
    mem[3] = copyBytes(mem, mem[3], b"  %status = call i32 @sch.io.write(i32 2, i32 %value)\n");
    mem[3] = copyBytes(mem, mem[3], b"  ret i32 %status\n");
    mem[3] = copyBytes(mem, mem[3], b"}\n");
    return 0;
};

let emitProgram = function(mem: Buffer,
        syntax: Buffer<SyntaxNode>,
        expressionInfo: Buffer<ExpressionInfo>,
        tokens: Buffer<Token>,
        bindings: Buffer<Binding>, head: Integer32): Integer32 {
    mem[3] = 450000;
    mem[7] = head;
    emitRuntime(mem);
    mem[3] = copyBytes(mem, mem[3], b"@.fmt = private constant [4 x i8] c\"%d\\0A\\00\"\n");
    mem[3] = copyBytes(mem, mem[3], b"@.true = private constant [5 x i8] c\"true\\00\"\n");
    mem[3] = copyBytes(mem, mem[3], b"@.false = private constant [6 x i8] c\"false\\00\"\n");
    mem[3] = copyBytes(mem, mem[3], b"declare i32 @printf(ptr, ...)\ndeclare i32 @puts(ptr)\n");
    let node: *Integer32 = head;
    let base: *Integer32 = 262144;
    while node > 0 {
        if mem[node] == 287 {
            let name = mem[node + 1];
            if findRecord(mem, tokens, name, node) > 0 { reject(tokens[name].byteOffset, 6); }
            let field: *Integer32 = mem[node + 2];
            while field > 0 {
                if findField(mem, tokens, node, mem[field + 1]) != field { reject(tokens[mem[field + 1]].byteOffset, 6); }
                field = mem[field + 5];
            }
        }
        if mem[node] == 1022 {
            let name = mem[node + 1];
            if findRecord(mem, tokens, name, node) > 0 { reject(tokens[name].byteOffset, 6); }
            let member: *Integer32 = mem[node + 2];
            let width: *Integer32 = 0;
            let count: *Integer32 = 0;
            while member > 0 {
                let memberToken = mem[member + 1];
                let code = requireRecord(mem, tokens, memberToken, node);
                if mem[code] != 287 { reject(tokens[memberToken].byteOffset, 6); }
                let previous: *Integer32 = mem[node + 2];
                while previous < member {
                    if mem[previous + 2] == code { reject(tokens[memberToken].byteOffset, 6); }
                    previous = mem[previous + 5];
                }
                mem[member + 2] = code;
                if mem[code + 3] > width { width = mem[code + 3]; }
                count = count + 1;
                member = mem[member + 5];
            }
            mem[node + 3] = width + 1;
            mem[node + 4] = count;
        }
        if (mem[node] == 260) { emitFunction(mem, syntax, expressionInfo, tokens, bindings, node, base); }
        base = node + 6;
        node = mem[node + 5];
    }
    mem[3] = copyBytes(mem, mem[3], b"define i32 @main() {\n");
    emitEntry(mem, syntax, tokens, 262144, mem[2], true);
    mem[9] = 0;
    if emitStatements(mem, syntax, expressionInfo, tokens, bindings, head, 0, 0, true) {
        mem[3] = copyBytes(mem, mem[3], b"  ret i32 0\n");
    }
    mem[3] = copyBytes(mem, mem[3], b"}\n");
    return 0;
};

let flushOutput = function(mem: Buffer): Integer32 {
    let slot: *Integer32 = 450000;
    while slot < mem[3] {
        if writeByte(mem[slot]) < 0 { fail(); }
        slot = slot + 1;
    }
    return 0;
};

let arena = buffer(1048576);
let tokens = buffer<Token>(43681);
let bindings = buffer<Binding>(8193);
let syntax = buffer<SyntaxNode>(31310, EmptyNode { reserved: 0 });
let expressionInfo = buffer<ExpressionInfo>(31310);
loadSource(arena);
tokenize(arena, tokens);
let program = parseSource(arena, syntax, tokens);
emitProgram(arena, syntax, expressionInfo, tokens, bindings, program);
flushOutput(arena);
