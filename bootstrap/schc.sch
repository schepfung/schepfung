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

let ParserState = record {
    tokenIndex: Integer32;
    nodeEnd: Integer32;
};

let CodegenState = record {
    outputEnd: Integer32;
    nextRegister: Integer32;
    currentBlock: Integer32;
    bindingEnd: Integer32;
    programHead: Integer32;
    visibleDeclaration: Integer32;
    returnType: Integer32;
    slotBase: Integer32;
    growUsedFlag: Boolean;
    functionMark: Integer32;
};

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

let byteAt = function(mem: &Buffer, offset: Integer32): Integer32 {
    if offset >= mem[0] { return -1; }
    return mem[32 + offset];
};

let loadSource = function(mem: &Buffer): Integer32 {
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

let classifyName = function(mem: &Buffer, start: Integer32, size: Integer32): Integer32 {
    // let
    if (size == 3)
        && (byteAt(&mem, start + 0) == b'l')
        && (byteAt(&mem, start + 1) == b'e')
        && (byteAt(&mem, start + 2) == b't') {
        return 259;
    }
    // function
    if (size == 8)
        && (byteAt(&mem, start + 0) == b'f')
        && (byteAt(&mem, start + 1) == b'u')
        && (byteAt(&mem, start + 2) == b'n')
        && (byteAt(&mem, start + 3) == b'c')
        && (byteAt(&mem, start + 4) == b't')
        && (byteAt(&mem, start + 5) == b'i')
        && (byteAt(&mem, start + 6) == b'o')
        && (byteAt(&mem, start + 7) == b'n') {
        return 260;
    }
    // return
    if (size == 6)
        && (byteAt(&mem, start + 0) == b'r')
        && (byteAt(&mem, start + 1) == b'e')
        && (byteAt(&mem, start + 2) == b't')
        && (byteAt(&mem, start + 3) == b'u')
        && (byteAt(&mem, start + 4) == b'r')
        && (byteAt(&mem, start + 5) == b'n') {
        return 261;
    }
    // if
    if (size == 2)
        && (byteAt(&mem, start + 0) == b'i')
        && (byteAt(&mem, start + 1) == b'f') {
        return 262;
    }
    // else
    if (size == 4)
        && (byteAt(&mem, start + 0) == b'e')
        && (byteAt(&mem, start + 1) == b'l')
        && (byteAt(&mem, start + 2) == b's')
        && (byteAt(&mem, start + 3) == b'e') {
        return 263;
    }
    // while
    if (size == 5)
        && (byteAt(&mem, start + 0) == b'w')
        && (byteAt(&mem, start + 1) == b'h')
        && (byteAt(&mem, start + 2) == b'i')
        && (byteAt(&mem, start + 3) == b'l')
        && (byteAt(&mem, start + 4) == b'e') {
        return 264;
    }
    // break
    if (size == 5)
        && (byteAt(&mem, start + 0) == b'b')
        && (byteAt(&mem, start + 1) == b'r')
        && (byteAt(&mem, start + 2) == b'e')
        && (byteAt(&mem, start + 3) == b'a')
        && (byteAt(&mem, start + 4) == b'k') {
        return 265;
    }
    // continue
    if (size == 8)
        && (byteAt(&mem, start + 0) == b'c')
        && (byteAt(&mem, start + 1) == b'o')
        && (byteAt(&mem, start + 2) == b'n')
        && (byteAt(&mem, start + 3) == b't')
        && (byteAt(&mem, start + 4) == b'i')
        && (byteAt(&mem, start + 5) == b'n')
        && (byteAt(&mem, start + 6) == b'u')
        && (byteAt(&mem, start + 7) == b'e') {
        return 266;
    }
    // true
    if (size == 4)
        && (byteAt(&mem, start + 0) == b't')
        && (byteAt(&mem, start + 1) == b'r')
        && (byteAt(&mem, start + 2) == b'u')
        && (byteAt(&mem, start + 3) == b'e') {
        return 267;
    }
    // false
    if (size == 5)
        && (byteAt(&mem, start + 0) == b'f')
        && (byteAt(&mem, start + 1) == b'a')
        && (byteAt(&mem, start + 2) == b'l')
        && (byteAt(&mem, start + 3) == b's')
        && (byteAt(&mem, start + 4) == b'e') {
        return 268;
    }
    // Integer32
    if (size == 9)
        && (byteAt(&mem, start + 0) == b'I')
        && (byteAt(&mem, start + 1) == b'n')
        && (byteAt(&mem, start + 2) == b't')
        && (byteAt(&mem, start + 3) == b'e')
        && (byteAt(&mem, start + 4) == b'g')
        && (byteAt(&mem, start + 5) == b'e')
        && (byteAt(&mem, start + 6) == b'r')
        && (byteAt(&mem, start + 7) == b'3')
        && (byteAt(&mem, start + 8) == b'2') {
        return 269;
    }
    // Boolean
    if (size == 7)
        && (byteAt(&mem, start + 0) == b'B')
        && (byteAt(&mem, start + 1) == b'o')
        && (byteAt(&mem, start + 2) == b'o')
        && (byteAt(&mem, start + 3) == b'l')
        && (byteAt(&mem, start + 4) == b'e')
        && (byteAt(&mem, start + 5) == b'a')
        && (byteAt(&mem, start + 6) == b'n') {
        return 270;
    }
    // print
    if (size == 5)
        && (byteAt(&mem, start + 0) == b'p')
        && (byteAt(&mem, start + 1) == b'r')
        && (byteAt(&mem, start + 2) == b'i')
        && (byteAt(&mem, start + 3) == b'n')
        && (byteAt(&mem, start + 4) == b't') {
        return 271;
    }
    // buffer
    if (size == 6)
        && (byteAt(&mem, start + 0) == b'b')
        && (byteAt(&mem, start + 1) == b'u')
        && (byteAt(&mem, start + 2) == b'f')
        && (byteAt(&mem, start + 3) == b'f')
        && (byteAt(&mem, start + 4) == b'e')
        && (byteAt(&mem, start + 5) == b'r') {
        return 272;
    }
    // readByte
    if (size == 8)
        && (byteAt(&mem, start + 0) == b'r')
        && (byteAt(&mem, start + 1) == b'e')
        && (byteAt(&mem, start + 2) == b'a')
        && (byteAt(&mem, start + 3) == b'd')
        && (byteAt(&mem, start + 4) == b'B')
        && (byteAt(&mem, start + 5) == b'y')
        && (byteAt(&mem, start + 6) == b't')
        && (byteAt(&mem, start + 7) == b'e') {
        return 273;
    }
    // writeByte
    if (size == 9)
        && (byteAt(&mem, start + 0) == b'w')
        && (byteAt(&mem, start + 1) == b'r')
        && (byteAt(&mem, start + 2) == b'i')
        && (byteAt(&mem, start + 3) == b't')
        && (byteAt(&mem, start + 4) == b'e')
        && (byteAt(&mem, start + 5) == b'B')
        && (byteAt(&mem, start + 6) == b'y')
        && (byteAt(&mem, start + 7) == b't')
        && (byteAt(&mem, start + 8) == b'e') {
        return 274;
    }
    // Buffer
    if (size == 6)
        && (byteAt(&mem, start + 0) == b'B')
        && (byteAt(&mem, start + 1) == b'u')
        && (byteAt(&mem, start + 2) == b'f')
        && (byteAt(&mem, start + 3) == b'f')
        && (byteAt(&mem, start + 4) == b'e')
        && (byteAt(&mem, start + 5) == b'r') {
        return 279;
    }
    // writeErrorByte
    if (size == 14)
        && (byteAt(&mem, start + 0) == b'w')
        && (byteAt(&mem, start + 1) == b'r')
        && (byteAt(&mem, start + 2) == b'i')
        && (byteAt(&mem, start + 3) == b't')
        && (byteAt(&mem, start + 4) == b'e')
        && (byteAt(&mem, start + 5) == b'E')
        && (byteAt(&mem, start + 6) == b'r')
        && (byteAt(&mem, start + 7) == b'r')
        && (byteAt(&mem, start + 8) == b'o')
        && (byteAt(&mem, start + 9) == b'r')
        && (byteAt(&mem, start + 10) == b'B')
        && (byteAt(&mem, start + 11) == b'y')
        && (byteAt(&mem, start + 12) == b't')
        && (byteAt(&mem, start + 13) == b'e') {
        return 280;
    }
    // fail
    if (size == 4)
        && (byteAt(&mem, start + 0) == b'f')
        && (byteAt(&mem, start + 1) == b'a')
        && (byteAt(&mem, start + 2) == b'i')
        && (byteAt(&mem, start + 3) == b'l') {
        return 281;
    }
    // copyBytes
    if (size == 9)
        && (byteAt(&mem, start + 0) == b'c')
        && (byteAt(&mem, start + 1) == b'o')
        && (byteAt(&mem, start + 2) == b'p')
        && (byteAt(&mem, start + 3) == b'y')
        && (byteAt(&mem, start + 4) == b'B')
        && (byteAt(&mem, start + 5) == b'y')
        && (byteAt(&mem, start + 6) == b't')
        && (byteAt(&mem, start + 7) == b'e')
        && (byteAt(&mem, start + 8) == b's') {
        return 286;
    }
    if size == 6 && byteAt(&mem, start) == b'r' && byteAt(&mem, start + 1) == b'e'
        && byteAt(&mem, start + 2) == b'c' && byteAt(&mem, start + 3) == b'o'
        && byteAt(&mem, start + 4) == b'r' && byteAt(&mem, start + 5) == b'd' {
        return 287;
    }
    if size == 5 && byteAt(&mem, start) == b'm' && byteAt(&mem, start + 1) == b'a'
        && byteAt(&mem, start + 2) == b't' && byteAt(&mem, start + 3) == b'c'
        && byteAt(&mem, start + 4) == b'h' {
        return 288;
    }
    if size == 10
        && byteAt(&mem, start + 0) == b'G'
        && byteAt(&mem, start + 1) == b'r'
        && byteAt(&mem, start + 2) == b'o'
        && byteAt(&mem, start + 3) == b'w'
        && byteAt(&mem, start + 4) == b'B'
        && byteAt(&mem, start + 5) == b'u'
        && byteAt(&mem, start + 6) == b'f'
        && byteAt(&mem, start + 7) == b'f'
        && byteAt(&mem, start + 8) == b'e'
        && byteAt(&mem, start + 9) == b'r' { return 289; }
    if size == 10
        && byteAt(&mem, start + 0) == b'g'
        && byteAt(&mem, start + 1) == b'r'
        && byteAt(&mem, start + 2) == b'o'
        && byteAt(&mem, start + 3) == b'w'
        && byteAt(&mem, start + 4) == b'B'
        && byteAt(&mem, start + 5) == b'u'
        && byteAt(&mem, start + 6) == b'f'
        && byteAt(&mem, start + 7) == b'f'
        && byteAt(&mem, start + 8) == b'e'
        && byteAt(&mem, start + 9) == b'r' { return 290; }
    if size == 6
        && byteAt(&mem, start + 0) == b'a'
        && byteAt(&mem, start + 1) == b'p'
        && byteAt(&mem, start + 2) == b'p'
        && byteAt(&mem, start + 3) == b'e'
        && byteAt(&mem, start + 4) == b'n'
        && byteAt(&mem, start + 5) == b'd' { return 291; }
    if size == 11
        && byteAt(&mem, start + 0) == b'a'
        && byteAt(&mem, start + 1) == b'p'
        && byteAt(&mem, start + 2) == b'p'
        && byteAt(&mem, start + 3) == b'e'
        && byteAt(&mem, start + 4) == b'n'
        && byteAt(&mem, start + 5) == b'd'
        && byteAt(&mem, start + 6) == b'B'
        && byteAt(&mem, start + 7) == b'y'
        && byteAt(&mem, start + 8) == b't'
        && byteAt(&mem, start + 9) == b'e'
        && byteAt(&mem, start + 10) == b's' { return 292; }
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

let literalByte = function(mem: &Buffer, offset: Integer32): Integer32 {
    let byte = byteAt(&mem, offset);
    if byte < 32 || byte > b'~' { reject(offset, 3); }
    if (byte != b'\\') { return byte; }
    let escape = byteAt(&mem, offset + 1);
    if (escape == b'n') { return b'\n'; }
    if (escape == b'r') { return b'\r'; }
    if (escape == b't') { return b'\t'; }
    if (escape == b'0') { return 0; }
    if (escape == b'\\') || (escape == b'\'') || (escape == b'"') { return escape; }
    if (escape == b'x') {
        let high = hexDigit(byteAt(&mem, offset + 2));
        let low = hexDigit(byteAt(&mem, offset + 3));
        if high >= 0 && low >= 0 { return high * 16 + low; }
    }
    reject(offset, 3);
    return 0;
};

let literalWidth = function(mem: &Buffer, offset: Integer32): Integer32 {
    if (byteAt(&mem, offset) != b'\\') { return 1; }
    if (byteAt(&mem, offset + 1) == b'x') { return 4; }
    return 2;
};

let tokenize = function(mem: &Buffer,
        tokens: &Buffer<Token>): Integer32 {
    let offset: *Integer32 = 0;
    let slot: *Integer32 = 1;
    while true {
        let byte = byteAt(&mem, offset);
        let next = byteAt(&mem, offset + 1);
        if (byte == b' ') || (b'\t' <= byte && byte <= b'\r') {
            offset = offset + 1;
            continue;
        }
        if (byte == b'/') && (next == b'/') {
            offset = offset + 2;
            while offset < mem[0] && (byteAt(&mem, offset) != b'\n') {
                offset = offset + 1;
            }
            continue;
        }
        let start = offset;
        let kind: *Integer32 = 256;
        if (byte == b'b') && ((next == b'\'') || (next == b'"')) {
            offset = offset + 2;
            let size: *Integer32 = 0;
            while (byteAt(&mem, offset) != next) {
                literalByte(&mem, offset);
                size = size + 1;
                offset = offset + literalWidth(&mem, offset);
            }
            offset = offset + 1;
            kind = 285;
            if (next == b'\'') {
                if (size != 1) { reject(start, 3); }
                kind = 284;
            }
        } else {
            if isDigit(byte) {
                while isDigit(byteAt(&mem, offset)) { offset = offset + 1; }
                kind = 258;
            } else {
                if isNameStart(byte) {
                    offset = offset + 1;
                    while isNameStart(byteAt(&mem, offset)) || isDigit(byteAt(&mem, offset)) {
                        offset = offset + 1;
                    }
                    kind = classifyName(&mem, start, offset - start);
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

let current = function(parser: &*ParserState,
        tokens: &Buffer<Token>): Integer32 {
    return tokens[(*parser).tokenIndex].kind;
};

let advance = function(parser: &*ParserState): Integer32 {
    let token = (*parser).tokenIndex;
    (*parser).tokenIndex = token + 1;
    return token;
};

let accept = function(parser: &*ParserState,
        tokens: &Buffer<Token>, kind: Integer32): Integer32 {
    if (current(parser, &tokens) == kind) { return advance(parser); }
    return 0;
};

let expect = function(parser: &*ParserState,
        tokens: &Buffer<Token>, kind: Integer32): Integer32 {
    let token = accept(parser, &tokens, kind);
    if (token == 0) { reject(tokens[(*parser).tokenIndex].byteOffset, 4); }
    return token;
};

let expectGrowItem = function(parser: &*ParserState, tokens: &Buffer<Token>): Integer32 {
    expect(parser, &tokens, 60);
    let item = (*parser).tokenIndex;
    let kind = current(parser, &tokens);
    if kind != 257 && kind != 269 { reject(tokens[item].byteOffset, 4); }
    advance(parser);
    expect(parser, &tokens, 62);
    return item;
};

let expectType = function(parser: &*ParserState,
        tokens: &Buffer<Token>, bufferFlag: Boolean): Integer32 {
    if bufferFlag && accept(parser, &tokens, 38) > 0 {
        if accept(parser, &tokens, 42) > 0 {
            return 2000000 + expect(parser, &tokens, 257);
        }
        if accept(parser, &tokens, 289) > 0 {
            return 7000000 + expectGrowItem(parser, &tokens);
        }
        expect(parser, &tokens, 279);
        if accept(parser, &tokens, 60) > 0 {
            let name = expect(parser, &tokens, 257);
            expect(parser, &tokens, 62);
            return -2000000 - name;
        }
        return -2000000 + 279;
    }
    let kind = current(parser, &tokens);
    if bufferFlag && kind == 289 {
        advance(parser);
        return 6000000 + expectGrowItem(parser, &tokens);
    }
    if bufferFlag && kind == 257 {
        return 3000000 + advance(parser);
    }
    if (kind == 269) || (kind == 270) || (bufferFlag && (kind == 279)) {
        advance(parser);
        if kind == 279 && accept(parser, &tokens, 60) > 0 {
            let name = expect(parser, &tokens, 257);
            expect(parser, &tokens, 62);
            return 0 - name;
        }
        return kind;
    }
    reject(tokens[(*parser).tokenIndex].byteOffset, 4);
    return 0;
};

let nodeIndex = function(node: Integer32): Integer32 {
    return (node - 262144) / 6;
};

let addNode = function(mem: &Buffer,
        parser: &*ParserState,
        syntax: &Buffer<SyntaxNode>,
        tokens: &Buffer<Token>, kind: Integer32, token: Integer32,
        first: Integer32, second: Integer32, third: Integer32): Integer32 {
    let slot = (*parser).nodeEnd;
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
    (*parser).nodeEnd = slot + 6;
    return slot;
};

let nodePart = function(mem: &Buffer,
        syntax: &Buffer<SyntaxNode>, node: Integer32, part: Integer32): Integer32 {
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

let appendNode = function(mem: &Buffer, head: Integer32, tail: Integer32, node: Integer32): Integer32 {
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

let parseExpression = function(mem: &Buffer,
        parser: &*ParserState,
        syntax: &Buffer<SyntaxNode>,
        tokens: &Buffer<Token>, minimum: Integer32, depth: Integer32): Integer32 {
    let token = (*parser).tokenIndex;
    let kind = current(parser, &tokens);
    if depth >= 128 { reject(tokens[token].byteOffset, 1); }
    let left: *Integer32 = 0;
    if kind == 33 || kind == 45 || kind == 38 || kind == 42 {
        advance(parser);
        left = addNode(&mem, parser, &syntax, &tokens, 1002, token, parseExpression(&mem, parser, &syntax, &tokens, 7, depth + 1), 0, 0);
    } else {
        if accept(parser, &tokens, 40) > 0 {
            left = parseExpression(&mem, parser, &syntax, &tokens, 1, depth + 1);
            expect(parser, &tokens, 41);
        } else {
            let nameFlag = (kind == 257) || (271 <= kind && kind <= 274)
                || (kind == 280) || (kind == 281) || (kind == 286) || (290 <= kind && kind <= 292);
            if !(nameFlag || (kind == 258) || (kind == 267) || (kind == 268)
                    || (kind == 284) || (kind == 285)) {
                reject(tokens[token].byteOffset, 4);
            }
            advance(parser);
            let bufferType: *Integer32 = 0;
            if kind == 290 {
                bufferType = expectGrowItem(parser, &tokens);
                if current(parser, &tokens) != 40 { reject(tokens[token].byteOffset, 4); }
            }
            if kind == 272 && accept(parser, &tokens, 60) > 0 {
                bufferType = expect(parser, &tokens, 257);
                expect(parser, &tokens, 62);
                if current(parser, &tokens) != 40 { reject(tokens[token].byteOffset, 4); }
            }
            if kind == 257 && current(parser, &tokens) == 123
                    && tokens[(*parser).tokenIndex + 1].kind == 257 && tokens[(*parser).tokenIndex + 2].kind == 58 {
                advance(parser);
                let fields: *Integer32 = 0;
                let last: *Integer32 = 0;
                while true {
                    let field = expect(parser, &tokens, 257);
                    expect(parser, &tokens, 58);
                    let value = parseExpression(&mem, parser, &syntax, &tokens, 1, depth + 1);
                    let initializer = addNode(&mem, parser, &syntax, &tokens, 1016, field, value, 0, 0);
                    fields = appendNode(&mem, fields, last, initializer);
                    last = initializer;
                    if accept(parser, &tokens, 44) == 0 { break; }
                    if current(parser, &tokens) == 125 { break; }
                }
                expect(parser, &tokens, 125);
                left = addNode(&mem, parser, &syntax, &tokens, 1015, token, fields, 0, 0);
            } else {
                if nameFlag && accept(parser, &tokens, 40) > 0 {
                    let head: *Integer32 = 0;
                    let tail: *Integer32 = 0;
                    if (current(parser, &tokens) != 41) {
                        while true {
                            let argument = parseExpression(&mem, parser, &syntax, &tokens, 1, depth + 1);
                            head = appendNode(&mem, head, tail, argument);
                            tail = argument;
                            if (accept(parser, &tokens, 44) == 0) { break; }
                        }
                    }
                    expect(parser, &tokens, 41);
                    left = addNode(&mem, parser, &syntax, &tokens, 1004, token, head, bufferType, 0);
                } else {
                    left = addNode(&mem, parser, &syntax, &tokens, 1001, token, 0, 0, 0);
                }
            }
        }
        while current(parser, &tokens) == 91 || current(parser, &tokens) == 46 {
            if accept(parser, &tokens, 46) > 0 {
                let field = expect(parser, &tokens, 257);
                left = addNode(&mem, parser, &syntax, &tokens, 1017, field, left, 0, 0);
            } else {
                let bracket = advance(parser);
                let index = parseExpression(&mem, parser, &syntax, &tokens, 1, depth + 1);
                expect(parser, &tokens, 93);
                left = addNode(&mem, parser, &syntax, &tokens, 1005, bracket, left, index, 0);
            }
        }
    }
    while precedence(current(parser, &tokens)) >= minimum {
        let operator = advance(parser);
        let power = precedence(tokens[operator].kind);
        let rightMinimum: *Integer32 = power + 1;
        if (tokens[operator].kind == 61) { rightMinimum = power; }
        let right = parseExpression(&mem, parser, &syntax, &tokens, rightMinimum, depth + 1);
        left = addNode(&mem, parser, &syntax, &tokens, 1003, operator, left, right, 0);
    }
    return left;
};

let parseStatement = function(mem: &Buffer,
        parser: &*ParserState,
        syntax: &Buffer<SyntaxNode>,
        tokens: &Buffer<Token>, mode: Integer32, depth: Integer32): Integer32 {
    // mode 0 is a top-level statement, 1 a nested statement, 2 a required block.
    let token = (*parser).tokenIndex;
    let kind = current(parser, &tokens);
    if depth >= 128 { reject(tokens[token].byteOffset, 1); }
    if (mode == 2) {
        expect(parser, &tokens, 123);
        let head: *Integer32 = 0;
        let tail: *Integer32 = 0;
        while (current(parser, &tokens) != 125) && (current(parser, &tokens) != 256) {
            let statement = parseStatement(&mem, parser, &syntax, &tokens, 1, depth + 1);
            head = appendNode(&mem, head, tail, statement);
            tail = statement;
        }
        expect(parser, &tokens, 125);
        return addNode(&mem, parser, &syntax, &tokens, 1010, token, head, 0, 0);
    }
    if (kind == 262) || (kind == 264) {
        advance(parser);
        let condition = parseExpression(&mem, parser, &syntax, &tokens, 1, 0);
        let body = parseStatement(&mem, parser, &syntax, &tokens, 2, depth + 1);
        let alternate: *Integer32 = 0;
        if (kind == 262) && accept(parser, &tokens, 263) > 0 {
            alternate = parseStatement(&mem, parser, &syntax, &tokens, 2, depth + 1);
        }
        return addNode(&mem, parser, &syntax, &tokens, kind, token, condition, body, alternate);
    }
    if kind == 288 {
        advance(parser);
        let value = parseExpression(&mem, parser, &syntax, &tokens, 1, 0);
        expect(parser, &tokens, 123);
        let head: *Integer32 = 0;
        let tail: *Integer32 = 0;
        while current(parser, &tokens) != 125 {
            let typeName = expect(parser, &tokens, 257);
            expect(parser, &tokens, 40);
            let binding = expect(parser, &tokens, 257);
            expect(parser, &tokens, 41);
            let block = parseStatement(&mem, parser, &syntax, &tokens, 2, depth + 1);
            let arm = addNode(&mem, parser, &syntax, &tokens, 1020, typeName, binding, block, 0);
            head = appendNode(&mem, head, tail, arm);
            tail = arm;
        }
        expect(parser, &tokens, 125);
        return addNode(&mem, parser, &syntax, &tokens, 288, token, value, head, 0);
    }
    if (kind == 265) || (kind == 266) {
        advance(parser);
        expect(parser, &tokens, 59);
        return addNode(&mem, parser, &syntax, &tokens, kind, token, 0, 0, 0);
    }
    if accept(parser, &tokens, 259) > 0 {
        let name = expect(parser, &tokens, 257);
        let annotation: *Integer32 = 0;
        let bindingKind: *Integer32 = 259;
        if accept(parser, &tokens, 58) > 0 {
            if accept(parser, &tokens, 42) > 0 { bindingKind = 1011; }
            if current(parser, &tokens) == 257 {
                annotation = 100000 + advance(parser);
            } else {
                annotation = expectType(parser, &tokens, false);
            }
        }
        expect(parser, &tokens, 61);
        if accept(parser, &tokens, 287) > 0 {
            if mode > 0 || annotation > 0 { reject(tokens[name].byteOffset, 4); }
            expect(parser, &tokens, 123);
            let fields: *Integer32 = 0;
            let last: *Integer32 = 0;
            let count: *Integer32 = 0;
            while current(parser, &tokens) != 125 {
                let field = expect(parser, &tokens, 257);
                expect(parser, &tokens, 58);
                let code = expectType(parser, &tokens, false);
                expect(parser, &tokens, 59);
                let node = addNode(&mem, parser, &syntax, &tokens, 1018, field, code, count, 0);
                count = count + 1;
                fields = appendNode(&mem, fields, last, node);
                last = node;
            }
            expect(parser, &tokens, 125);
            expect(parser, &tokens, 59);
            if count == 0 { reject(tokens[name].byteOffset, 6); }
            return addNode(&mem, parser, &syntax, &tokens, 287, name, fields, count, 0);
        }
        if accept(parser, &tokens, 260) > 0 {
            if mode > 0 || annotation > 0 { reject(tokens[name].byteOffset, 4); }
            expect(parser, &tokens, 40);
            let head: *Integer32 = 0;
            let tail: *Integer32 = 0;
            if (current(parser, &tokens) != 41) {
                while true {
                    let parameter = expect(parser, &tokens, 257);
                    expect(parser, &tokens, 58);
                    let parameterType = expectType(parser, &tokens, true);
                    let node = addNode(&mem, parser, &syntax, &tokens, 1012, parameter, parameterType, 0, 0);
                    head = appendNode(&mem, head, tail, node);
                    tail = node;
                    if (accept(parser, &tokens, 44) == 0) { break; }
                }
            }
            expect(parser, &tokens, 41);
            expect(parser, &tokens, 58);
            let result = expectType(parser, &tokens, false);
            let body = parseStatement(&mem, parser, &syntax, &tokens, 2, depth + 1);
            expect(parser, &tokens, 59);
            return addNode(&mem, parser, &syntax, &tokens, 260, name, head, result, body);
        }
        if current(parser, &tokens) == 257 && tokens[(*parser).tokenIndex + 1].kind == 124 {
            if mode > 0 || annotation > 0 { reject(tokens[name].byteOffset, 4); }
            let head: *Integer32 = 0;
            let tail: *Integer32 = 0;
            while true {
                let member = expect(parser, &tokens, 257);
                let entry = addNode(&mem, parser, &syntax, &tokens, 1021, member, 0, 0, 0);
                head = appendNode(&mem, head, tail, entry);
                tail = entry;
                if accept(parser, &tokens, 124) == 0 { break; }
            }
            expect(parser, &tokens, 59);
            return addNode(&mem, parser, &syntax, &tokens, 1022, name, head, 0, 0);
        }
        let initializer = parseExpression(&mem, parser, &syntax, &tokens, 1, 0);
        expect(parser, &tokens, 59);
        return addNode(&mem, parser, &syntax, &tokens, bindingKind, name, annotation, initializer, 0);
    }
    if accept(parser, &tokens, 261) > 0 {
        let result = parseExpression(&mem, parser, &syntax, &tokens, 1, 0);
        expect(parser, &tokens, 59);
        return addNode(&mem, parser, &syntax, &tokens, 261, token, result, 0, 0);
    }
    let expression = parseExpression(&mem, parser, &syntax, &tokens, 1, 0);
    if !((mem[expression] == 1004)
            || ((mem[expression] == 1003) && (tokens[mem[expression + 1]].kind == 61))) {
        reject(tokens[token].byteOffset, 4);
    }
    expect(parser, &tokens, 59);
    return addNode(&mem, parser, &syntax, &tokens, 1013, token, expression, 0, 0);
};

let parseSource = function(mem: &Buffer,
        parser: &*ParserState,
        syntax: &Buffer<SyntaxNode>,
        tokens: &Buffer<Token>): Integer32 {
    let head: *Integer32 = 0;
    let tail: *Integer32 = 0;
    (*parser).tokenIndex = 1;
    (*parser).nodeEnd = 262144;
    while (current(parser, &tokens) != 256) {
        let node = parseStatement(&mem, parser, &syntax, &tokens, 0, 0);
        head = appendNode(&mem, head, tail, node);
        tail = node;
    }
    return head;
};

let emitByte = function(mem: &Buffer,
        codegen: &*CodegenState, byte: Integer32): Integer32 {
    let slot = (*codegen).outputEnd;
    if slot >= 1048576 { reject(mem[0], 1); }
    mem[slot] = byte;
    (*codegen).outputEnd = slot + 1;
    return 0;
};

let emitDigits = function(mem: &Buffer,
        codegen: &*CodegenState, negative: Integer32): Integer32 {
    let quotient = negative / 10;
    if quotient != 0 { emitDigits(&mem, codegen, quotient); }
    return emitByte(&mem, codegen, b'0' - (negative % 10));
};

let emitNumber = function(mem: &Buffer,
        codegen: &*CodegenState, value: Integer32): Integer32 {
    // The negative range holds the signed minimum without overflow.
    if value < 0 {
        emitByte(&mem, codegen, b'-');
        return emitDigits(&mem, codegen, value);
    }
    return emitDigits(&mem, codegen, 0 - value);
};

let freshId = function(codegen: &*CodegenState): Integer32 {
    (*codegen).nextRegister = (*codegen).nextRegister + 1;
    return (*codegen).nextRegister;
};

let emitRegister = function(mem: &Buffer,
        codegen: &*CodegenState, id: Integer32): Integer32 {
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"%r");
    return emitNumber(&mem, codegen, id);
};

let startInstruction = function(mem: &Buffer,
        codegen: &*CodegenState): Integer32 {
    let id = freshId(codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ");
    emitRegister(&mem, codegen, id);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b" = ");
    return id;
};

let emitLabel = function(mem: &Buffer,
        codegen: &*CodegenState, id: Integer32): Integer32 {
    emitByte(&mem, codegen, b'L');
    emitNumber(&mem, codegen, id);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b":\n");
    (*codegen).currentBlock = id;
    return 0;
};

let emitLabelRef = function(mem: &Buffer,
        codegen: &*CodegenState, id: Integer32): Integer32 {
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"%L");
    return emitNumber(&mem, codegen, id);
};

let jump = function(mem: &Buffer,
        codegen: &*CodegenState, id: Integer32): Integer32 {
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  br label ");
    emitLabelRef(&mem, codegen, id);
    return emitByte(&mem, codegen, b'\n');
};

let jumpIf = function(mem: &Buffer,
        codegen: &*CodegenState, condition: Integer32, yes: Integer32, no: Integer32): Integer32 {
    let bit = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"icmp ne i32 ");
    emitRegister(&mem, codegen, condition);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", 0\n  br i1 ");
    emitRegister(&mem, codegen, bit);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", label ");
    emitLabelRef(&mem, codegen, yes);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", label ");
    emitLabelRef(&mem, codegen, no);
    return emitByte(&mem, codegen, b'\n');
};

let integerLiteral = function(mem: &Buffer,
        tokens: &Buffer<Token>, token: Integer32, negativeFlag: Boolean): Integer32 {
    let start = tokens[token].byteOffset;
    let end = start + tokens[token].byteLength;
    let position: *Integer32 = start;
    let result: *Integer32 = 0;
    let last: *Integer32 = 7;
    if negativeFlag { last = 8; }
    while position < end {
        let digit = byteAt(&mem, position) - b'0';
        if result < -214748364 || ((result == -214748364) && digit > last) {
            reject(start, 5);
        }
        result = result * 10 - digit;
        position = position + 1;
    }
    if negativeFlag { return result; }
    return 0 - result;
};

let emitConstant = function(mem: &Buffer,
        codegen: &*CodegenState, value: Integer32): Integer32 {
    let id = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"add i32 0, ");
    emitNumber(&mem, codegen, value);
    emitByte(&mem, codegen, b'\n');
    return id;
};

let sameName = function(mem: &Buffer,
        tokens: &Buffer<Token>, first: Integer32, second: Integer32): Boolean {
    let size = tokens[first].byteLength;
    if (size != tokens[second].byteLength) { return false; }
    let index: *Integer32 = 0;
    while index < size {
        if (byteAt(&mem, tokens[first].byteOffset + index) != byteAt(&mem, tokens[second].byteOffset + index)) {
            return false;
        }
        index = index + 1;
    }
    return true;
};

let bind = function(mem: &Buffer,
        codegen: &*CodegenState,
        tokens: &Buffer<Token>,
        bindings: &Buffer<Binding>, token: Integer32, typeCode: Integer32,
        pointer: Integer32, mutableFlag: Boolean): Integer32 {
    let slot = (*codegen).bindingEnd;
    if slot >= 8193 { reject(tokens[token].byteOffset, 1); }
    bindings[slot] = Binding {
        token: token, typeCode: typeCode, registerId: pointer, mutableFlag: mutableFlag,
    };
    (*codegen).bindingEnd = slot + 1;
    return slot;
};

let findBinding = function(mem: &Buffer,
        codegen: &*CodegenState,
        tokens: &Buffer<Token>,
        bindings: &Buffer<Binding>, token: Integer32): Integer32 {
    let slot: *Integer32 = (*codegen).bindingEnd - 1;
    while slot > 0 {
        if sameName(&mem, &tokens, bindings[slot].token, token) { return slot; }
        slot = slot - 1;
    }
    return 0;
};

// A type code above one million denotes a borrowed named record.
let isRecordBorrow = function(code: Integer32): Boolean {
    return 1000000 <= code && code < 2000000;
};

let isBufferBorrow = function(code: Integer32): Boolean {
    return code <= -1000000;
};

let isGrow = function(code: Integer32): Boolean {
    return 4000000 <= code && code < 5000000;
};

let isGrowBorrow = function(code: Integer32): Boolean {
    return 5000000 <= code && code < 6000000;
};

let itemType = function(code: Integer32): Integer32 {
    if isGrow(code) { return code - 4000000; }
    if code < 0 { return 0 - code; }
    return 269;
};

let isBorrow = function(code: Integer32): Boolean {
    return isRecordBorrow(code) || isBufferBorrow(code) || isGrowBorrow(code);
};

let isBuffer = function(code: Integer32): Boolean {
    return code == 279 || (code < 0 && !isBufferBorrow(code)) || isGrow(code);
};

let isAggregate = function(code: Integer32): Boolean {
    return 262144 <= code && code < 1000000;
};

let findFunction = function(mem: &Buffer,
        codegen: &*CodegenState,
        tokens: &Buffer<Token>, token: Integer32): Integer32 {
    let node: *Integer32 = (*codegen).programHead;
    let result: *Integer32 = 0;
    while node > 0 && node <= (*codegen).visibleDeclaration {
        if (mem[node] == 260) && sameName(&mem, &tokens, mem[node + 1], token) {
            result = node;
        }
        node = mem[node + 5];
    }
    return result;
};

// Record declarations use their AST node as a nominal type code.
// Negative record codes denote a buffer borrowing that record type.
let findRecord = function(mem: &Buffer,
        codegen: &*CodegenState,
        tokens: &Buffer<Token>, token: Integer32, limit: Integer32): Integer32 {
    let node: *Integer32 = (*codegen).programHead;
    while node > 0 && node < limit {
        if (mem[node] == 287 || mem[node] == 1022) && sameName(&mem, &tokens, mem[node + 1], token) { return node; }
        node = mem[node + 5];
    }
    return 0;
};

let requireRecord = function(mem: &Buffer,
        codegen: &*CodegenState,
        tokens: &Buffer<Token>, token: Integer32, limit: Integer32): Integer32 {
    let recordNode = findRecord(&mem, codegen, &tokens, token, limit);
    if recordNode == 0 { reject(tokens[token].byteOffset, 7); }
    return recordNode;
};

let findField = function(mem: &Buffer,
        tokens: &Buffer<Token>, recordNode: Integer32, token: Integer32): Integer32 {
    let field: *Integer32 = mem[recordNode + 2];
    while field > 0 {
        if sameName(&mem, &tokens, mem[field + 1], token) { return field; }
        field = mem[field + 5];
    }
    return 0;
};

let hasMember = function(mem: &Buffer, unionType: Integer32, recordType: Integer32): Boolean {
    if !isAggregate(unionType) || mem[unionType] != 1022 { return false; }
    let member: *Integer32 = mem[unionType + 2];
    while member > 0 {
        if mem[member + 2] == recordType { return true; }
        member = mem[member + 5];
    }
    return false;
};

let setExpressionType = function(expressionInfo: &Buffer<ExpressionInfo>, node: Integer32, code: Integer32): Integer32 {
    expressionInfo[nodeIndex(node)] = ExpressionInfo { typeCode: code, argumentRegister: 0 };
    return code;
};

let requireType = function(mem: &Buffer,
        expressionInfo: &Buffer<ExpressionInfo>,
        tokens: &Buffer<Token>, node: Integer32, expected: Integer32): Integer32 {
    if (expressionInfo[nodeIndex(node)].typeCode != expected) { reject(tokens[mem[node + 1]].byteOffset, 6); }
    return 0;
};

let emitStore = function(mem: &Buffer,
        codegen: &*CodegenState, value: Integer32, pointer: Integer32): Integer32 {
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  store i32 ");
    emitRegister(&mem, codegen, value);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ptr ");
    emitRegister(&mem, codegen, pointer);
    return emitByte(&mem, codegen, b'\n');
};

let emitSlot = function(mem: &Buffer,
        codegen: &*CodegenState, index: Integer32): Integer32 {
    let pointer = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"getelementptr i32, ptr %slots, i32 ");
    emitNumber(&mem, codegen, index - (*codegen).slotBase);
    emitByte(&mem, codegen, b'\n');
    return pointer;
};


