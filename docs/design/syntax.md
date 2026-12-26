# 구문과 제어 흐름

발화 번호는 [원문 검토 기록](source-review.md)을 참조한다.

## 확정

- 변수 선언의 `let`과 `hold`는 [변수 선언과 초기화](memory.md#변수-선언과-초기화)를 따른다. 함수와 타입 선언에는 `let`을 사용한다. 타입 주석은 이름 뒤에 `:`로 적는다. 함수는 일급 값이며 `function` 표기와 뒤쪽 반환 주석을 쓴다. 여러 결과는 튜플로 반환한다. `print`는 `Stringifiable`을 받는다 (§10–12, §83–86).
- 조건은 `Boolean`을 요구한다. `if`의 조건과 `for`의 반복 절은 바깥 괄호를 요구하지 않는다. 모호한 `if` 조건은 [경계 명시 규칙](#조건식과-참-분기식의-경계)을 따른다. `for`는 컬렉션이나 반복자를 순회하는 구문이다. 내장 `&&`는 왼쪽이 거짓일 때 오른쪽을 평가하지 않는다. 사용자 정의 지연 평가에는 기존 함수 등의 기능을 사용한다 (§10, §78–79, §87).
- `scope`는 한 번 실행돼 값을 내는 블록이다. `yield`는 가장 가까운 값을 반환하는 스코프를 종료하고, `return`은 함수를 종료한다. 사용자 정의 스코프 정책을 만들자는 §11의 방향은 §15에서 철회됐다. §132의 `pure scope`는 과거 구상 예제다 (§10, §15, §132).
- `match`는 순서대로 분기를 검사하며 모든 경우를 처리해야 한다. 값으로 매치하거나 `getType`을 매치해 타입을 분기할 수 있다. `match`는 값을 반환하는 스코프이고 가능한 결과 타입은 원문 순서대로 합집합을 만든다 (§149–152). §17에서 논의한 흐름 기반 타입 좁히기는 현재 값만으로 선언 타입을 좁히는 `is` 검사로 구현하지 않는다. [타입 단언과 명시적 축소](types.md#타입-단언과-명시적-축소)

```text
let calculate = function(a: Integer): Integer {
    let b = scope {
        if a > 100 {
            yield 100;
        };
        yield a * 2;
    };
    return b + 1;
};
```

```text
let movedTo = match direction {
    "north" then move(0, 1),
    "south" then move(0, -1),
    "east" then move(1, 0),
    "west" then move(-1, 0),
};
```

`direction`이 네 문자열의 합집합이면 이 예제는 각 경우를 포함한다.

### `getType`으로 타입 분기

타입 분기에서는 `match getType(식) { … }`으로 검사할 타입 값을 얻는다. 합집합 값의 실제 구성 타입과 일치하는 분기를 실행한다. 블록 분기는 `타입 { … },`로 적고, 분기 안에서는 검사한 변수의 해당 구성 타입 필드를 직접 읽는다. 분기 내부의 문장과 독립적으로 사용한 `match` 식은 세미콜론으로 끝낸다. 변수의 타입 주석에는 콜론을 쓴다. 승인 근거는 [후속 사용자 결정](source-review.md#gettype-타입-분기)이다.

```text
hold result: *Result;
match getType(result = lookup(true)) {
    Empty { print(result.reserved); },
    Number { print(result.value); },
};
```

`lookup`이 [Core 0.15 예제](../../examples/core0_15.schepf)와 같은 값과 합집합 타입 `Result`를 제공한다면, 대입이 `Number` 값을 저장하고 돌려주므로 `42`를 출력한다.

결과를 분기에서만 쓸 때는 `match getType(let result = 식)`으로 불변 지역 변수를 선언할 수 있다. 초기식은 한 번 평가하고 `result`는 해당 `match`의 분기 안에서만 보인다.

```text
let value: Integer32 = match getType(let result = lookup(false)) {
    Empty { yield result.reserved; },
    Number { yield result.value; },
};
print(value);
```

이 예는 같은 `lookup`을 사용해 `0`을 출력한다. `yield 식;`는 가장 가까운 값을 반환하는 스코프를 종료한다. 변수의 초기식으로 쓰는 Core 0.15 `match`에서는 뒤 코드에 도달하는 모든 경로에 `yield`가 필요하다. 함수에서 `return`하는 경로는 함수 호출 자체를 끝낸다. `};`의 세미콜론은 바깥 변수 선언을 끝낸다.

#### 미해결 문제

- 검사 이후 변수에 재대입하거나 별칭으로 변경할 때 구성 타입 필드 접근을 어디까지 허용할지 확인이 필요하다.

## 값을 내는 스코프의 세미콜론

**확정 (Core 0.25.2).** 문장은 표현식을 평가하고 그 결과를 버리는 단위다. 세미콜론은
표현식의 결과를 버리고 문장을 끝낸다. 평가 중에 일어난 바인딩, 대입, 입출력과 제어
이동은 유지된다. 중괄호는 스코프의 경계다.

```ebnf
Statement = Expression ";" ;
Block     = "{" { Statement } "}" ;
```

이 규칙은 `let`, 호출, 대입, `if`, `while`, `for`, `match`, `scope`와
제어 이동을 포함한 모든 문장에 적용한다. 표현식의 구성 요소인 초기식, 인수, 분기식
사이에는 문장 종결자를 넣지 않는다. 분기 블록 안의 문장과 전체 `if` 문장은 각각
세미콜론으로 끝낸다. `else if` 연쇄는 전체 표현식을 한 번 종결한다.

초기식이 있는 값 선언 `let` 자체의 결과는 선언된 타입의 초기화 값이다. 제어 흐름
표현식이 정상 종료하며 별도 결과를 제공하지 않으면 기존 `Null` 타입의 `null`을
낸다. [Core 0.25.2 사용자 결정](source-review.md#core-0252-문장-종결)

```schepfung
let ready = true;
if ready {
    print(1);
} else {
    print(0);
};
let value = (let initial = if ready then 2 else 3);
print(value);
```

이 Core 1 예제는 `12`를 출력한다. 바깥 `if`의 닫는 중괄호 뒤에서 세미콜론을
빼면 컴파일 오류다.

## 값을 내는 조건문과 반복문

### 이름 있는 값 스코프

`scope`의 결과 타입은 그 스코프를 종료할 수 있는 `yield`가 제공하는 값의 타입을 소스 순서대로 합집합으로 묶는다. 스코프가 끝까지 실행될 수 있을 때만 정상 종료 경로의 `Null`을 포함한다. `yield 값 to 이름;`의 값 타입은 대상 스코프의 결과 타입에 들어간다. [확정 근거](source-review.md#핸들러의-내부-연산과-scope의-결과-타입)

도달 불가능하다고 확정되는 `yield`는 결과 타입에 포함하지 않는다. 조건의 결과가 상수 값, 리터럴 비교, 또는 `compile` 평가로 확정되면 선택될 수 없는 분기의 `yield`는 도달 불가능하다. 예를 들어 `scope { if 1 > 2 { yield "never"; }; yield 0; }`의 결과 타입에는 `yield 0;`의 값 타입만 들어간다. [확정 근거](source-review.md#도달-불가능한-yield)

가능한 값의 범위는 선언 타입과 구별한다. 변수에 다시 대입하면 이전 범위를 버리고 새 값의 가능한 범위로 갱신한다. 별칭을 통해 그 값을 바꿀 수 있는 호출 뒤에는 해당 값의 기존 범위 정보를 버린다. `if`와 `else`의 제어 흐름이 합류하면 합류 지점에 도달하는 각 경로의 가능한 값 범위를 합집합으로 합친다. [확정 근거](source-review.md#가능한-값-범위의-갱신)

직접 비교 단언 `assert list.length > 0 handle quit;`을 통과한 경로에서는 길이가 양수라는 사실을 이후 호출의 계약 검사에 쓸 수 있다. 단언부터 호출까지 대입이나 별칭이 그 사실을 무효화할 수 없어야 한다. 실패 핸들러가 호출에 도달할 수 있으면 그 경로에서도 조건을 따로 증명해야 한다. 더 일반적인 조건식의 분석 범위와 별칭 변경의 판정 방식은 미정이다. [일괄 승인 근거](source-review.md#core-1-일괄-검토-결과) · [타입 단언과 명시적 축소](types.md#타입-단언과-명시적-축소)

예를 들어 `readyFlag`가 `Boolean`이고 `value`가 `Integer`일 때, `scope { if readyFlag { yield value; }; }`는 조건이 참이면 `value`, 거짓이면 `null`을 내므로 결과 타입은 `Integer | Null`이다.

값 스코프는 `scope { ... }`처럼 익명으로 쓰거나 `scope name { ... }`처럼 이름을 붙일 수 있다. [근거](source-review.md#값-스코프의-이름과-yield-대상)

`yield 값 to 이름;`은 같은 함수 안에서 해당 이름을 가진 가장 가까운 바깥 `scope`를 종료하고 그 값을 전달한다. 같은 이름이 중첩되면 안쪽의 일치하는 스코프를 선택한다. 함수 경계를 넘어 대상을 찾을 수 없다. 아래 예제에서 `readyFlag`는 `Boolean`이고 `errorable`은 `Number ! Error`다. [확정 근거](source-review.md#값-스코프의-이름과-yield-대상)

```text
let outer = scope recovery {
    let result = scope {
        if readyFlag {
            yield errorable to recovery;
        };
        yield 1;
    };
    yield result;
};
```

조건이 참이면 `recovery`가 종료되고 `outer`에 `errorable`의 결과가 전달된다. 조건이 거짓이면 안쪽 스코프의 `yield 1;`이 `result`를 초기화하고, 바깥 스코프는 `1`을 반환한다.

### 값을 내는 반복문

`while`과 `for`는 `break 식;`으로 가장 가까운 반복을 종료하고 그 식의 값을 반복문의 결과로 제공할 수 있다 (명세 검토 대화).

```text
let firstLarge = for number in [3, 7, 12, 15] {
    if number > 10 {
        break number;
    };
};  // 12
```

반복이 `break`에 도달하지 않고 정상 종료하면 결과는 `null`이다. 첫 조건이 거짓인 `while`이나, 위 예에서 원소를 `[3, 7]`로 바꿔 끝까지 순회한 `for`가 그 경우다. [확정 근거](source-review.md#else-생략과-반복문의-정상-종료)

해당 반복을 종료하는 여러 `break 식;`의 결과 타입은 `match`와 같이 소스 순서대로 합집합을 만든다. `break` 없이 정상 종료할 수 있을 때만 이 종료 경로의 타입 `Null`을 포함한다. [확정 근거](source-review.md#반복문의-결과-타입과-if에서의-호출)

### `if` 표현식

`if 조건식 then 참분기식 else 거짓분기식`은 하나의 표현식이다. 조건식은 `Boolean`이어야 하며, 선택한 분기식만 평가해 그 값을 결과로 돌려준다. 각 분기식 자리에 `scope` 표현식을 쓸 수 있다. 세미콜론은 [표현식을 담는 문장의 종결 규칙](#값을-내는-스코프의-세미콜론)을 따른다. [근거](source-review.md#if-표현식과-분기-표기)

```text
let readyFlag: Boolean = true;
let shortLabel = if readyFlag then "ready" else "waiting";  // "ready"
let label = if readyFlag then scope {
    yield "ready";
} else scope {
    yield "waiting";
};  // "ready"
```

값을 내는 `if`에서도 `else`를 생략할 수 있다. 조건이 거짓이면 결과는 `null`이다. 예를 들어 `readyFlag`가 거짓이면 `let label = if readyFlag then "ready";`에서 `label`에 `null`이 저장된다. [확정 근거](source-review.md#else-생략과-반복문의-정상-종료)

`if`의 결과 타입은 `match`와 같이 각 분기가 식의 결과로 내는 타입을 소스 순서대로 합집합으로 만든다. `else`를 생략하면 거짓 분기의 타입으로 `Null`을 포함한다. 예를 들어 `a`의 타입이 `Integer`이고 `b`의 타입이 `Boolean`이면 `if readyFlag then a else b`의 결과 타입은 `Integer | Boolean`이고, `if readyFlag then a`의 결과 타입은 `Integer | Null`이다. [확정 근거](source-review.md#if의-결과-타입)

함수 호출은 `if`의 조건식과 분기식을 구분하기 전에 결합한다. `if f(x)(y) else 0`의 조건식 자리는 `f(x)(y)`이고 참 분기식이 빠져 있으므로 컴파일 오류다. 또한 `f(x)`의 타입이 `Boolean`이면 그 결과를 `(y)`로 호출할 수 없다. [확정 근거](source-review.md#반복문의-결과-타입과-if에서의-호출)

`else if`는 거짓 분기식 자리에 다시 `if` 표현식을 놓은 형태다. 앞 조건이 거짓일 때만 다음 조건을 평가한다.

```text
let readyFlag: Boolean = false;
let queuedFlag: Boolean = true;
let label = if readyFlag then "ready" else if queuedFlag then "queued" else "waiting";  // "queued"
```

#### 분기 블록과 `yield`의 대상

`if`의 일반 분기 블록 `{ ... }`이 끝까지 실행되면 분기의 결과는 `null`이다. 예를 들어 `readyFlag`가 참이면 `let result = if readyFlag { print("ready"); } else 1;`은 `ready`를 출력한 뒤 `result`에 `null`을 저장한다. 이 식의 분기 결과 타입은 순서대로 `Null`과 거짓 분기식의 타입이다. [확정 근거](source-review.md#일반-if-분기-블록의-정상-종료)

일반 분기 블록의 `yield`는 가장 가까운 바깥 값 스코프를 종료한다. 분기식으로 `scope { ... }`를 쓰면 명시한 `scope`가 그 안의 `yield`를 받고, 그 값이 분기식의 결과가 된다. `scope`가 `yield` 없이 끝까지 실행되면 결과는 `null`이다. [후속 사용자 수정](source-review.md#if-표현식과-분기-표기)

블록 끝의 식 문장 `value;`는 값을 평가한 뒤 버린다. 선택된 분기가 `{ value; }` 또는 `scope { value; }`이고 끝까지 실행되면 결과는 `null`이다. `value`를 분기의 결과로 쓰려면 분기식에 그대로 `value`를 쓰거나 `scope { yield value; }`로 명시한다. [확정 근거](source-review.md#조건과-분기의-경계-및-블록의-마지막-식)

```text
let condition: Boolean = false;
let a = scope {
    let b = if condition {
        yield 1;
    } else {
        yield 2;
    };
    print("b = ${b}");
};
print("a = ${a}");  // a = 2
```

거짓 분기의 `yield 2;`가 바깥 `scope`를 끝내므로 `b`의 초기화와 출력에 도달하지 않는다.

```text
let condition: Boolean = false;
let a = scope {
    let b = if condition {
        yield 1;
    } else scope {
        yield 2;
    };
    print("b = ${b}");  // b = 2
};
print("a = ${a}");  // a = null
```

이 예에서 `yield 2;`는 거짓 분기의 `scope`를 끝낸다. `b`에 `2`를 저장하고 출력한 뒤 바깥 `scope`가 끝까지 실행되므로 `a`는 `null`이다.

#### 중첩된 `if`에서 `else`의 소속

중첩된 `if`에서 하나의 `else`가 둘 이상의 `if`에 붙을 수 있으면 중괄호로 분기의 경계를 명시해야 한다. `if a then if b then 1 else 2`는 경계가 모호하므로 컴파일 오류다. `else`의 소속이 명확한 짧은 분기에는 중괄호를 요구하지 않는다. [확정 근거](source-review.md#모호한-else의-분기-경계)

`a`가 참이고 `b`가 거짓이면 다음 첫 식은 `2`, 둘째 식은 `null`을 낸다. 두 예제는 바깥 참 분기에 `scope`를 사용해 안쪽 `if`의 값을 그 분기의 결과로 전달한다.

```text
let innerElse = if a then scope {
    yield if b then 1 else 2;
};

let outerElse = if a then scope {
    yield if b then 1;
} else 2;
```

#### 조건식과 참 분기식의 경계

Core 1부터 `if`의 조건 뒤와 `match`의 분기 값 또는 타입 뒤에서
본문이 `{`로 시작하지 않으면 `then`을 쓴다. 중괄호 블록 앞에서는
`then`을 써도 된다. `if x < y then -1 - 2 else 0`에서 참 분기의
값은 -3이다. `scope { … }`는 `scope`로 시작하는 분기식이므로 앞에
`then`을 쓴다. [결정 근거](source-review.md#core-1-출력과-제어-흐름-및-연산자)

### 반복문 본문과 빈 본문

Core 1의 `while`과 `for`에서 본문이 `{`로 시작하지 않으면 `do`를
쓴다. 중괄호 블록 앞에서는 `do`를 써도 된다. `for 원소 in 순회식`은
원소를 바인딩하고, `for 순회식`은 원소를 바인딩하지 않고 끝까지 순회한다.
두 형태 모두 [`Iterable<T>` 또는 `Enumeratable<T>` 순회 계약](collections-and-generics.md#반복자의-순회-종료)을
따른다.

본문을 통째로 생략하는 `if 조건;`, `while 조건;`, `for 순회식;`에서는
조건 평가와 순회가 그대로 일어난다. `if`는 조건을 한 번 평가하고,
`while`은 조건이 참인 동안 반복하며, `for`는 종료될 때까지 원소를
소비한다. 이 형태에서는 구분자 없이 세미콜론으로 문장을 끝낸다.

```schepfung
for i in inclusiveRange(1, 3) {
    for rangeTo(i) do print("*");
    printLine();
};
```

별을 한 개, 두 개, 세 개씩 출력하고 각 줄을 개행한다.
[범위 반복자](collections-and-generics.md#범위-반복자) ·
[결정 근거](source-review.md#core-1-출력과-제어-흐름-및-연산자)

## 이름 컨벤션

명사구는 명사 단독 또는 형용사가 앞에서 수식하는 명사를 뜻한다. 동사구는 첫 단어가 동사인 이름을 뜻한다 (명세 검토 대화).

이 절의 이름 컨벤션은 표준 스타일 가이드다. 식별자 문법을 만족하는 이름은 컨벤션을 따르지 않더라도 컴파일할 수 있으며, 린터에 스타일 진단을 의무화하지 않는다 (명세 검토 대화).

| 대상 | 표기와 이름의 형태 | 예 |
| --- | --- | --- |
| 클래스, 타입, 인터페이스 | PascalCase 명사구 | `HttpServer`, `PositiveInteger`, `AccessPolicy` |
| 컴파일 시점 상수 | UPPER_SNAKE_CASE 명사구 | `MAX_NESTING_DEPTH`, `TOKEN_IDENTIFIER` |
| 변수, 매개변수, 필드 | camelCase 명사구 | `requestCount`, `port`, `defaultTimeout` |
| 함수, 메서드 | camelCase 동사구 | `createServer`, `readConfig` |
| 상태나 조건을 판정하는 호출 가능 값 | `is`로 시작하는 camelCase | `isReady`, `isEmpty` |
| 모듈, 파일, 디렉터리 | snake_case 명사구 | `http_server`, `access_policy.sch`, `network_tools/` |
| 제네릭 타입 매개변수 | 일반적으로 한 글자 대문자 | `T`, `U`, `V`, `W`, `X`, `Y`, `Z`, `A`, `B`, `C` |

`get`과 `set` 접두사는 각각 getter와 setter에만 사용한다. `Map<K, V>`처럼 정해진 역할에는 그 역할을 나타내는 한 글자 대문자를 사용한다. 역할을 한 글자로 구분하기 어렵다면 `Element`나 `Output`처럼 PascalCase 이름을 사용할 수 있다.

`is` 접두사는 상태나 조건을 판정하는 호출에만 사용한다. 작업을 수행한 결과를 `Boolean`으로 반환하는 함수나 메서드는 `processNextRequest()`처럼 작업을 나타내는 camelCase 동사구로 이름을 짓는다 (명세 검토 대화).

불리언 변수·매개변수·필드에는 명사구 규칙을 적용하며, `readyFlag`처럼 `Flag`로 끝나는 이름을 권장한다. 불리언 필드의 getter는 상태를 판정하므로 `isReady()`처럼 이름을 짓는다. setter에는 `setReady(...)`와 `setReadyFlag(...)`를 모두 사용할 수 있으며, 필드 이름을 드러내는 `setReadyFlag(...)`를 권장한다 (명세 검토 대화).

```text
let readyFlag: *Boolean = false;

let isReady = function(): Boolean {
    return readyFlag;
};

let setReadyFlag = function(newReadyFlag: Boolean) {
    readyFlag = newReadyFlag;
};
```

부수 효과가 있는 getter·setter의 접두사는 미정이다.

## 연산자

중위 덧셈과 뺄셈은 시프트 `<<`, `>>`, `>>>`보다 강하게
결합한다. 예를 들어 `1u8 << 2u8 + 1u8`은
`1u8 << (2u8 + 1u8)`로 묶이며 결과는 `8u8`이다.
[확정 근거](source-review.md#덧셈과-시프트의-우선순위)
[C 표준의 시프트 문법](https://www.open-std.org/JTC1/SC22/wg14/www/docs/n3088.pdf#page=103)

정수의 접두 `~`는 [비트 반전](types.md#정수의-비트-반전)을 수행한다.

[`==`, `===`와 타입 값의 동등성 규칙](types.md#값과-타입의-동등성)은 자료형
문서에서 다룬다.

Core 1부터 `A !is B`는 `!(A is B)`와 같다. `is` 검사의 결과를 한 번 구한 뒤 논리 부정한다. 이전 표기 `isnot`은 제거한다.

`a ?? fallback`은 `a`의 값을 한 번 구해 `Null`이 아닌 값을 그대로 돌려준다. 값이 `Null`이면 `fallback`을 평가해 그 결과를 돌려준다. 예를 들어 `a`가 `Integer32 | Null`이고 대체값이 `42i32`라면 결과는 `Integer32`이며, `a`가 `null`일 때만 42가 된다. [Core 1 사용자 발화](source-review.md#core-1-출력과-제어-흐름-및-연산자)

`??`는 오른쪽부터 결합한다. `a ?? b ?? c`는 `a ?? (b ?? c)`다.
왼쪽 식의 평가 중 결점이 전파되면 대체식을 평가하지 않는다.
`??`는 `||`보다 약하고 대입과 `handle`보다 강하게 결합한다.
`value = a ?? b handle H`는 `(value = (a ?? b)) handle H`로
묶어 핸들러가 [대입 전체](execution.md#대입의-핸들러-범위)를 처리한다.
[세 번째 일괄 승인 근거](source-review.md#core-1-세-번째-일괄-검토-결과)

부정형 중위 연산은 대응하는 연산을 평가한 뒤 그 Boolean 결과를 논리 부정한다. 각 부정형의 우선순위와 결합 방향은 대응하는 연산과 같다. 기본 연산이 단락 평가를 하면 부정형도 같은 피연산자를 건너뛴다. [확정 근거](source-review.md#부정형-중위-표기-제안)

| 부정형 | 대응하는 식 |
| --- | --- |
| `a !== b` | `!(a == b)` |
| `a !=== b` | `!(a === b)` |
| `a !&& b` | `!(a && b)` |
| `a !\|\| b` | `!(a \|\| b)` |
| `a !< b` | `!(a < b)` |
| `a !<= b` | `!(a <= b)` |
| `a !> b` | `!(a > b)` |
| `a !>= b` | `!(a >= b)` |

`!==`가 기존 `!=`를 대체한다. `!=`와 `!!=`는 연산자로 정의하지 않는다. Core 1의 `!!`는
[핸들러 축약](execution.md#한-줄-대체식과-축약-연산자)으로 사용한다. 대입 `=`에는 부정형이 없다. 두 번 논리 부정하려면 `! !flag`처럼 두 접두 연산자를 따로 쓴다.

기본 값 연산의 우선순위는 강한 쪽부터 다음과 같다. [확정 근거](source-review.md#기본-값-연산의-우선순위)

| 단계 | 구문 | 같은 단계의 중위 연산 결합 |
| --- | --- | --- |
| 1 | 함수 호출 | |
| 2 | 접두 연산 | |
| 3 | `*`, `/`, `%` | 왼쪽부터 |
| 4 | `+`, `-` | 왼쪽부터 |
| 5 | `<<`, `>>`, `>>>` | 왼쪽부터 |
| 6 | `<`, `<=`, `>`, `>=`, `==`, `!==`, `!<`, `!<=`, `!>`, `!>=` | 왼쪽부터 |
| 7 | 값의 `&` | 왼쪽부터 |
| 8 | 값의 `^` | 왼쪽부터 |
| 9 | 값의 `\|` | 왼쪽부터 |
| 10 | `&&`, `!&&` | 왼쪽부터 |
| 11 | `\|\|`, `!\|\|` | 왼쪽부터 |
| 12 | `??` | 오른쪽부터 |
| 13 | 대입 `=` | 오른쪽부터 |

시프트, 비교, 이항 비트 연산, 논리 연산의 상대 순서는
[일괄 승인 근거](source-review.md#시프트-이후의-우선순위와-수치-규칙-일괄-승인)를
따른다. 예를 들어 `a & b == c`는 `a & (b == c)`로 묶이며, 타입
검사는 이 묶음에 적용한다. 마스크의 결과를 비교하려면 `(a & b) == c`로 쓴다.

예를 들어 `flag = a + b * c < limit && ready || fallback`에서 대입의 오른쪽은 `(((a + (b * c)) < limit) && ready) || fallback`으로 묶는다. `a / b * c`는 `(a / b) * c`로, `a && b && c`는 `(a && b) && c`로, `a = b = c`는 `a = (b = c)`로 묶는다. [결합 방향의 확정 근거](source-review.md#기본-중위-연산의-결합-방향) · [연쇄 대입의 동작](memory.md#확정)

- 접두 연산자는 모두 같은 우선순위에서 안쪽부터 결합한다. `! !flag`는 `!(!flag)`로 묶는다. 함수 호출은 접두 연산자보다 강하게 결합하므로 `-f(x)`는 `-(f(x))`로 묶는다.
- Boolean 논리 연산은 강한 순서대로 `!`, `&&`, `||`다. `!a && b || c`는 `((!a) && b) || c`로, `a || b && c`는 `a || (b && c)`로 묶는다. [확정 근거](source-review.md#boolean-비교와-접두-연산)
- 연속된 뺄셈은 왼쪽부터 결합한다. `a - b - c`는 `(a - b) - c`로 묶는다.
- 비교 연산은 모두 같은 우선순위이며 왼쪽부터 결합한다. `a < b < c`는 `(a < b) < c`, `a < b == flag`는 `(a < b) == flag`로 묶는다. 묶은 뒤 각 연산의 피연산자 타입을 검사한다. [확정 근거](source-review.md#논리와-타입-연산의-결합) · [Boolean 비교](types.md#확정)
- 타입 식에서 `|`와 `-`의 우선순위 및 결합 방향은 [자료형과 값](types.md#확정)을 따른다.
- 사용자 정의 중위 연산을 지원하며 시그니처를 각각 정의한다. 우선순위는 컴파일 시점에 정한다. 과거의 중위 연산 기피는 사용자 취향이고 §72–73에서 실제 선언 방식을 채택했다.
- 기호 연산자의 문자 집합은 `! $ % & * + - / : < = > ? @ ^ | ~`다. 영문자 연산자도 허용한다. 밑줄은 문자 쪽으로 취급하고 숫자는 맨 앞에 올 수 없으며, 영문자와 기호를 섞지 않는다. 최장 일치를 사용하고 해소되지 않는 모호성은 컴파일 오류다. §75의 Unicode `Sm` 허용은 §76에서 철회됐다 (§73–77).
- 일반적인 변수 읽기의 재정의는 채택하지 않았다. 문자열화는 인터페이스로 제공한다 (§81–84).

```text
let precedence = Precedence::before(infix +).after(infix *);
public infix <+> = method (other: Self): Self @ precedence {
    // 사용자 정의 구현
}
```

### 음수 리터럴과 뺄셈

피연산자가 시작하는 위치에서 숫자에 붙은 `-`는 음수 숫자
리터럴의 부호다. 같은 위치에서 `-x`처럼 부호를 숫자 리터럴에
붙일 수 없으면 접두 부정이다. 왼쪽 피연산자 뒤에서 `a-1`처럼
사용하는 `-`는 공백이 없어도 중위 뺄셈이다.
[확정 근거](source-review.md#리터럴-부호와-접두-부정-뺄셈의-구분)

## 익명 함수

짧은 익명 함수는 괄호로 감싼 매개변수 목록으로 시작한다. 블록 본문은 목록 바로 뒤에 `{ ... }`를 붙이고, 표현식 본문은 `=>` 뒤에 식을 적어 그 값을 반환한다. 매개변수가 없으면 `()`를 쓴다. 괄호 뒤에 `return`을 직접 붙이는 형태는 지원하지 않는다 (명세 검토 대화).

반환 타입을 명시한 블록 형태 `(x: A): B { ... }`는 같은 매개변수, 반환 타입과 본문을 가진 `function (x: A): B { ... }`와 의미가 같다. 기존의 반환 타입 및 결점 검사 규칙도 동일하게 적용한다 (명세 검토 대화).

표현식 본문에도 반환 타입을 명시할 수 있다. `(x: A): B => f(x)`는 `function (x: A): B { return f(x); }`와 의미가 같다. 표현식 결과에 명시된 반환 타입과 결점 검사를 적용한다 (명세 검토 대화).

```text
let withBlock = (x: Number) { return x > 10; };
let withExpression = (x: Number) => x > 10;
let answer = () => 42;
```

## 컴파일 시점 평가

`compile 식`은 그 식을 컴파일 시점에 평가하도록 요구한다. 평가 결과는 상수로 고정하며 프로그램 실행 중에 해당 식을 다시 평가하지 않는다. 식을 평가하려면 실행 중에만 얻을 수 있는 값이 필요하거나, 그 밖의 이유로 컴파일 시점에 결과를 확정할 수 없으면 컴파일 오류다 (명세 검토 대화).

`compile`의 대상에는 뒤따르는 이항식 전체가 들어간다. 같은 괄호 깊이에서 뒤따르는 `handle` 앞에서 대상 식이 끝나며, 그 핸들러는 `compile`의 결과에 붙는다. 아래에서 `H`는 핸들러를 나타내는 자리표시자다. [확정 근거](source-review.md#handle과-compile의-식-범위) · [핸들러의 결합](execution.md#연속-핸들러)

| 표기 | 결합과 결과 |
| --- | --- |
| `compile f() + readNumber()` | `compile (f() + readNumber())`. `readNumber()`가 실행 중 입력을 요구하면 컴파일 오류다. |
| `compile f() handle H` | `(compile f()) handle H`. 일반 실행 문맥에서 `f()`가 컴파일 시점에 `Error` 객체로 확정되면 `H`는 실행 시점에 그 결과를 처리한다. |

`let NAME = compile 값;`은 컴파일 시점에 정해진 값에 이름을 붙이는 상수 선언이다. 불변 변수의 초기값은 실행 중에 정할 수도 있으며, 불변성은 초기화 후의 대입을 제한한다. 상수의 대문자 이름은 [이름 컨벤션](#이름-컨벤션)이다. [사용자 결정](source-review.md#상수와-불변-변수)

```text
let MAX_RETRIES = compile 3;
let configuredRetries = readNumber();  // readNumber는 실행 중 입력을 읽는다.
```

```text
let twice = function(x: Integer): Integer {
    return x + x;
};

let result = compile twice(21);  // 컴파일 시점에 42로 확정
let inputNumber: Integer = readNumber();
let invalid = compile twice(inputNumber);  // 오류: 실행 중 입력이 필요함
```

이 예에서 `readNumber()`는 실행 중 입력을 받아 정수를 반환한다고 가정한다. 호출하는 쪽의 `compile`은 일반 함수 호출에도 적용할 수 있다.

평가 결과가 `Error` 객체라도 컴파일 시점에 값을 확정했다면 그 결과를 상수로 저장할 수 있다. 결점 타입은 유지되며, 실행 중에 그 오류를 검사하거나 처리할 수 있다. 오류 객체가 결과라는 사실만으로 컴파일 오류가 발생하지 않는다 (명세 검토 대화).

```text
let parse = function(text: String): Integer ! InvalidValueError {
    return Integer.from(text);
};

let result = compile parse("oops");  // 컴파일 중 확정한 오류 객체

if result is InvalidValueError {
    print("정수 형식이 아닙니다.");   // 이 분기는 런타임에 실행 가능
};
```

`print`는 런타임에 실행하는 함수다. 위 예의 `print`는 `compile` 식 바깥에 있으므로 실행 중에 오류 메시지를 출력할 수 있다. 반면 컴파일 시점 평가가 `print`를 실행해야 하면 컴파일 오류다 (명세 검토 대화).

컴파일 시점 평가 중 발생한 `Fault`는 그 평가 안에서 처리해야 한다. 처리하지 않은 `Fault`를 상수로 넘기려 하면 컴파일 오류다. 평가 결과로 확정한 `Error` 객체는 런타임에 넘길 수 있다 (명세 검토 대화). [실행과 실패](execution.md#확정)

컴파일 시점에만 실행하는 함수를 `compile function`으로 선언한다. 일반 실행 문맥에서 그 함수를 직접 호출하는 식에는 `compile`을 명시한다. 선언의 `compile`은 함수의 실행 시점을 제한하고, 호출의 `compile`은 해당 식의 결과를 컴파일 시점에 평가해 상수로 고정하도록 요구한다. 일반 실행 문맥에서 필요한 `compile`을 생략하거나, 실행 중에만 알 수 있는 인수로 호출하면 컴파일 오류다 (명세 검토 대화).

```text
let compileTwice = compile function(x: Integer): Integer {
    return x + x;
};

let result = compile compileTwice(21);  // 42로 고정
let missing = compileTwice(21);         // 오류: 직접 호출에 compile이 필요함
```

`compile function`의 본문을 평가하는 동안 다른 컴파일 시점 함수를 직접 호출할 때는 `compile`을 생략할 수 있다. 아래 예에서는 `quadruple`의 본문이 이미 컴파일 시점에 실행되므로 두 `compileTwice` 호출에 별도로 표시할 필요가 없다 (명세 검토 대화).

```text
let compileTwice = compile function(x: Integer): Integer {
    return x + x;
};

let quadruple = compile function(x: Integer): Integer {
    return compileTwice(compileTwice(x));
};

let result = compile quadruple(21);  // 84로 고정
```

컴파일 중에 일반 함수값을 만들어도 그 함수가 호출될 평가 시점은 바뀌지 않는다. 반환하는 함수도 컴파일 시점 전용이라면 그 호출 계약을 반환 타입에 보존한다. [컴파일 시점 호출 계약](objects.md#컴파일-시점-호출-계약) · [NamedTuple의 생성 예제](objects.md#namedtuple의-생성-예제)

컴파일 시점 평가 안에서 만들고 그 평가 안에서만 사용하는 임시 객체는 변경할 수 있다. 이 객체의 가변 상태는 실행 시점에 전달하지 않으며, 평가가 돌려준 결과만 상수로 고정한다. 예를 들어 임시 `ClassGenerator`에 필드를 차례로 추가할 수 있고, 결과로 반환하는 `Type` 값이 상수로 남는다 (명세 검토 대화).

## 선언 문서 주석 제안

선언에 붙은 `/** ... */` 블록에 YAML로 설명을 작성하는 안을 검토한다.
블록의 내용과 선언을 연결하는 규칙, 필드와 추출 방식은
[선언 문서 작성 규약 초안](documentation.md)에서 다룬다. 기존 일반
주석을 문서에 연결하는 안도 검토했다.
[제안 근거](source-review.md#선언-문서-주석)

## 미확정 제안과 미해결 문제


- `range_inclusive`의 API, `Function<(Integer, Float), B>`의 타입 문법, 독립된 함수 선언의 허용 범위, 메서드 수신자 및 독립적으로 호출할 때의 문법.
- 위에서 확정한 관계 외의 기본 연산자 우선순위와 결합 방향, 연산자 이름 규칙이 일반 식별자에도 그대로 적용되는지 여부. §20의 `**` 기각은 당시 참조/가변 표기 문맥이다. §42의 거듭제곱 예제는 연산자 채택 근거가 부족하다.
- [타입 분기](#gettype으로-타입-분기) 밖의 후행 쉼표, 주석 정렬은 미정이다 (§126–132). 구조 분해는 예약 타입, 그 단일 상속 또는 컴파일러가 정확히 분류 가능한 경우로 제한하는 방향이 제시됐다. §148의 ‘B’와 구체 문법을 확인해야 한다 (§147–148).