let emitValueType = function(mem: &Buffer,
        codegen: &*CodegenState, code: Integer32): Integer32 {
    if isAggregate(code) {
        emitByte(&mem, codegen, b'[');
        emitNumber(&mem, codegen, mem[code + 3]);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b" x i32] ");
    } else {
        if isBuffer(code) || isBorrow(code) {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"ptr ");
        } else {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"i32 ");
        }
    }
    return 0;
};

let emitBufferAddress = function(mem: &Buffer,
        codegen: &*CodegenState, bufferId: Integer32, index: Integer32, code: Integer32): Integer32 {
    let address = startInstruction(&mem, codegen);
    if isGrow(code) {
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call ptr @sch.grow.address(ptr ");
    } else {
        if code < 0 {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call ptr @sch.record.address(ptr ");
        } else {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call ptr @sch.buffer.address(ptr ");
        }
    }
    emitRegister(&mem, codegen, bufferId);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i32 ");
    emitRegister(&mem, codegen, index);
    if code < 0 {
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i32 ");
        emitNumber(&mem, codegen, mem[0 - code + 3]);
    }
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b")\n");
    return address;
};

let bufferCapacity = function(mem: &Buffer,
        syntax: &Buffer<SyntaxNode>,
        tokens: &Buffer<Token>, declaration: Integer32): Integer32 {
    let initializer = mem[declaration + 3];
    if (mem[initializer] != 1004) || (tokens[mem[initializer + 1]].kind != 272) {
        return 0;
    }
    let argument = nodePart(&mem, &syntax, initializer, 0);
    let offset = tokens[mem[initializer + 1]].byteOffset;
    if (mem[declaration] != 259) || mem[declaration + 2] > 0 || (argument == 0)
            || (mem[argument] != 1001)
            || (tokens[mem[argument + 1]].kind != 258) { reject(offset, 6); }
    let size = integerLiteral(&mem, &tokens, mem[argument + 1], false);
    if size <= 0 || size > 1048576 { reject(offset, 5); }
    return size;
};

let allocationCode = function(mem: &Buffer,
        codegen: &*CodegenState,
        syntax: &Buffer<SyntaxNode>,
        tokens: &Buffer<Token>, declaration: Integer32): Integer32 {
    let name = nodePart(&mem, &syntax, mem[declaration + 3], 1);
    if name == 0 { return 279; }
    return 0 - requireRecord(&mem, codegen, &tokens, name, declaration);
};

let allocationWidth = function(mem: &Buffer, code: Integer32): Integer32 {
    let element = itemType(code);
    if isAggregate(element) { return mem[element + 3]; }
    return 1;
};

let extractCell = function(mem: &Buffer,
        codegen: &*CodegenState, code: Integer32, value: Integer32, index: Integer32): Integer32 {
    let result = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"extractvalue ");
    emitValueType(&mem, codegen, code);
    emitRegister(&mem, codegen, value);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
    emitNumber(&mem, codegen, index);
    emitByte(&mem, codegen, b'\n');
    return result;
};

let insertCell = function(mem: &Buffer,
        codegen: &*CodegenState, code: Integer32, value: Integer32,
        item: Integer32, index: Integer32): Integer32 {
    let result = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"insertvalue ");
    emitValueType(&mem, codegen, code);
    if value == 0 { (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"zeroinitializer"); }
    else { emitRegister(&mem, codegen, value); }
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i32 ");
    emitRegister(&mem, codegen, item);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
    emitNumber(&mem, codegen, index);
    emitByte(&mem, codegen, b'\n');
    return result;
};

let convertAggregate = function(mem: &Buffer,
        codegen: &*CodegenState, tokens: &Buffer<Token>, value: Integer32,
        actual: Integer32, expected: Integer32, token: Integer32): Integer32 {
    if actual == expected { return value; }
    if !hasMember(&mem, expected, actual) { reject(tokens[token].byteOffset, 6); }
    let tag = emitConstant(&mem, codegen, actual);
    let result: *Integer32 = insertCell(&mem, codegen, expected, 0, tag, 0);
    let index: *Integer32 = 0;
    while index < mem[actual + 3] {
        let item = extractCell(&mem, codegen, actual, value, index);
        result = insertCell(&mem, codegen, expected, result, item, index + 1);
        index = index + 1;
    }
    return result;
};

let unpackRecord = function(mem: &Buffer,
        codegen: &*CodegenState, value: Integer32, unionType: Integer32,
        recordType: Integer32): Integer32 {
    let result: *Integer32 = 0;
    let index: *Integer32 = 0;
    while index < mem[recordType + 3] {
        let item = extractCell(&mem, codegen, unionType, value, index + 1);
        result = insertCell(&mem, codegen, recordType, result, item, index);
        index = index + 1;
    }
    return result;
};

let fillUnion = function(mem: &Buffer,
        codegen: &*CodegenState, pointer: Integer32, capacity: Integer32,
        code: Integer32, value: Integer32): Integer32 {
    let entry = (*codegen).currentBlock;
    let loop = freshId(codegen);
    let end = freshId(codegen);
    let next = freshId(codegen);
    jump(&mem, codegen, loop);
    emitLabel(&mem, codegen, loop);
    let index = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"phi i32 [ 0, ");
    emitLabelRef(&mem, codegen, entry);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b" ], [ ");
    emitRegister(&mem, codegen, next);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
    emitLabelRef(&mem, codegen, loop);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b" ]\n");
    let address = emitBufferAddress(&mem, codegen, pointer, index, 0 - code);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  store ");
    emitValueType(&mem, codegen, code);
    emitRegister(&mem, codegen, value);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ptr ");
    emitRegister(&mem, codegen, address);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"\n  ");
    emitRegister(&mem, codegen, next);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b" = add i32 ");
    emitRegister(&mem, codegen, index);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", 1\n");
    let more = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"icmp ult i32 ");
    emitRegister(&mem, codegen, next);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
    emitNumber(&mem, codegen, capacity);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"\n  br i1 ");
    emitRegister(&mem, codegen, more);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", label ");
    emitLabelRef(&mem, codegen, loop);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", label ");
    emitLabelRef(&mem, codegen, end);
    emitByte(&mem, codegen, b'\n');
    return emitLabel(&mem, codegen, end);
};

let growItem = function(mem: &Buffer, codegen: &*CodegenState, tokens: &Buffer<Token>,
        token: Integer32, limit: Integer32): Integer32 {
    if tokens[token].kind == 269 { return 269; }
    return requireRecord(&mem, codegen, &tokens, token, limit);
};

let emitGrowLength = function(mem: &Buffer, codegen: &*CodegenState, pointer: Integer32): Integer32 {
    let id = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call i32 @sch.grow.length(ptr ");
    emitRegister(&mem, codegen, pointer);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b")\n");
    return id;
};

let emitGrowExtend = function(mem: &Buffer, codegen: &*CodegenState,
        pointer: Integer32, count: Integer32): Integer32 {
    let id = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call ptr @sch.grow.extend(ptr ");
    emitRegister(&mem, codegen, pointer);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i32 ");
    emitNumber(&mem, codegen, count);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b")\n");
    return id;
};

let emitGrowMark = function(mem: &Buffer, codegen: &*CodegenState): Integer32 {
    let id = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call ptr @sch.grow.mark()\n");
    return id;
};

let emitGrowRelease = function(mem: &Buffer, codegen: &*CodegenState, mark: Integer32): Integer32 {
    if mark == 0 { return 0; }
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  call void @sch.grow.release(ptr ");
    emitRegister(&mem, codegen, mark);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b")\n");
    return 0;
};

let emitByteCopy = function(mem: &Buffer,
        codegen: &*CodegenState,
        tokens: &Buffer<Token>, bufferId: Integer32, index: Integer32,
        token: Integer32, growFlag: Boolean): Integer32 {
    let start = tokens[token].byteOffset + 2;
    let end = tokens[token].byteOffset + tokens[token].byteLength - 1;
    let offset: *Integer32 = start;
    let size: *Integer32 = 0;
    while offset < end {
        size = size + 1;
        offset = offset + literalWidth(&mem, offset);
    }
    let address: *Integer32 = 0;
    if growFlag {
        if size == 0 { return index; }
        address = emitGrowExtend(&mem, codegen, bufferId, size);
    } else {
        address = startInstruction(&mem, codegen);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call ptr @sch.buffer.range(ptr ");
        emitRegister(&mem, codegen, bufferId);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i32 ");
        emitRegister(&mem, codegen, index);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i32 ");
        emitNumber(&mem, codegen, size);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b")\n");
    }
    if size > 0 {
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  store [");
        emitNumber(&mem, codegen, size);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b" x i32] [");
        offset = start;
        while offset < end {
            if offset > start {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
            }
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"i32 ");
            emitNumber(&mem, codegen, literalByte(&mem, offset));
            offset = offset + literalWidth(&mem, offset);
        }
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"], ptr ");
        emitRegister(&mem, codegen, address);
        emitByte(&mem, codegen, b'\n');
    }
    if growFlag { return index; }
    let result = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"add i32 ");
    emitRegister(&mem, codegen, index);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
    emitNumber(&mem, codegen, size);
    emitByte(&mem, codegen, b'\n');
    return result;
};

// Return the record binding that owns the storage of a writable expression.
let recordLocation = function(mem: &Buffer,
        codegen: &*CodegenState, tokens: &Buffer<Token>, bindings: &Buffer<Binding>,
        node: Integer32): Integer32 {
    let target: *Integer32 = node;
    let dereferenced = mem[node] == 1002 && tokens[mem[node + 1]].kind == 42;
    if dereferenced { target = mem[node + 2]; }
    if mem[target] != 1001 || tokens[mem[target + 1]].kind != 257 { return 0; }
    let binding = findBinding(&mem, codegen, &tokens, &bindings, mem[target + 1]);
    if binding == 0 { return 0; }
    let code = bindings[binding].typeCode;
    if dereferenced {
        if isRecordBorrow(code) { return binding; }
        return 0;
    }
    if isAggregate(code) && bindings[binding].mutableFlag { return binding; }
    return 0;
};

let locationType = function(binding: Binding): Integer32 {
    let code = binding.typeCode;
    if isRecordBorrow(code) { return code - 1000000; }
    return code;
};

let emitFieldAddress = function(mem: &Buffer,
        codegen: &*CodegenState, pointer: Integer32, field: Integer32): Integer32 {
    let address = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"getelementptr i32, ptr ");
    emitRegister(&mem, codegen, pointer);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i32 ");
    emitNumber(&mem, codegen, field);
    emitByte(&mem, codegen, b'\n');
    return address;
};

let emitLoad = function(mem: &Buffer,
        codegen: &*CodegenState, code: Integer32, pointer: Integer32): Integer32 {
    let id = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"load ");
    emitValueType(&mem, codegen, code);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ptr ");
    emitRegister(&mem, codegen, pointer);
    emitByte(&mem, codegen, b'\n');
    return id;
};

let emitRecordStore = function(mem: &Buffer,
        codegen: &*CodegenState, code: Integer32,
        value: Integer32, pointer: Integer32): Integer32 {
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  store ");
    emitValueType(&mem, codegen, code);
    emitRegister(&mem, codegen, value);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ptr ");
    emitRegister(&mem, codegen, pointer);
    return emitByte(&mem, codegen, b'\n');
};

let copyBufferArgument = function(mem: &Buffer, codegen: &*CodegenState,
        pointer: Integer32, code: Integer32): Integer32 {
    let rows = emitLoad(&mem, codegen, 269, pointer);
    let cells = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"mul i32 ");
    emitRegister(&mem, codegen, rows);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
    emitNumber(&mem, codegen, allocationWidth(&mem, code));
    emitByte(&mem, codegen, b'\n');
    let count = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"add i32 ");
    emitRegister(&mem, codegen, cells);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", 1\n");
    let snapshot = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"alloca i32, i32 ");
    emitRegister(&mem, codegen, count);
    emitByte(&mem, codegen, b'\n');
    let bytes = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"mul i32 4, ");
    emitRegister(&mem, codegen, count);
    emitByte(&mem, codegen, b'\n');
    let length = startInstruction(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"zext i32 ");
    emitRegister(&mem, codegen, bytes);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b" to i64\n  call void @llvm.memcpy.p0.p0.i64(ptr ");
    emitRegister(&mem, codegen, snapshot);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ptr ");
    emitRegister(&mem, codegen, pointer);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i64 ");
    emitRegister(&mem, codegen, length);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i1 false)\n");
    return snapshot;
};

let emitExpression = function(mem: &Buffer,
        codegen: &*CodegenState,
        syntax: &Buffer<SyntaxNode>,
        expressionInfo: &Buffer<ExpressionInfo>,
        tokens: &Buffer<Token>,
        bindings: &Buffer<Binding>, node: Integer32, depth: Integer32): Integer32 {
    let category = mem[node];
    let token = mem[node + 1];
    let kind = tokens[token].kind;
    let first = nodePart(&mem, &syntax, node, 0);
    let second = nodePart(&mem, &syntax, node, 1);
    if depth >= 128 { reject(tokens[token].byteOffset, 1); }
    setExpressionType(&expressionInfo, node, 269);
    if (category == 1001) {
        if (kind == 284) { return emitConstant(&mem, codegen, literalByte(&mem, tokens[token].byteOffset + 2)); }
        if (kind == 285) { reject(tokens[token].byteOffset, 6); }
        if (kind == 258) { return emitConstant(&mem, codegen, integerLiteral(&mem, &tokens, token, false)); }
        if (kind == 267) || (kind == 268) {
            setExpressionType(&expressionInfo, node, 270);
            if (kind == 267) { return emitConstant(&mem, codegen, 1); }
            return emitConstant(&mem, codegen, 0);
        }
        let binding = findBinding(&mem, codegen, &tokens, &bindings, token);
        if (binding == 0) { reject(tokens[token].byteOffset, 7); }
        let code = bindings[binding].typeCode;
        setExpressionType(&expressionInfo, node, code);
        if isBuffer(code) || isBorrow(code)
                || (isAggregate(code) && !bindings[binding].mutableFlag) {
            return bindings[binding].registerId;
        }
        return emitLoad(&mem, codegen, code, bindings[binding].registerId);
    }
    if category == 1015 {
        let recordNode = requireRecord(&mem, codegen, &tokens, token, (*codegen).visibleDeclaration);
        if mem[recordNode] != 287 { reject(tokens[token].byteOffset, 6); }
        let initializer: *Integer32 = first;
        let value: *Integer32 = 0;
        let count: *Integer32 = 0;
        while initializer > 0 {
            let name = mem[initializer + 1];
            let field = findField(&mem, &tokens, recordNode, name);
            if field == 0 { reject(tokens[name].byteOffset, 6); }
            let previous: *Integer32 = first;
            while previous < initializer {
                if sameName(&mem, &tokens, mem[previous + 1], name) { reject(tokens[name].byteOffset, 6); }
                previous = mem[previous + 5];
            }
            let expression = mem[initializer + 2];
            let item = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, expression, depth + 1);
            requireType(&mem, &expressionInfo, &tokens, expression, mem[field + 2]);
            let result = startInstruction(&mem, codegen);
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"insertvalue ");
            emitValueType(&mem, codegen, recordNode);
            if value == 0 { (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"poison"); }
            else { emitRegister(&mem, codegen, value); }
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i32 ");
            emitRegister(&mem, codegen, item);
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
            emitNumber(&mem, codegen, mem[field + 3]);
            emitByte(&mem, codegen, b'\n');
            value = result;
            count = count + 1;
            initializer = mem[initializer + 5];
        }
        if count != mem[recordNode + 3] { reject(tokens[token].byteOffset, 6); }
        setExpressionType(&expressionInfo, node, recordNode);
        return value;
    }
    if category == 1017 {
        let location = recordLocation(&mem, codegen, &tokens, &bindings, first);
        if location > 0 {
            let field = findField(&mem, &tokens, locationType(bindings[location]), token);
            if field == 0 { reject(tokens[token].byteOffset, 6); }
            let address = emitFieldAddress(&mem, codegen, bindings[location].registerId, mem[field + 3]);
            setExpressionType(&expressionInfo, node, mem[field + 2]);
            return emitLoad(&mem, codegen, mem[field + 2], address);
        }
        let value = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, first, depth + 1);
        let recordNode = expressionInfo[nodeIndex(first)].typeCode;
        if isGrow(recordNode) {
            let offset = tokens[token].byteOffset;
            if tokens[token].byteLength != 6 || byteAt(&mem, offset) != b'l'
                    || byteAt(&mem, offset + 1) != b'e' || byteAt(&mem, offset + 2) != b'n'
                    || byteAt(&mem, offset + 3) != b'g' || byteAt(&mem, offset + 4) != b't'
                    || byteAt(&mem, offset + 5) != b'h' { reject(offset, 6); }
            return emitGrowLength(&mem, codegen, value);
        }
        if !isAggregate(recordNode) || mem[recordNode] != 287 { reject(tokens[token].byteOffset, 6); }
        let field = findField(&mem, &tokens, recordNode, token);
        if field == 0 { reject(tokens[token].byteOffset, 6); }
        let result = startInstruction(&mem, codegen);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"extractvalue ");
        emitValueType(&mem, codegen, recordNode);
        emitRegister(&mem, codegen, value);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
        emitNumber(&mem, codegen, mem[field + 3]);
        emitByte(&mem, codegen, b'\n');
        setExpressionType(&expressionInfo, node, mem[field + 2]);
        return result;
    }
    if (category == 1005) {
        let bufferId = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, first, depth + 1);
        let code = expressionInfo[nodeIndex(first)].typeCode;
        if !isBuffer(code) { reject(tokens[token].byteOffset, 6); }
        setExpressionType(&expressionInfo, node, itemType(code));
        let index = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, second, depth + 1);
        requireType(&mem, &expressionInfo, &tokens, second, 269);
        let address = emitBufferAddress(&mem, codegen, bufferId, index, code);
        let value = startInstruction(&mem, codegen);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"load ");
        emitValueType(&mem, codegen, expressionInfo[nodeIndex(node)].typeCode);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ptr ");
        emitRegister(&mem, codegen, address);
        emitByte(&mem, codegen, b'\n');
        return value;
    }
    if (category == 1004) {
        if kind == 272 || kind == 281 || kind == 290 { reject(tokens[token].byteOffset, 6); }
        if kind == 291 || kind == 292 {
            if first == 0 { reject(tokens[token].byteOffset, 6); }
            let secondArg = mem[first + 5];
            if secondArg == 0 || mem[secondArg + 5] > 0 { reject(tokens[token].byteOffset, 6); }
            let pointer = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, first, depth + 1);
            let borrow = expressionInfo[nodeIndex(first)].typeCode;
            if !isGrowBorrow(borrow) { reject(tokens[token].byteOffset, 6); }
            let element = borrow - 5000000;
            if kind == 292 {
                let bytesToken = mem[secondArg + 1];
                if element != 269 || mem[secondArg] != 1001 || tokens[bytesToken].kind != 285 {
                    reject(tokens[token].byteOffset, 6);
                }
                let start = emitGrowLength(&mem, codegen, pointer);
                return emitByteCopy(&mem, codegen, &tokens, pointer, start, bytesToken, true);
            }
            let value = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, secondArg, depth + 1);
            let stored = convertAggregate(&mem, codegen, &tokens, value, expressionInfo[nodeIndex(secondArg)].typeCode, element, token);
            let index = emitGrowLength(&mem, codegen, pointer);
            let address = emitGrowExtend(&mem, codegen, pointer, 1);
            emitRecordStore(&mem, codegen, element, stored, address);
            return index;
        }
        if (kind == 286) {
            if (first == 0) { reject(tokens[token].byteOffset, 6); }
            let start = mem[first + 5];
            if (start == 0) { reject(tokens[token].byteOffset, 6); }
            let bytes = mem[start + 5];
            if (bytes == 0) || mem[bytes + 5] > 0 || (mem[bytes] != 1001)
                    || (tokens[mem[bytes + 1]].kind != 285) {
                reject(tokens[token].byteOffset, 6);
            }
            let bufferId = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, first, depth + 1);
            requireType(&mem, &expressionInfo, &tokens, first, 279 - 2000000);
            let index = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, start, depth + 1);
            requireType(&mem, &expressionInfo, &tokens, start, 269);
            return emitByteCopy(&mem, codegen, &tokens, bufferId, index, mem[bytes + 1], false);
        }
        if (kind == 273) {
            if first > 0 { reject(tokens[token].byteOffset, 6); }
            let id = startInstruction(&mem, codegen);
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call i32 @sch.io.readByte()\n");
            return id;
        }
        if (kind == 274) || (kind == 280) {
            if (first == 0) || mem[first + 5] > 0 { reject(tokens[token].byteOffset, 6); }
            let value = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, first, depth + 1);
            requireType(&mem, &expressionInfo, &tokens, first, 269);
            let id = startInstruction(&mem, codegen);
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call i32 @sch.io.write(i32 ");
            if (kind == 274) { emitByte(&mem, codegen, b'1'); }
            else { emitByte(&mem, codegen, b'2'); }
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i32 ");
            emitRegister(&mem, codegen, value);
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b")\n");
            return id;
        }
        if (kind == 271) {
            if (first == 0) || mem[first + 5] > 0 { reject(tokens[token].byteOffset, 6); }
            let value = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, first, depth + 1);
            if expressionInfo[nodeIndex(first)].typeCode != 269 && expressionInfo[nodeIndex(first)].typeCode != 270 {
                reject(tokens[token].byteOffset, 6);
            }
            if (expressionInfo[nodeIndex(first)].typeCode == 270) {
                let bit = startInstruction(&mem, codegen);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"icmp ne i32 ");
                emitRegister(&mem, codegen, value);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", 0\n");
                let stringId = startInstruction(&mem, codegen);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"select i1 ");
                emitRegister(&mem, codegen, bit);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ptr @.true, ptr @.false\n  call i32 @puts(ptr ");
                emitRegister(&mem, codegen, stringId);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b")\n");
            } else {
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  call i32 (ptr, ...) @printf(ptr @.fmt, i32 ");
                emitRegister(&mem, codegen, value);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b")\n");
            }
            setExpressionType(&expressionInfo, node, 0);
            return 0;
        }
        let functionNode = findFunction(&mem, codegen, &tokens, token);
        if (functionNode == 0) || findBinding(&mem, codegen, &tokens, &bindings, token) > 0 { reject(tokens[token].byteOffset, 7); }
        let parameter: *Integer32 = mem[functionNode + 2];
        let argument: *Integer32 = first;
        let savedStack: *Integer32 = 0;
        let savedOwners: *Integer32 = 0;
        while argument > 0 && parameter > 0 {
            let value: *Integer32 = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, argument, depth + 1);
            let code = mem[parameter + 2];
            if isAggregate(code) {
                value = convertAggregate(&mem, codegen, &tokens, value,
                    expressionInfo[nodeIndex(argument)].typeCode, code, mem[argument + 1]);
            } else {
                requireType(&mem, &expressionInfo, &tokens, argument, code);
            }
            if isGrow(code) {
                if savedOwners == 0 { savedOwners = emitGrowMark(&mem, codegen); }
                let snapshot = startInstruction(&mem, codegen);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call ptr @sch.grow.copy(ptr ");
                emitRegister(&mem, codegen, value);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b")\n");
                value = snapshot;
            } else {
                if isBuffer(code) {
                    if savedStack == 0 {
                        savedStack = startInstruction(&mem, codegen);
                        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call ptr @llvm.stacksave.p0()\n");
                    }
                    value = copyBufferArgument(&mem, codegen, value, code);
                }
            }
            expressionInfo[nodeIndex(argument)] = ExpressionInfo {
                typeCode: code, argumentRegister: value,
            };
            argument = mem[argument + 5];
            parameter = mem[parameter + 5];
        }
        if argument > 0 || parameter > 0 { reject(tokens[token].byteOffset, 6); }
        let id = startInstruction(&mem, codegen);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call i32 @f");
        emitNumber(&mem, codegen, functionNode);
        emitByte(&mem, codegen, b'(');
        argument = first;
        while argument > 0 {
            if (argument != first) {
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
            }
            emitValueType(&mem, codegen, expressionInfo[nodeIndex(argument)].typeCode);
            emitRegister(&mem, codegen, expressionInfo[nodeIndex(argument)].argumentRegister);
            argument = mem[argument + 5];
        }
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b")\n");
        if savedStack > 0 {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  call void @llvm.stackrestore.p0(ptr ");
            emitRegister(&mem, codegen, savedStack);
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b")\n");
        }
        emitGrowRelease(&mem, codegen, savedOwners);
        setExpressionType(&expressionInfo, node, mem[functionNode + 3]);
        return id;
    }
    if (category == 1002) {
        if kind == 38 {
            if mem[first] != 1001 { reject(tokens[token].byteOffset, 6); }
            let name = mem[first + 1];
            if tokens[name].kind != 257 { reject(tokens[token].byteOffset, 6); }
            let binding = findBinding(&mem, codegen, &tokens, &bindings, name);
            if binding == 0 { reject(tokens[name].byteOffset, 7); }
            let code = bindings[binding].typeCode;
            if isGrow(code) {
                setExpressionType(&expressionInfo, node, code + 1000000);
            } else {
                if isBuffer(code) {
                    setExpressionType(&expressionInfo, node, code - 2000000);
                } else {
                    if !isAggregate(code) || !bindings[binding].mutableFlag {
                        reject(tokens[token].byteOffset, 6);
                    }
                    setExpressionType(&expressionInfo, node, code + 1000000);
                }
            }
            return bindings[binding].registerId;
        }
        if kind == 42 {
            let binding = recordLocation(&mem, codegen, &tokens, &bindings, node);
            if binding == 0 { reject(tokens[token].byteOffset, 6); }
            let code = locationType(bindings[binding]);
            setExpressionType(&expressionInfo, node, code);
            return emitLoad(&mem, codegen, code, bindings[binding].registerId);
        }
        let innerToken = mem[first + 1];
        if (kind == 45) && (mem[first] == 1001) && (tokens[innerToken].kind == 258) {
            return emitConstant(&mem, codegen, integerLiteral(&mem, &tokens, innerToken, true));
        }
        let value = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, first, depth + 1);
        let id = startInstruction(&mem, codegen);
        if (kind == 33) {
            requireType(&mem, &expressionInfo, &tokens, first, 270);
            setExpressionType(&expressionInfo, node, 270);
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"xor i32 1, ");
        } else {
            requireType(&mem, &expressionInfo, &tokens, first, 269);
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"sub i32 0, ");
        }
        emitRegister(&mem, codegen, value);
        emitByte(&mem, codegen, b'\n');
        return id;
    }
    if (kind == 61) {
        if mem[first] == 1017 {
            let location = recordLocation(&mem, codegen, &tokens, &bindings, mem[first + 2]);
            if location == 0 { reject(tokens[token].byteOffset, 6); }
            let fieldName = mem[first + 1];
            let field = findField(&mem, &tokens, locationType(bindings[location]), fieldName);
            if field == 0 { reject(tokens[fieldName].byteOffset, 6); }
            let value = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, second, depth + 1);
            let code = mem[field + 2];
            requireType(&mem, &expressionInfo, &tokens, second, code);
            let address = emitFieldAddress(&mem, codegen, bindings[location].registerId, mem[field + 3]);
            emitStore(&mem, codegen, value, address);
            setExpressionType(&expressionInfo, node, code);
            return value;
        }
        let location = recordLocation(&mem, codegen, &tokens, &bindings, first);
        if location > 0 {
            let code = locationType(bindings[location]);
            let value = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, second, depth + 1);
            requireType(&mem, &expressionInfo, &tokens, second, code);
            emitRecordStore(&mem, codegen, code, value, bindings[location].registerId);
            setExpressionType(&expressionInfo, node, code);
            return value;
        }
        if (mem[first] == 1005) {
            let base = mem[first + 2];
            let indexNode = mem[first + 3];
            let bufferId = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, base, depth + 1);
            let code = expressionInfo[nodeIndex(base)].typeCode;
            if !isBuffer(code) { reject(tokens[token].byteOffset, 6); }
            let index = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, indexNode, depth + 1);
            requireType(&mem, &expressionInfo, &tokens, indexNode, 269);
            let checked = emitBufferAddress(&mem, codegen, bufferId, index, code);
            let value = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, second, depth + 1);
            let address: *Integer32 = checked;
            // The right-hand side can grow the same buffer through a borrow.
            if isGrow(code) { address = emitBufferAddress(&mem, codegen, bufferId, index, code); }
            let recordNode = itemType(code);
            if isAggregate(recordNode) {
                let stored = convertAggregate(&mem, codegen, &tokens, value, expressionInfo[nodeIndex(second)].typeCode, recordNode, token);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  store ");
                emitValueType(&mem, codegen, recordNode);
                emitRegister(&mem, codegen, stored);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ptr ");
                emitRegister(&mem, codegen, address);
                emitByte(&mem, codegen, b'\n');
                setExpressionType(&expressionInfo, node, recordNode);
                return stored;
            } else {
                requireType(&mem, &expressionInfo, &tokens, second, 269);
                emitStore(&mem, codegen, value, address);
            }
            return value;
        }
        let target = mem[first + 1];
        if (mem[first] != 1001) || (tokens[target].kind != 257) { reject(tokens[token].byteOffset, 6); }
        let binding = findBinding(&mem, codegen, &tokens, &bindings, target);
        if (binding == 0) || !bindings[binding].mutableFlag { reject(tokens[token].byteOffset, 6); }
        let value = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, second, depth + 1);
        requireType(&mem, &expressionInfo, &tokens, second, 269);
        emitStore(&mem, codegen, value, bindings[binding].registerId);
        return value;
    }
    let left = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, first, depth + 1);
    if (kind == 275) || (kind == 276) {
        requireType(&mem, &expressionInfo, &tokens, first, 270);
        let lhsLabel = (*codegen).currentBlock;
        let rhs = freshId(codegen);
        let end = freshId(codegen);
        let shortcut: *Integer32 = 0;
        if (kind == 275) { jumpIf(&mem, codegen, left, rhs, end); }
        else { shortcut = 1; jumpIf(&mem, codegen, left, end, rhs); }
        emitLabel(&mem, codegen, rhs);
        let right = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, second, depth + 1);
        requireType(&mem, &expressionInfo, &tokens, second, 270);
        let rhsLabel = (*codegen).currentBlock;
        jump(&mem, codegen, end);
        emitLabel(&mem, codegen, end);
        let id = startInstruction(&mem, codegen);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"phi i32 [ ");
        emitNumber(&mem, codegen, shortcut);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
        emitLabelRef(&mem, codegen, lhsLabel);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b" ], [ ");
        emitRegister(&mem, codegen, right);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
        emitLabelRef(&mem, codegen, rhsLabel);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b" ]\n");
        setExpressionType(&expressionInfo, node, 270);
        return id;
    }
    let right = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, second, depth + 1);
    requireType(&mem, &expressionInfo, &tokens, first, 269);
    requireType(&mem, &expressionInfo, &tokens, second, 269);
    let id = startInstruction(&mem, codegen);
    if (kind == 47) || (kind == 37) {
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call i32 @sch.int.divide(i32 ");
        emitRegister(&mem, codegen, left);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i32 ");
        emitRegister(&mem, codegen, right);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i1 ");
        if (kind == 37) {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"true)\n");
        } else {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"false)\n");
        }
        return id;
    }
    if (precedence(kind) == 4) {
        if (kind == 282) {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"icmp eq i32 ");
        }
        if (kind == 283) {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"icmp ne i32 ");
        }
        if (kind == 60) {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"icmp slt i32 ");
        }
        if (kind == 62) {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"icmp sgt i32 ");
        }
        if (kind == 277) {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"icmp sle i32 ");
        }
        if (kind == 278) {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"icmp sge i32 ");
        }
    } else {
        if (kind == 43) {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"add i32 ");
        }
        if (kind == 45) {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"sub i32 ");
        }
        if (kind == 42) {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"mul i32 ");
        }
    }
    emitRegister(&mem, codegen, left);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
    emitRegister(&mem, codegen, right);
    emitByte(&mem, codegen, b'\n');
    if (precedence(kind) == 4) {
        let value = startInstruction(&mem, codegen);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"zext i1 ");
        emitRegister(&mem, codegen, id);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b" to i32\n");
        setExpressionType(&expressionInfo, node, 270);
        return value;
    }
    return id;
};


let hasBreak = function(mem: &Buffer,
        syntax: &Buffer<SyntaxNode>, head: Integer32): Boolean {
    let node: *Integer32 = head;
    while node > 0 {
        if (mem[node] == 265) { return true; }
        if mem[node] == 288 {
            let arm: *Integer32 = mem[node + 3];
            while arm > 0 {
                if hasBreak(&mem, &syntax, mem[mem[arm + 3] + 2]) { return true; }
                arm = mem[arm + 5];
            }
        }
        if (mem[node] == 262) {
            let alternate = nodePart(&mem, &syntax, node, 2);
            if hasBreak(&mem, &syntax, mem[nodePart(&mem, &syntax, node, 1) + 2]) { return true; }
            if alternate > 0 && hasBreak(&mem, &syntax, mem[alternate + 2]) { return true; }
        }
        node = mem[node + 5];
    }
    return false;
};

let emitStatements = function(mem: &Buffer,
        codegen: &*CodegenState,
        syntax: &Buffer<SyntaxNode>,
        expressionInfo: &Buffer<ExpressionInfo>,
        tokens: &Buffer<Token>,
        bindings: &Buffer<Binding>, head: Integer32, loopTest: Integer32,
        loopExit: Integer32, loopMark: Integer32, topFlag: Boolean): Boolean {
    let scopeMark: *Integer32 = 0;
    if (*codegen).growUsedFlag { scopeMark = emitGrowMark(&mem, codegen); }
    let node: *Integer32 = head;
    let falls: *Integer32 = 1;
    while node > 0 {
        let kind = mem[node];
        let token = mem[node + 1];
        let first = nodePart(&mem, &syntax, node, 0);
        let second = nodePart(&mem, &syntax, node, 1);
        let third: *Integer32 = 0;
        if kind == 262 { third = nodePart(&mem, &syntax, node, 2); }
        if topFlag { (*codegen).visibleDeclaration = node; }
        if kind == 260 || kind == 287 || kind == 1022 {
            node = mem[node + 5];
            continue;
        }
        if (falls == 0) { reject(tokens[token].byteOffset, 8); }
        if (kind == 259) || (kind == 1011) {
            if mem[second] == 1004 && tokens[mem[second + 1]].kind == 290 {
                if kind != 259 || first != 0 || nodePart(&mem, &syntax, second, 0) != 0 {
                    reject(tokens[token].byteOffset, 6);
                }
                let element = growItem(&mem, codegen, &tokens, nodePart(&mem, &syntax, second, 1), node);
                let code = 4000000 + element;
                let pointer = startInstruction(&mem, codegen);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"call ptr @sch.grow.new(i32 ");
                emitNumber(&mem, codegen, allocationWidth(&mem, code));
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b")\n");
                bind(&mem, codegen, &tokens, &bindings, token, code, pointer, false);
                node = mem[node + 5];
                continue;
            }
            let capacity = bufferCapacity(&mem, &syntax, &tokens, node);
            if capacity > 0 {
                let pointer = mem[node + 4];
                let code = allocationCode(&mem, codegen, &syntax, &tokens, node);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  call void @sch.buffer.initialize(ptr ");
                emitRegister(&mem, codegen, pointer);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i32 ");
                emitNumber(&mem, codegen, capacity * allocationWidth(&mem, code));
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b")\n");
                if code < 0 {
                    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  store i32 ");
                    emitNumber(&mem, codegen, capacity);
                    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ptr ");
                    emitRegister(&mem, codegen, pointer);
                    emitByte(&mem, codegen, b'\n');
                }
                let initializer = mem[nodePart(&mem, &syntax, second, 0) + 5];
                if code < 0 && mem[0 - code] == 1022 {
                    if initializer == 0 || mem[initializer + 5] > 0 { reject(tokens[token].byteOffset, 6); }
                    let item = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, initializer, 0);
                    let packed = convertAggregate(&mem, codegen, &tokens, item, expressionInfo[nodeIndex(initializer)].typeCode, 0 - code, token);
                    fillUnion(&mem, codegen, pointer, capacity, 0 - code, packed);
                } else {
                    if initializer > 0 { reject(tokens[token].byteOffset, 6); }
                }
                bind(&mem, codegen, &tokens, &bindings, token, code, pointer, false);
                node = mem[node + 5];
                continue;
            }
            let raw = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, second, 0);
            let inferred: *Integer32 = expressionInfo[nodeIndex(second)].typeCode;
            let value: *Integer32 = raw;
            if first >= 100000 {
                let declared = requireRecord(&mem, codegen, &tokens, first - 100000, (*codegen).visibleDeclaration);
                value = convertAggregate(&mem, codegen, &tokens, raw, inferred, declared, token);
                inferred = declared;
            }
            if inferred <= 0 || isBuffer(inferred) || isBorrow(inferred) || (first > 0 && first < 100000 && first != inferred) {
                reject(tokens[token].byteOffset, 6);
            }
            let mutableFlag = kind == 1011;
            if mutableFlag && inferred != 269 && (!isAggregate(inferred) || mem[inferred] != 287) {
                reject(tokens[token].byteOffset, 6);
            }
            if isAggregate(inferred) {
                if mutableFlag {
                    let pointer = mem[node + 4];
                    emitRecordStore(&mem, codegen, inferred, value, pointer);
                    bind(&mem, codegen, &tokens, &bindings, token, inferred, pointer, true);
                } else {
                    bind(&mem, codegen, &tokens, &bindings, token, inferred, value, false);
                }
            } else {
                let pointer = emitSlot(&mem, codegen, node);
                emitStore(&mem, codegen, value, pointer);
                bind(&mem, codegen, &tokens, &bindings, token, inferred, pointer, mutableFlag);
            }
        }
        if (kind == 1013) {
            if (mem[first] == 1004) && (tokens[mem[first + 1]].kind == 281) {
                if nodePart(&mem, &syntax, first, 0) > 0 { reject(tokens[token].byteOffset, 6); }
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  call void @exit(i32 1)\n  unreachable\n");
                falls = 0;
            } else {
                emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, first, 0);
                if isBorrow(expressionInfo[nodeIndex(first)].typeCode) { reject(tokens[token].byteOffset, 6); }
            }
        }
        if (kind == 261) {
            if ((*codegen).returnType == 0) { reject(tokens[token].byteOffset, 8); }
            let result = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, first, 0);
            requireType(&mem, &expressionInfo, &tokens, first, (*codegen).returnType);
            emitGrowRelease(&mem, codegen, (*codegen).functionMark);
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ret i32 ");
            emitRegister(&mem, codegen, result);
            emitByte(&mem, codegen, b'\n');
            falls = 0;
        }
        if (kind == 265) || (kind == 266) {
            if (loopTest == 0) { reject(tokens[token].byteOffset, 8); }
            emitGrowRelease(&mem, codegen, loopMark);
            if (kind == 265) { jump(&mem, codegen, loopExit); }
            else { jump(&mem, codegen, loopTest); }
            falls = 0;
        }
        if kind == 288 {
            let value = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, first, 0);
            let unionType = expressionInfo[nodeIndex(first)].typeCode;
            if unionType < 262144 || mem[unionType] != 1022 { reject(tokens[token].byteOffset, 6); }
            let tag = extractCell(&mem, codegen, unionType, value, 0);
            let end = freshId(codegen);
            let bindingBase = (*codegen).bindingEnd;
            let arm: *Integer32 = second;
            let count: *Integer32 = 0;
            let fallsCount: *Integer32 = 0;
            while arm > 0 {
                let name = mem[arm + 1];
                let recordType = requireRecord(&mem, codegen, &tokens, name, (*codegen).visibleDeclaration);
                if !hasMember(&mem, unionType, recordType) { reject(tokens[name].byteOffset, 6); }
                let previous: *Integer32 = second;
                while previous < arm {
                    if sameName(&mem, &tokens, mem[previous + 1], name) { reject(tokens[name].byteOffset, 6); }
                    previous = mem[previous + 5];
                }
                let yes = freshId(codegen);
                let next = freshId(codegen);
                let equal = startInstruction(&mem, codegen);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"icmp eq i32 ");
                emitRegister(&mem, codegen, tag);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
                emitNumber(&mem, codegen, recordType);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"\n  br i1 ");
                emitRegister(&mem, codegen, equal);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", label ");
                emitLabelRef(&mem, codegen, yes);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", label ");
                emitLabelRef(&mem, codegen, next);
                emitByte(&mem, codegen, b'\n');
                emitLabel(&mem, codegen, yes);
                let narrowed = unpackRecord(&mem, codegen, value, unionType, recordType);
                bind(&mem, codegen, &tokens, &bindings, mem[arm + 2], recordType, narrowed, false);
                if emitStatements(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, mem[mem[arm + 3] + 2], loopTest, loopExit, loopMark, false) {
                    jump(&mem, codegen, end);
                    fallsCount = fallsCount + 1;
                }
                (*codegen).bindingEnd = bindingBase;
                emitLabel(&mem, codegen, next);
                arm = mem[arm + 5];
                count = count + 1;
            }
            if count != mem[unionType + 4] { reject(tokens[token].byteOffset, 9); }
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  unreachable\n");
            if fallsCount > 0 { emitLabel(&mem, codegen, end); }
            else { falls = 0; }
        }
        if (kind == 262) {
            let predicate = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, first, 0);
            requireType(&mem, &expressionInfo, &tokens, first, 270);
            let yes = freshId(codegen);
            let no = freshId(codegen);
            let end = freshId(codegen);
            jumpIf(&mem, codegen, predicate, yes, no);
            let bindingBase = (*codegen).bindingEnd;
            emitLabel(&mem, codegen, yes);
            let yesFalls = emitStatements(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, mem[second + 2], loopTest, loopExit, loopMark, false);
            (*codegen).bindingEnd = bindingBase;
            if yesFalls { jump(&mem, codegen, end); }
            emitLabel(&mem, codegen, no);
            let noFalls: *Integer32 = 1;
            if third > 0 {
                if !emitStatements(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, mem[third + 2], loopTest, loopExit, loopMark, false) { noFalls = 0; }
            }
            (*codegen).bindingEnd = bindingBase;
            if noFalls > 0 { jump(&mem, codegen, end); }
            if yesFalls || noFalls > 0 { emitLabel(&mem, codegen, end); }
            else { falls = 0; }
        }
        if (kind == 264) {
            let test = freshId(codegen);
            let body = freshId(codegen);
            let end = freshId(codegen);
            jump(&mem, codegen, test);
            emitLabel(&mem, codegen, test);
            let predicate = emitExpression(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, first, 0);
            requireType(&mem, &expressionInfo, &tokens, first, 270);
            let trueFlag = (mem[first] == 1001) && (tokens[mem[first + 1]].kind == 267);
            if trueFlag { jump(&mem, codegen, body); }
            else { jumpIf(&mem, codegen, predicate, body, end); }
            emitLabel(&mem, codegen, body);
            let bindingBase = (*codegen).bindingEnd;
            let bodyMark: *Integer32 = 0;
            if (*codegen).growUsedFlag { bodyMark = emitGrowMark(&mem, codegen); }
            if emitStatements(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, mem[second + 2], test, end, bodyMark, false) { jump(&mem, codegen, test); }
            (*codegen).bindingEnd = bindingBase;
            if !trueFlag || hasBreak(&mem, &syntax, mem[second + 2]) { emitLabel(&mem, codegen, end); }
            else { falls = 0; }
        }
        node = mem[node + 5];
    }
    if falls > 0 { emitGrowRelease(&mem, codegen, scopeMark); }
    return falls > 0;
};

let emitEntry = function(mem: &Buffer,
        codegen: &*CodegenState,
        syntax: &Buffer<SyntaxNode>,
        tokens: &Buffer<Token>, base: Integer32, end: Integer32, mainFlag: Boolean): Integer32 {
    (*codegen).nextRegister = 0;
    (*codegen).bindingEnd = 1;
    (*codegen).slotBase = base;
    emitLabel(&mem, codegen, 0);
    (*codegen).functionMark = 0;
    if (*codegen).growUsedFlag { (*codegen).functionMark = emitGrowMark(&mem, codegen); }
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %slots = alloca i32, i32 ");
    emitNumber(&mem, codegen, end - base);
    emitByte(&mem, codegen, b'\n');
    let slot: *Integer32 = base;
    let top: *Integer32 = (*codegen).programHead;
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
            let capacity = bufferCapacity(&mem, &syntax, &tokens, slot);
            if mem[slot] == 1011 && mem[slot + 2] >= 100000 {
                let code = requireRecord(&mem, codegen, &tokens, mem[slot + 2] - 100000, slot);
                if mem[code] != 287 { reject(tokens[mem[slot + 1]].byteOffset, 6); }
                mem[slot + 4] = startInstruction(&mem, codegen);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"alloca i32, i32 ");
                emitNumber(&mem, codegen, mem[code + 3]);
                emitByte(&mem, codegen, b'\n');
            }
            if capacity > 0 {
                mem[slot + 4] = startInstruction(&mem, codegen);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"alloca i32, i32 ");
                let width = allocationWidth(&mem, allocationCode(&mem, codegen, &syntax, &tokens, slot));
                if capacity > 1048576 / width { reject(tokens[mem[slot + 1]].byteOffset, 5); }
                emitNumber(&mem, codegen, capacity * width + 1);
                emitByte(&mem, codegen, b'\n');
            }
        }
        slot = slot + 6;
    }
    return 0;
};

let emitFunction = function(mem: &Buffer,
        codegen: &*CodegenState,
        syntax: &Buffer<SyntaxNode>,
        expressionInfo: &Buffer<ExpressionInfo>,
        tokens: &Buffer<Token>,
        bindings: &Buffer<Binding>, node: Integer32, base: Integer32): Integer32 {
    (*codegen).visibleDeclaration = node;
    (*codegen).returnType = mem[node + 3];
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal i32 @f");
    emitNumber(&mem, codegen, node);
    emitByte(&mem, codegen, b'(');
    let parameter: *Integer32 = mem[node + 2];
    let index: *Integer32 = 0;
    while parameter > 0 {
        if index > 0 {
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ");
        }
        let code = mem[parameter + 2];
        if isBufferBorrow(code) {
            let shape = code + 2000000;
            if shape < 0 {
                mem[parameter + 2] = -2000000 - requireRecord(&mem, codegen, &tokens, 0 - shape, node);
            }
        } else {
            if code < 0 {
                mem[parameter + 2] = 0 - requireRecord(&mem, codegen, &tokens, 0 - code, node);
            }
        }
        if code >= 6000000 {
            if code >= 7000000 {
                mem[parameter + 2] = 5000000 + growItem(&mem, codegen, &tokens, code - 7000000, node);
            } else {
                mem[parameter + 2] = 4000000 + growItem(&mem, codegen, &tokens, code - 6000000, node);
            }
        } else {
            if code >= 3000000 {
                mem[parameter + 2] = requireRecord(&mem, codegen, &tokens, code - 3000000, node);
            } else {
                if code >= 2000000 {
                    let typeName = code - 2000000;
                    let recordNode = requireRecord(&mem, codegen, &tokens, typeName, node);
                    if mem[recordNode] != 287 { reject(tokens[typeName].byteOffset, 6); }
                    mem[parameter + 2] = 1000000 + recordNode;
                }
            }
        }
        emitValueType(&mem, codegen, mem[parameter + 2]);
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"%a");
        emitNumber(&mem, codegen, index);
        index = index + 1;
        parameter = mem[parameter + 5];
    }
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b") {\n");
    emitEntry(&mem, codegen, &syntax, &tokens, base, node + 6, false);
    parameter = mem[node + 2];
    index = 0;
    while parameter > 0 {
        let token = mem[parameter + 1];
        if findBinding(&mem, codegen, &tokens, &bindings, token) > 0 { reject(tokens[token].byteOffset, 6); }
        let code = mem[parameter + 2];
        let address: *Integer32 = 0;
        if isBuffer(code) || isBorrow(code) {
            address = startInstruction(&mem, codegen);
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"getelementptr i32, ptr %a");
            emitNumber(&mem, codegen, index);
            (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", i32 0\n");
        } else {
            if isAggregate(code) {
                address = startInstruction(&mem, codegen);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"freeze ");
                emitValueType(&mem, codegen, code);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"%a");
                emitNumber(&mem, codegen, index);
                emitByte(&mem, codegen, b'\n');
            } else {
                address = emitSlot(&mem, codegen, parameter);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  store i32 %a");
                emitNumber(&mem, codegen, index);
                (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b", ptr ");
                emitRegister(&mem, codegen, address);
                emitByte(&mem, codegen, b'\n');
            }
        }
        let localCode: *Integer32 = code;
        if isBufferBorrow(code) { localCode = code + 2000000; }
        if isGrowBorrow(code) { localCode = code - 1000000; }
        bind(&mem, codegen, &tokens, &bindings, token, localCode, address, false);
        index = index + 1;
        parameter = mem[parameter + 5];
    }
    let body = mem[node + 4];
    if emitStatements(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, mem[body + 2], 0, 0, 0, false) { reject(tokens[mem[node + 1]].byteOffset, 8); }
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"}\n");
    return 0;
};

let emitRuntime = function(mem: &Buffer,
        codegen: &*CodegenState): Integer32 {
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"%sch.Grow = type { ptr, ptr, i32, i32, i32 }\n@sch.grow.owners = internal global ptr null\ndeclare ptr @malloc(i64)\ndeclare ptr @realloc(ptr, i64)\ndeclare void @free(ptr)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal ptr @sch.grow.mark() {\n  %head = load ptr, ptr @sch.grow.owners\n  ret ptr %head\n}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal void @sch.grow.release(ptr %mark) {\n  br label %loop\nloop:\n  %head = load ptr, ptr @sch.grow.owners\n  %done = icmp eq ptr %head, %mark\n  br i1 %done, label %exit, label %pop\npop:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %next = load ptr, ptr %head\n  %data.slot = getelementptr %sch.Grow, ptr %head, i32 0, i32 1\n  %data = load ptr, ptr %data.slot\n  store ptr %next, ptr @sch.grow.owners\n  call void @free(ptr %data)\n  call void @free(ptr %head)\n  br label %loop\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"exit:\n  ret void\n}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal ptr @sch.grow.new(i32 %width) {\n  %size = ptrtoint ptr getelementptr (%sch.Grow, ptr null, i32 1) to i64\n  %owner = call ptr @malloc(i64 %size)\n  %ok = icmp ne ptr %owner, null\n  br i1 %ok, label %initialize, label %failure\ninitialize:\n  store %sch.Grow zeroinitializer, ptr %owner\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %head = load ptr, ptr @sch.grow.owners\n  store ptr %head, ptr %owner\n  store ptr %owner, ptr @sch.grow.owners\n  %width.slot = getelementptr %sch.Grow, ptr %owner, i32 0, i32 4\n  store i32 %width, ptr %width.slot\n  ret ptr %owner\nfailure:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  call void @exit(i32 1)\n  unreachable\n}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal i32 @sch.grow.length(ptr %owner) {\n  %slot = getelementptr %sch.Grow, ptr %owner, i32 0, i32 2\n  %length = load i32, ptr %slot\n  ret i32 %length\n}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal ptr @sch.grow.address(ptr %owner, i32 %index) {\n  %length = call i32 @sch.grow.length(ptr %owner)\n  %valid = icmp ult i32 %index, %length\n  br i1 %valid, label %access, label %failure\naccess:\n  %width.slot = getelementptr %sch.Grow, ptr %owner, i32 0, i32 4\n  %width = load i32, ptr %width.slot\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %width64 = zext i32 %width to i64\n  %index64 = zext i32 %index to i64\n  %flat = mul i64 %width64, %index64\n  %data.slot = getelementptr %sch.Grow, ptr %owner, i32 0, i32 1\n  %data = load ptr, ptr %data.slot\n  %address = getelementptr inbounds i32, ptr %data, i64 %flat\n  ret ptr %address\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"failure:\n  call void @exit(i32 1)\n  unreachable\n}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal ptr @sch.grow.extend(ptr %owner, i32 %count) {\n  %length.slot = getelementptr %sch.Grow, ptr %owner, i32 0, i32 2\n  %length = load i32, ptr %length.slot\n  %space = sub i32 2147483647, %length\n  %valid = icmp ule i32 %count, %space\n  br i1 %valid, label %check, label %failure\ncheck:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %needed = add i32 %length, %count\n  %capacity.slot = getelementptr %sch.Grow, ptr %owner, i32 0, i32 3\n  %capacity = load i32, ptr %capacity.slot\n  %width.slot = getelementptr %sch.Grow, ptr %owner, i32 0, i32 4\n  %width = load i32, ptr %width.slot\n  %width64 = zext i32 %width to i64\n  %data.slot = getelementptr %sch.Grow, ptr %owner, i32 0, i32 1\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %old = load ptr, ptr %data.slot\n  %fits = icmp ule i32 %needed, %capacity\n  br i1 %fits, label %finish, label %grow\ngrow:\n  %cap64 = zext i32 %capacity to i64\n  %double = mul i64 %cap64, 2\n  %large = icmp ugt i64 %double, 2147483647\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %clamped = select i1 %large, i64 2147483647, i64 %double\n  %minimum = icmp ult i64 %clamped, 8\n  %base = select i1 %minimum, i64 8, i64 %clamped\n  %req64 = zext i32 %needed to i64\n  %small = icmp ult i64 %base, %req64\n  %newcap = select i1 %small, i64 %req64, i64 %base\n  %cells = mul i64 %newcap, %width64\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %bytes = mul i64 %cells, 4\n  %new = call ptr @realloc(ptr %old, i64 %bytes)\n  %ok = icmp ne ptr %new, null\n  br i1 %ok, label %publish, label %failure\npublish:\n  %cap32 = trunc i64 %newcap to i32\n  store i32 %cap32, ptr %capacity.slot\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  store ptr %new, ptr %data.slot\n  br label %finish\nfinish:\n  %data = phi ptr [ %old, %check ], [ %new, %publish ]\n  store i32 %needed, ptr %length.slot\n  %length64 = zext i32 %length to i64\n  %offset = mul i64 %length64, %width64\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %address = getelementptr i32, ptr %data, i64 %offset\n  ret ptr %address\nfailure:\n  call void @exit(i32 1)\n  unreachable\n}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal ptr @sch.grow.copy(ptr %original) {\n  %width.slot = getelementptr %sch.Grow, ptr %original, i32 0, i32 4\n  %width = load i32, ptr %width.slot\n  %copy = call ptr @sch.grow.new(i32 %width)\n  %length = call i32 @sch.grow.length(ptr %original)\n  %empty = icmp eq i32 %length, 0\n  br i1 %empty, label %done, label %copy.data\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"copy.data:\n  %dest = call ptr @sch.grow.extend(ptr %copy, i32 %length)\n  %source = call ptr @sch.grow.address(ptr %original, i32 0)\n  %length64 = zext i32 %length to i64\n  %width64 = zext i32 %width to i64\n  %cells = mul i64 %length64, %width64\n  %bytes = mul i64 %cells, 4\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  call void @llvm.memcpy.p0.p0.i64(ptr %dest, ptr %source, i64 %bytes, i1 false)\n  br label %done\ndone:\n  ret ptr %copy\n}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"declare ptr @llvm.stacksave.p0()\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"declare void @llvm.stackrestore.p0(ptr)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"declare void @llvm.memcpy.p0.p0.i64(ptr, ptr, i64, i1)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal ptr @sch.record.address(ptr %base, i32 %row, i32 %width) {\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"entry:\n  %size = load i32, ptr %base\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %valid = icmp ult i32 %row, %size\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  br i1 %valid, label %access, label %failure\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"access:\n  %flat = mul i32 %row, %width\n  %offset = add i32 %flat, 1\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %address = getelementptr inbounds i32, ptr %base, i32 %offset\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ret ptr %address\nfailure:\n  call void @exit(i32 1)\n  unreachable\n}\n");

    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal i32 @sch.int.divide(i32 %left, i32 %right, i1 %remainder) {\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"entry:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %zero = icmp eq i32 %right, 0\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  br i1 %zero, label %failure, label %calculate\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"failure:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  call void @exit(i32 1)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  unreachable\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"calculate:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %lhs = sext i32 %left to i64\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %rhs = sext i32 %right to i64\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %quotient = sdiv i64 %lhs, %rhs\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %rest = srem i64 %lhs, %rhs\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %result = select i1 %remainder, i64 %rest, i64 %quotient\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %value = trunc i64 %result to i32\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ret i32 %value\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal ptr @sch.buffer.range(ptr %base, i32 %index, i32 %length) {\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"entry:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %size = load i32, ptr %base\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %start_ok = icmp ule i32 %index, %size\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %available = sub i32 %size, %index\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %length_ok = icmp ule i32 %length, %available\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %valid = and i1 %start_ok, %length_ok\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  br i1 %valid, label %access, label %failure\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"access:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %offset = add i32 %index, 1\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %address = getelementptr inbounds i32, ptr %base, i32 %offset\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ret ptr %address\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"failure:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  call void @exit(i32 1)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  unreachable\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"declare void @exit(i32) noreturn\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"declare void @llvm.memset.p0.i64(ptr, i8, i64, i1)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal ptr @sch.buffer.address(ptr %base, i32 %index) {\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"entry:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %size = load i32, ptr %base\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %valid = icmp ult i32 %index, %size\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  br i1 %valid, label %success, label %failure\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"success:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %offset = add i32 %index, 1\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %address = getelementptr inbounds i32, ptr %base, i32 %offset\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ret ptr %address\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"failure:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  call void @exit(i32 1)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  unreachable\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal void @sch.buffer.initialize(ptr %base, i32 %size) {\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"entry:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  store i32 %size, ptr %base\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %data = getelementptr inbounds i32, ptr %base, i32 1\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %bytes = mul i32 %size, 4\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %length = zext i32 %bytes to i64\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  call void @llvm.memset.p0.i64(ptr %data, i8 0, i64 %length, i1 false)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ret void\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"declare i64 @read(i32, ptr, i64)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"declare i64 @write(i32, ptr, i64)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"declare i32 @fflush(ptr)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal i32 @sch.io.readByte() {\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"entry:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %storage = alloca i8\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %count = call i64 @read(i32 0, ptr %storage, i64 1)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %read = icmp eq i64 %count, 1\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  br i1 %read, label %success, label %no_byte\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"success:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %byte = load i8, ptr %storage\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %value = zext i8 %byte to i32\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ret i32 %value\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"no_byte:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %eof = icmp eq i64 %count, 0\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %status = select i1 %eof, i32 -1, i32 -2\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ret i32 %status\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal i32 @sch.io.write(i32 %fd, i32 %value) {\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"entry:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %valid = icmp ult i32 %value, 256\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  br i1 %valid, label %flush, label %failure\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"flush:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %flushed = call i32 @fflush(ptr null)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %ready = icmp eq i32 %flushed, 0\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  br i1 %ready, label %output, label %failure\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"output:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %storage = alloca i8\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %byte = trunc i32 %value to i8\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  store i8 %byte, ptr %storage\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %count = call i64 @write(i32 %fd, ptr %storage, i64 1)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %written = icmp eq i64 %count, 1\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %status = select i1 %written, i32 0, i32 -2\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ret i32 %status\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"failure:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ret i32 -2\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal i32 @sch.io.writeByte(i32 %value) {\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"entry:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %status = call i32 @sch.io.write(i32 1, i32 %value)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ret i32 %status\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"}\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define internal i32 @sch.io.writeErrorByte(i32 %value) {\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"entry:\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  %status = call i32 @sch.io.write(i32 2, i32 %value)\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ret i32 %status\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"}\n");
    return 0;
};

let emitProgram = function(mem: &Buffer,
        codegen: &*CodegenState,
        syntax: &Buffer<SyntaxNode>,
        expressionInfo: &Buffer<ExpressionInfo>,
        tokens: &Buffer<Token>,
        bindings: &Buffer<Binding>, head: Integer32, nodeEnd: Integer32): Integer32 {
    (*codegen).outputEnd = 450000;
    (*codegen).programHead = head;
    let cursor: *Integer32 = 262144;
    while cursor < nodeEnd {
        if mem[cursor] == 1004 && tokens[mem[cursor + 1]].kind == 290 {
            (*codegen).growUsedFlag = true;
            break;
        }
        cursor = cursor + 6;
    }
    emitRuntime(&mem, codegen);
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"@.fmt = private constant [4 x i8] c\"%d\\0A\\00\"\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"@.true = private constant [5 x i8] c\"true\\00\"\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"@.false = private constant [6 x i8] c\"false\\00\"\n");
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"declare i32 @printf(ptr, ...)\ndeclare i32 @puts(ptr)\n");
    let node: *Integer32 = head;
    let base: *Integer32 = 262144;
    while node > 0 {
        if mem[node] == 287 {
            let name = mem[node + 1];
            if findRecord(&mem, codegen, &tokens, name, node) > 0 { reject(tokens[name].byteOffset, 6); }
            let field: *Integer32 = mem[node + 2];
            while field > 0 {
                if findField(&mem, &tokens, node, mem[field + 1]) != field { reject(tokens[mem[field + 1]].byteOffset, 6); }
                field = mem[field + 5];
            }
        }
        if mem[node] == 1022 {
            let name = mem[node + 1];
            if findRecord(&mem, codegen, &tokens, name, node) > 0 { reject(tokens[name].byteOffset, 6); }
            let member: *Integer32 = mem[node + 2];
            let width: *Integer32 = 0;
            let count: *Integer32 = 0;
            while member > 0 {
                let memberToken = mem[member + 1];
                let code = requireRecord(&mem, codegen, &tokens, memberToken, node);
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
        if (mem[node] == 260) { emitFunction(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, node, base); }
        base = node + 6;
        node = mem[node + 5];
    }
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"define i32 @main() {\n");
    emitEntry(&mem, codegen, &syntax, &tokens, 262144, nodeEnd, true);
    (*codegen).returnType = 0;
    if emitStatements(&mem, codegen, &syntax, &expressionInfo, &tokens, &bindings, head, 0, 0, 0, true) {
        (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"  ret i32 0\n");
    }
    (*codegen).outputEnd = copyBytes(&mem, (*codegen).outputEnd, b"}\n");
    return 0;
};

let flushOutput = function(mem: &Buffer,
        codegen: &*CodegenState): Integer32 {
    let slot: *Integer32 = 450000;
    while slot < (*codegen).outputEnd {
        if writeByte(mem[slot]) < 0 { fail(); }
        slot = slot + 1;
    }
    return 0;
};

let arena = buffer(1048576);
let parserState: *ParserState = ParserState { tokenIndex: 1, nodeEnd: 262144 };
let codegenState: *CodegenState = CodegenState {
    outputEnd: 450000, nextRegister: 0, currentBlock: 0, bindingEnd: 1,
    programHead: 0, visibleDeclaration: 0, returnType: 0, slotBase: 262144,
    growUsedFlag: false, functionMark: 0,
};
let tokens = buffer<Token>(43681);
let bindings = buffer<Binding>(8193);
let syntax = buffer<SyntaxNode>(31310, EmptyNode { reserved: 0 });
let expressionInfo = buffer<ExpressionInfo>(31310);
loadSource(&arena);
tokenize(&arena, &tokens);
let program = parseSource(&arena, &parserState, &syntax, &tokens);
emitProgram(&arena, &codegenState, &syntax, &expressionInfo, &tokens, &bindings, program, parserState.nodeEnd);
flushOutput(&arena, &codegenState);
