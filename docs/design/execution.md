# 실행과 실패

발화 번호는 [원문 검토 기록](source-review.md)을 참조한다.

## 확정

- 예외를 유지하고 실행 중 검사도 허용한다. 예외 가능성을 반환 타입에 `!`로 표현하며 일반 합집합과 구분한다. 처리되지 않은 결점은 전파되고, 결점이 남은 값을 보통 값으로 읽는 연산은 제한된다. §7·§131의 사전 오류 배제 구상보다 구체적인 §11–16·§26의 결정이 우선한다.
- `handle`은 처리한 오류를 이후 결과의 결점 목록에서 제거한다. `throw`와 `return`을 별개의 의미로 나누지 않기로 했다. 핸들러가 `yield`로 대체 값을 제공하는 예가 있다 (§12–15).
- 함수가 반환 타입을 명시했다면 전파될 오류까지 명시해야 한다. 반환 타입이 생략되면 반환 표현식의 결점도 추론에 포함한다. 반환값이 없는 경우의 기본 반환형은 `Null`이며, 무한 실행은 유효한 동작이다 (§9, §15–17).
- `GuardedMutual` 대입의 제약 위반은 `Fault`로 분류한다. 그 실패는 반드시 다뤄야 하며, 일반 결점 결과처럼 버릴 수 없다. [동적 제약](memory.md#동적-제약)

```text
let number = Integer.from(input())
    handle (_: InvalidValueError) {
        yield 0;
    };
print(number);
```

위 조각에서 변환이 해당 오류로 실패하면 대체 값은 0이다. 아래 조각은 변환의 결점이 반환 경로에 남아 있어 명시된 반환 타입과 맞지 않는다.

```text
let process = function(): Integer {
    let number = Integer.from(input());
    return number * 2;
};
```

## 결점이 있는 결과에 대한 사후 처리

`a`가 성공 타입 `A`의 값이고 `B`가 오류 타입이면, `let result: A ! B = a;`로
결점 없이 초기화할 수 있다. `result`의 선언 타입은 `A ! B`이고, 담긴 결과는
결점 없이 원래의 성공값 `a`를 가진다.
[확정 근거](source-review.md#성공값을-결점-가능-타입에-담기)

`T ! Error` 결과는 결점을 그 자리에서 처리하지 않고 같은 결점 타입의 변수에 저장할 수 있다. 이후 `result is InvalidValueError`처럼 오류 타입을 지정해 실제 결과가 그 오류 타입의 인스턴스인지 검사할 수 있다. 결점이 남은 결과를 성공 타입 `T`인 것으로 가정하는 연산은 허용하지 않는다 (§12, §26, 명세 검토 대화).

함수 밖에서도 결점이 가능한 결과를 그대로 저장할 수 있다. 예를 들어 `parse()`의 반환 타입이 `Number ! Error`이면 `let parsed: Number ! Error = parse();`는 바깥 `handle` 없이 허용된다. 이후 `parsed + 1`처럼 성공값을 읽어 연산하는 곳에서 결점이 남아 있을 수 있으면, 적용 가능한 `handle`이 그 결점을 처리해야 한다. 처리할 핸들러가 없으면 그 읽기 시도가 컴파일 오류다. 타입 검사로 해당 경로에 결점이 남지 않음을 확인한 경우에는 성공값을 읽을 수 있다. [확정 근거](source-review.md#함수-밖에서의-결점-보관과-읽기)

`Number ! Error`인 값을 같은 타입의 변수에 그대로 복사하거나 그 타입을 받는 매개변수에 전달할 때는 `handle`이 필요 없다. `is`는 결점이 가능한 결과 자체를 검사할 수 있다. 성공 타입에 정의된 연산을 적용하는 곳에서는 결점이 남아 있을 수 있는 경로를 처리해야 한다. 예를 들어 `Number`가 제공하는 `+`의 피연산자로 결점이 남을 수 있는 값을 사용하면, 결점을 처리할 방법이 없는 경로가 있는 경우 컴파일 오류다. [확정 근거](source-review.md#결점이-가능한-값의-복사와-인수-전달)

```text
let isErrorable = function(value: Number ! Error): Boolean {
    return value is Error;
};

let parsed: Number ! Error = parse();
let copied: Number ! Error = parsed;
isErrorable(copied);
```

`parse()`가 `Error`를 반환했다면 마지막 호출의 결과는 `true`이고, `Number`를 반환했다면 `false`다.

```text
let result: Integer ! InvalidValueError = Integer.from(input());
print("입력 처리 결과를 확인합니다.");
if result is InvalidValueError {
    print("정수를 입력해야 합니다.");
    quit;
};

print(result);  // 이 경로에서 result의 타입은 Integer
```

§12의 `if number == InvalidValueError` 예제에서 결점 검사의 연산자를 `is`로 변경했다. 위 예에서는 유일하게 가능한 결점이 발생한 경로가 `quit`에서 끝난다. 따라서 이후에 도달하는 경로에서 `result`의 타입은 `Integer`다 (명세 검토 대화).

결점이 여러 종류라면, 특정 결점에 해당하는 분기가 `quit`에서 끝난 뒤에는 그 결점만 이후 경로의 타입에서 제거된다. 여전히 발생할 수 있는 결점은 처리하거나 선언된 결점으로 전파해야 한다 (명세 검토 대화).

```text
let response: Response ! NotConnectedError, InvalidValueError = send(message);

if response is NotConnectedError {
    quit;
};

// 여기서 response의 타입은 Response ! InvalidValueError.
if response is InvalidValueError {
    quit;
};

print(response);  // 이 경로에서 response의 타입은 Response
```

오류의 상위 타입으로 검사하면 그 관계를 만족하는 결점도 분기에 포함된다. `InvalidValueError @ Error`처럼 가능한 결점이 모두 `Error`에 속하고 `if response is Error quit;`로 그 경로를 종료하면, 이후 경로에는 성공 타입만 남는다 (명세 검토 대화).

```text
let response: Response ! NotConnectedError = send(message);

if response is NotConnectedError {
    print(response);  // 이 경로에서 response는 NotConnectedError
};
```

위 분기에서 `NotConnectedError`가 `Stringifiable`을 구현하면 오류 객체 자체를 `print`에 전달할 수 있다. 성공 타입과 남은 모든 오류 타입이 `Stringifiable`을 구현한다면, 분기 없이 결점 있는 결과를 `print`에 바로 전달할 수도 있다. 출력되는 것은 실제로 저장된 성공값 또는 오류 객체다. 출력 이후에도 저장된 값과 결점 타입은 유지된다 (명세 검토 대화).

이 규칙은 `print`에 한정하지 않는다. 연산이 요구하는 인터페이스로 성공값과 남은 모든 오류를 읽고 처리할 수 있으면 결점 있는 결과를 그 연산에 전달할 수 있다. 이런 호출 후에 결과를 더 사용하지 않고 함수가 종료될 수 있다. 결과를 `return`으로 반환할 수도 있으며, 이 경우 남은 결점은 반환 타입에 포함된다. 명시적 반환 타입이 있으면 그 타입에 남은 결점을 선언해야 한다 (명세 검토 대화).

결점 있는 결과를 변수에 저장한 뒤 한 번도 사용하지 않고 버리는 것도 허용한다. 그런 지역 결과를 반환하지 않으면, 그 지역 결과의 결점이 함수 밖으로 전파되지는 않는다. 함수는 반환 타입에서 `!`로 밖에 전달하는 결점을 표현하며, 모듈은 초기화에서 가져오는 쪽으로 전파하는 결점을 `causes`로 선언한다 (명세 검토 대화). [가져오기 결점](modules.md#가져오기-결점)

호출 자체가 유효하면 `send(message);`처럼 결과를 변수에 저장하지 않고 버릴 수도 있다. 반환값을 버리더라도 인수 검사는 적용된다. 예를 들어 `message`는 이미 정의돼 있어야 하며, 결점이 있을 수 있다면 `send`가 성공값과 가능한 결점을 모두 받을 수 있어야 한다 (명세 검토 대화).

```text
// Response와 NotConnectedError가 모두 Stringifiable을 구현한다.
let response: Response ! NotConnectedError = send(message);
print(response);  // 실제 Response 또는 NotConnectedError를 출력
```

```text
let run = function() {
    let response: Response ! NotConnectedError = send(message);
    print(response);
};  // response를 더 사용하지 않고 종료

// 별개의 예: 저장한 결과를 사용하지 않고 종료
let run = function(): Null {
    let response: Response ! NotConnectedError = send(message);
};

// 위 run과 별개의 예: response를 반환하는 run
let run = function(): Response ! NotConnectedError {
    let response: Response ! NotConnectedError = send(message);
    print(response);
    return response;
};
```

결과를 반환하는 마지막 `run`의 반환 타입을 `: Response`로 선언하면 컴파일 오류다. 앞서 결과를 출력했어도 `return response`가 `NotConnectedError`를 반환할 가능성은 남아 있기 때문이다.

컴파일 시점에 확정한 `Error` 객체는 상수로 저장해 실행 중에 사후 처리할 수 있다. 컴파일 중에 발생한 `Fault`는 같은 평가 안에서 처리해야 하며, 처리되지 않은 상태로 상수에 남기면 컴파일 오류다. [컴파일 시점 평가](syntax.md#컴파일-시점-평가)

## 핸들러의 스코프와 종료

핸들러의 처리 범위는 대상 식을 평가하면서 실제로 수행되는 내부 연산까지 포함한다. 예를 들어 `let result = f() + g() handle { ... };`에서 초기화 전체를 감싼 핸들러는 `=`의 검증 오류와 함께 덧셈 `+`와 피연산자 평가에서 발생해 그 핸들러까지 전달되는 결점도 처리할 수 있다. [확정 근거](source-review.md#핸들러의-내부-연산과-scope의-결과-타입)

연산 피연산자나 함수 호출 인수를 평가하다 처리되지 않은 결점이 나오면 그 연산이나 호출의 남은 평가는 진행하지 않고 결점을 바깥의 적용 가능한 `handle`로 전달한다. 덧셈 `f() + g()`에서 `f()`가 결점을 반환하면 `g()`는 평가하지 않는다. 함수 호출 `combine(f(), g())`에서 첫 인수 `f()`가 결점을 반환하면 둘째 인수 `g()`와 `combine`의 본문을 실행하지 않는다. 인수나 피연산자 내부의 핸들러가 결점을 처리하고 값을 내면 바깥 평가를 이어 갈 수 있다. [확정 근거](source-review.md#피연산자와-함수-인수의-결점-전파)

평가가 필요한 피연산자와 호출 인수는 별도로 정한 순서가 없으면 왼쪽부터 평가한다. 단락 평가처럼 피연산자를 건너뛰는 규칙은 그대로 적용한다. 식을 묶는 방향은 [연산자의 결합 규칙](syntax.md#연산자)을 따른다.

### 함수 경계에서의 결점 전파

함수 밖으로 전파할 수 있는 결점은 함수의 반환 타입에 명시적으로 선언해야 한다. 함수 안에서 결점을 처리할 수 있는 바깥 `handle`이 없으면, 명시된 반환 타입이 그 결점을 허용할 때 현재 함수의 실행을 종료하고 결점을 호출 결과로 전달한다. 함수 본문에서 전파 가능한 결점을 발견해도 반환 계약에 암묵적으로 추가하지 않는다. 명시된 반환 타입에 포함되지 않는 결점이 호출자에게 전달될 수 있으면 컴파일 오류다. 진단은 함수가 반환할 수 있는 결점이 반환 타입에 선언되지 않았음을 알린다. [확정 근거](source-review.md#함수-경계에서의-결점-전파)

예를 들어 `parse()`가 `Number ! Error`를 반환하고 `f`에서 그 결점을 처리하지 않는다면, `function(): Number ! Error { return parse(); }`는 결점을 호출자에게 전달할 수 있다. `function(): Number { return parse(); }`는 반환 타입이 그 결점을 허용하지 않으므로 컴파일 오류다.

### 핸들러의 대체 결과

`handle`은 결점을 처리할 스코프를 만든다. `handle (e: Error)`처럼 타입을 지정하면 해당 타입의 결점을 그 스코프에서 처리한다. 결점 매개변수를 생략하면 결점 객체를 바인딩하지 않고 처리 대상 식에서 발생하는 모든 결점을 같은 스코프에서 처리한다 (명세 검토 대화).

```text
operation() handle quit;  // 모든 결점에서 제어 흐름 종료
operation() handle (_: Error) {
    quit;
};  // Error 타입에 해당하는 결점만 처리
```

`handle { f(); }`는 결점이 발생하면 `f()`를 실행하고, 스코프가 끝까지 도달하면 `null`을 결과로 돌려준다. 명시적인 대체 값이 필요하면 `yield`를 사용한다. `quit`에 도달한 경로는 값을 반환하거나 다음 문장으로 진행하지 않는다. 종료 단위가 프로세스 전체인지, 현재 스레드인지는 스레드 모델을 정할 때 다시 검토한다 (명세 검토 대화).

핸들러는 원래 식의 성공 타입에 맞는 대체 값 또는 `null`을 반환할 수 있다. 성공 타입이 `T`이고 핸들러가 `null`로 끝날 수 있으면 전체 식의 성공 타입은 `T | Null`이다. 핸들러가 처리한 오류는 결점 목록에서 제거된다. 식의 결과를 저장하는 경우와 버리는 경우 모두 이 규칙을 적용한다 (명세 검토 대화).

```text
let number = Integer.from(input()) handle {
    print("정수를 입력해야 합니다.");
};  // number의 타입은 Integer | Null

let recovered = Integer.from(input()) handle {
    print("정수를 입력해야 합니다.");
    yield 0;
};  // recovered의 타입은 Integer
```

`handle quit`은 실패한 경로를 종료하므로 성공 타입에 `Null`을 추가하지 않는다.

#### 한 줄 대체식과 축약 연산자

Core 1에서 `value handle fallback`은 결점이 발생했을 때만 대체식을
평가한다. `value handle (_: SomeError) fallback`은 지정한 타입의
결점을 처리한다. 두 형태의 대체식은 각각 `{ yield fallback; }`으로
쓸 수 있다. `yield` 없이 정상 종료하는 핸들러 블록은 `null`을 낸다.

`value !! fallback`은 타입 지정과 결점 바인딩을 생략한
`value handle fallback`의 축약이다. `!! (_: Error)`처럼 결점 타입이나
바인딩을 붙일 수 없다. 예를 들어 `value`가 `Integer32 ! Error`이면
`value !! 42i32`는 성공값을 보존하고, 결점이 발생하면 42를 돌려준다.
[결정 근거](source-review.md#core-1-출력과-제어-흐름-및-연산자)

같은 위치의 타입 지정 없는 `handle`과 `!!`는 결합과 처리 범위가
같다. 두 표기를 섞어 붙이면 기존 [연속 핸들러 규칙](#연속-핸들러)에
따라 왼쪽부터 적용한다. 예를 들어
`a !! recover() handle (_: ReadError) 0`에서 마지막 핸들러는
`recover()`가 새로 반환하는 `ReadError`도 처리할 수 있다.
[두 번째 일괄 승인 근거](source-review.md#core-1-두-번째-일괄-검토-결과)

### 종료 상태

`quit 식;`은 `Byte` 값을 종료 상태로 받는다. `quit;`은 종료 상태를 생략한
`quit 0;`과 같다. 숫자 리터럴은 [`LiteralNumber`의 문맥 규칙](types.md#확정)에 따라
기대 타입인 `Byte`로 해석한다. `quit 1;`의 종료 상태는 1이고, `quit 256;`은
`Byte` 범위인 0–255를 벗어나므로 컴파일 오류다. 이미 `Integer32`인 값은 종료
상태로 전달하기 전에 명시적으로 `Byte`로 변환해야 한다.

Core 1.0에서는 [숫자 접미사](types.md#숫자-리터럴의-타입-접미사)를 사용한
`quit 1u8;`도 종료 상태 1을 지정한다. `let status: Byte = 1;`처럼
타입 주석으로 기대 타입을 지정하는 방식과 `quit 1;`의 문맥 해석도 유지한다.
Core 0.25.1에서 내장 `fail()`을 제거했다.
[결정 근거](source-review.md#quit의-기본-종료-상태)

### quit과 스코프 정리

`quit`은 종료 상태 식을 먼저 평가한다. 이 식에 붙은 핸들러는 식의 결점을
처리하고, 식에서 얻은 `Byte`를 종료 상태로 사용한다. 그 뒤 `quit`으로
벗어나는 스코프의 자동 정리를 수행한다. 이 정리에서 발생한
[`ScopeExit` 결점](io.md#자동-닫기-결점)은 `quit`에 붙은 핸들러로
처리할 수 있다.

```text
scope {
    let output = File::openWrite("report.bin") handle quit 1;
    output.writeByte(65) handle quit 1;
    quit 0 handle (_: ScopeExit<CloseError>) {
        quit 1;
    };
};
```

파일 열기와 쓰기가 모두 성공한 경우, 닫기가 성공하면 종료 상태는 0이다.
닫기가 실패하면 `quit`의 핸들러를 실행하고, 이 예제에서는 핸들러 안의
`quit 1;`에 따라 상태 1로 종료한다. 핸들러가 끝까지 실행되면 별도의
스코프 결과값 없이 원래 종료 상태로 종료를 계속한다.

종료 상태 식과 `quit` 양쪽에 핸들러가 있는 예에서
`quit expression() handle H1 handle H2;`는 먼저 `expression() handle H1`을
평가해 종료 상태를 얻고, 정리 결점을 `H2`에서 처리한다는 의미를 보여 준다.
`H1`과 `H2`는 핸들러의 자리표시자다.
[확정 근거](source-review.md#quit의-스코프-정리와-핸들러)

단일 `handle`이 받을 수 있는 결점 타입은 종료 상태 식과 스코프
정리 양쪽의 결점 타입을 합쳐 판정한다. 타입을 지정한 핸들러는
그 타입에 맞는 결점을 처리하고, 타입을 생략하면 양쪽의 모든 결점
타입을 처리 대상으로 삼는다. 결점 타입 목록의 나열 순서는
핸들러의 대상을 바꾸지 않는다. 예를 들어 `exitCode()`가 `Byte ! StatusError`를
반환하고 파일을 닫는 스코프에서 `ScopeExit<CloseError>`가 발생할 수
있다면, 다음 핸들러가 다루는 결과 타입은
`Byte ! StatusError, ScopeExit<CloseError>`다.

```text
quit exitCode() handle {
    // StatusError와 ScopeExit<CloseError>를 처리할 수 있다.
};
```

이 타입은 핸들러가 받을 수 있는 결점의 범위를 나타낸다. 예를 들어
`quit exitCode() handle doSomething();`의 핸들러는 `StatusError`와
`ScopeExit<CloseError>` 양쪽에 적용된다. 종료 상태 식이 성공값 없이
실패하고 핸들러가 원래 종료를 계속하는 경로에는 아래의 `Byte` 대체값
규칙을 적용한다. [기존 근거](source-review.md#타입을-생략한-quit-핸들러) · [후속 사용자 결정](source-review.md#인덱싱종료입력의-후속-결정)

상태 식이 성공값 없이 결점만 반환하고 핸들러가 원래의 `quit`을 계속하는
경로에서는, 핸들러가 대체 종료 상태인 `Byte`를 제공해야 한다.

```text
quit exitCode() handle (_: StatusError) {
    yield 1;
};
```

`exitCode()`가 `StatusError`만 반환하면 `yield 1;`이 상태 1을 제공한다.
이 경로에서 상태를 제공하지 않고 핸들러 끝에 도달하면 컴파일 오류다.
핸들러 안에서 새 `quit`을 실행해 제어를 종료하는 경로에는 원래 `quit`의
상태를 제공할 의무가 없다.
[확정 근거](source-review.md#상태-식에-성공값이-없는-경우)

종료 과정은 안쪽 스코프부터 바깥 스코프까지 자동 정리를 모두 시도한다.
한 스코프에서 실패해도 다른 스코프의 정리를 계속한다. 정리를 마친 뒤
실패한 스코프마다 [`ScopeExit`](io.md#자동-닫기-결점) 객체 하나를
보존해 실제 스코프 종료 순서대로 종료 핸들러에 전달한다.

처리되지 않은 정리 결점이 남아도 실행 환경에 돌려주는 종료 상태는
원래 상태다. 원래 상태가 0이면 그대로 0이다. 컴파일러가 해당 종료
경로에서 정리 결점이 처리되지 않고 남을 수 있다고 판단하면 해당
`quit` 위치에 경고 한 건을 내고, 남을 수 있는 `ScopeExit` 타입을
표시한다. [네 번째 일괄 검토 결과](source-review.md#core-1-네-번째-일괄-검토-결과) [세 번째 일괄 승인 근거](source-review.md#core-1-세-번째-일괄-검토-결과)

### 기존 결과를 유지하는 핸들러

`keep;`은 현재 핸들러가 처리하는 결점만 제거하고 핸들러를 끝낸다. 이미 있는 성공값과
같은 결과에 남은 다른 결점은 유지한다. 성공값도 다른 결점도 남지 않을 수 있는 경로에서
대체값을 지정하지 않은 `keep;`은 컴파일 오류다.

`keep else 식;`은 현재 결점을 제거한 뒤 성공값과 다른 결점이 모두 없는 경우에만
식을 평가해 대체값으로 사용한다. 성공값이 있거나 다른 결점이 남으면 대체식을 평가하지
않는다. 핸들러가 `yield 식;`에 도달하면 기존 성공값의 유무와 관계없이 식을 평가한
값을 성공값으로 삼는다. 처리 대상 외의 결점은 그대로 남는다.
[결정 근거](source-review.md#기존-결과를-유지하는-핸들러)

`result`의 타입이 `Integer32 ! ScopeExit<CloseError>, ReadError`이고, 읽기와 닫기가
모두 실패해 성공값 없이 두 결점이 있다고 가정한다.

```schepfung
let afterClose = result handle (_: ScopeExit<CloseError>) {
    keep else 7;
};

let number: Integer32 = afterClose handle (_: ReadError) {
    keep else 0;
};

print(number);
```

첫 핸들러가 닫기 결점을 제거한 뒤에도 `ReadError`가 남아 있으므로 `7`은 평가되지
않는다. 두 번째 핸들러가 `ReadError`를 제거하면 성공값과 결점이 모두 없으므로
`0`을 평가해 출력한다.

같은 입력에서 첫 핸들러만 아래처럼 바꾸면 `afterClose`에는 대체값 `7`과 `ReadError`가
함께 남는다. 두 번째 핸들러는 `7`을 보존하므로 출력은 `7`이다. 첫 핸들러에 진입할 때 이미
성공값 `5`가 있었다면 `yield 7;`은 그 값도 `7`로 대체한다.

```schepfung
let afterClose = result handle (_: ScopeExit<CloseError>) {
    yield 7;
};
```

마지막 결점인 `ReadError`를 처리하고 다음 문장으로 진행하려면 `Integer32` 성공값이
있어야 한다. 위 예제의 마지막 핸들러는 `afterClose`에 성공값이 이미 있으면 그 값을
보존하고, 성공값이 없으면 대체값 `0`을 만들어 `number: Integer32`에 넣는다.
예를 들어 `afterClose`가 `5`와 `ReadError`를 함께 갖고 있으면 `number`는 `5`다.

같은 `Integer32 ! ReadError` 타입이라도 성공값이 없을 수 있다면 아래 예는 컴파일
오류다. 마지막 결점을 제거하는 경로에서 `number`에 넣을 정수가 없을 수 있기 때문이다.

```schepfung
let number: Integer32 = afterClose handle (_: ReadError) {
    keep;
};
```

### Fault 처리

`Defect`는 두 결점 범주를 함께 가리키는 타입 합집합
`Fault | Error`다. 합집합으로 묶어도 `Fault`에 적용되는 처리 의무와
함수 반환 제한은 유지된다.
[확정 근거](source-review.md#defect-결점-범주의-합집합)

`Fault`의 핸들러는 실패한 작업을 재시도하거나 해당 제어 흐름을 종료해야 한다. 진단 메시지를 출력하고 그대로 다음 문장으로 진행하는 것은 처리 의무를 충족하지 않는다 (명세 검토 대화).

`Fault`는 함수의 반환값으로 호출자에게 넘길 수 없다. 함수 안에서 발생한 `Fault`는 그 함수 안에서 재시도하거나 해당 제어 흐름을 종료하여 처리한다. 함수의 반환 계약에 결점을 명시해 호출자에게 전파하는 규칙은 일반 `Error`에 적용한다 (명세 검토 대화).

```text
let maximum: GuardedMutual<Integer> = 100;
let Limited = Integer.where((x) => x <= maximum);
let number: Limited = 80;

maximum = 50 handle {
    print("한도를 낮출 수 없습니다.");
};  // 오류: Fault가 발생한 경로에서 재시도나 종료 없이 진행함
```

이 예에서 실패한 대입은 확정되지 않아 `maximum`의 기존 값이 유지된다. 이 원자성 보장과 별개로 핸들러의 처리 의무가 적용된다. 후보 값을 바꿔 같은 변수에 다시 대입하는 것도 재시도다. 재대입이 성공하면 새 값이 확정되고 이후 문장으로 진행할 수 있다 (명세 검토 대화). [동적 제약](memory.md#동적-제약)

```text
let maximum: GuardedMutual<Integer> = 100;
let Limited = Integer.where((x) => x <= maximum);
let number: Limited = 80;

maximum = 50 handle {
    maximum = 85 handle quit;
};

print(maximum);  // 85
```

실패한 동시 대입을 재시도하려면 원래 대상 전체를 다시 하나의 동시 대입으로 갱신해야 한다. 대상 일부만 대입하면 그 대입이 성공해도 원래 `Fault`의 처리 의무는 남는다 (명세 검토 대화).

```text
let minimum: GuardedMutual<Integer> = 0;
let maximum: GuardedMutual<Integer> = 100;
let Limited = Integer.where((x) => minimum <= x && x <= maximum);
let number: Limited = 90;

minimum, maximum = (20, 80) handle {
    minimum = 10 handle quit;
};  // 오류: maximum을 포함한 동시 대입을 재시도하지 않음
```

위 예에서 핸들러를 아래처럼 바꾸면, 두 후보를 함께 다시 검사한다. `number`의 값 90은 후보 범위에 들어가므로 재시도 후 `10 95`가 출력된다.

```text
minimum, maximum = (20, 80) handle {
    minimum, maximum = (10, 95) handle quit;
};

print("${minimum} ${maximum}");  // 10 95
```

재시도의 대상은 대입에 적힌 이름이 아니라 실제로 갱신하는 저장 공간으로 판정한다. 아래에서 `lower`와 `upper`는 각각 원래 대입 대상의 별칭이므로, 두 별칭을 함께 갱신하는 대입도 재시도다 (명세 검토 대화).

```text
let &lower = &minimum;
let &upper = &maximum;

minimum, maximum = (20, 80) handle {
    lower, upper = (10, 95) handle quit;
};
```

대입 대상의 동일성을 컴파일러가 미리 확정할 수 없으면 런타임에 실제 저장 공간을 비교한다. 재시도의 오른쪽 식을 평가하기 전에 원래 대상 전체와 일치하는지 확인한다. 일치할 때만 오른쪽 식을 왼쪽부터 각각 한 번씩 평가한다. 일치하지 않으면 오른쪽 식을 평가하지 않고, 저장값을 갱신하지 않으며 원래 `Fault`가 처리되지 않은 상태로 남는다 (명세 검토 대화).

예를 들어 `minimum, *target = (10, 95)`을 `minimum, maximum`에 대한 동시 대입의 재시도로 사용한다면, `target`이 `maximum`의 저장 공간을 가리킬 때만 재시도할 수 있다. `target`이 다른 저장 공간을 가리키면 두 대상 모두 갱신하지 않는다.

```text
let reportAndReturn = function(n: Integer): Integer {
    print("${n}을 제안합니다.");
    return n;
};

minimum, maximum = (20, 80) handle {
    minimum, *target = (10, reportAndReturn(95)) handle quit;
};
```

위 예에서 원래 대입이 실패하고 `target`이 `maximum`의 저장 공간을 가리키지 않으면 `reportAndReturn(95)`는 호출되지 않는다. 대상이 일치하면 오른쪽 식 `10`과 `reportAndReturn(95)`를 그 순서대로 평가한다.

### 연속 핸들러

괄호 밖의 끝 `handle`은 앞의 이항식이나 `if` 표현식 전체에 붙는다. 아래에서 `H`는 핸들러를 나타내는 자리표시자다. [확정 근거](source-review.md#handle과-compile의-식-범위)

| 표기 | 결합 |
| --- | --- |
| `a + f() handle H` | `(a + f()) handle H` |
| `if ready then f() else g() handle H` | `(if ready then f() else g()) handle H` |

여러 `handle`을 붙이면 왼쪽부터 적용한다. 각 핸들러는 바로 앞 식의 결과를 처리한다. 그 결과의 결점에는 앞에서 처리하지 않은 기존 결점과 복구 스코프가 새로 반환할 수 있는 결점이 포함된다 (명세 검토 대화).

```text
let number = Integer.from(input())
    handle (_: InvalidValueError) {
        yield readBackupNumber();  // Integer ! FileNotFoundError
    }
    handle (_: FileNotFoundError) {
        yield 0;
    };
```

첫 번째 핸들러 뒤의 타입은 `Integer ! FileNotFoundError`다. 두 번째 핸들러는 새 결점인 `FileNotFoundError`를 처리하고 정수 `0`을 반환한다. 전체 식의 최종 타입은 `Integer`이며, `number is Integer`가 성립한다.

복구 스코프에서 결점이 다시 발생하면 일반 결점 전파 규칙을 적용한다. 처리되지 않은 결점은 적용 가능한 바깥 핸들러로 전달한다. 연속해서 붙은 다음 `handle`은 앞선 핸들러의 결과를 감싸는 바깥 핸들러다. 연속된 핸들러가 없으면 평가를 감싸는 바깥의 적용 가능한 핸들러로 전달한다. 같은 종류의 결점이 다시 발생해도 현재 핸들러를 자동으로 반복 실행하지 않는다. [확정 근거](source-review.md#핸들러에서-다시-발생한-결점)

```text
let number = Integer.from(input())
    handle (_: InvalidValueError) {
        yield Integer.from(input());
    }
    handle (_: InvalidValueError) {
        yield 0;
    };
```

첫 입력이 잘못되면 첫 번째 핸들러가 입력을 한 번 더 받는다. 두 번째 입력도 잘못되면 두 번째 핸들러가 실행되어 `number`가 `0`으로 초기화된다.

## 대입의 핸들러 범위

- `let result = f() + g() handle { ... };`의 끝 핸들러는 `=`를 포함한 초기화 전체에 붙는다. 덧셈과 초기화가 성공하면 `result`에 덧셈의 결과가 들어간다. `let result = (f() + g() handle { ... });`에서는 핸들러가 덧셈에 붙으며, 초기화는 괄호 안의 식이 낸 결과를 받는다. [확정 근거](source-review.md#값-스코프의-이름과-yield-대상)
- 단일 대입과 동시 대입 모두에서 괄호 바깥의 끝 `handle`은 대입 전체에 적용된다. 동시 대입의 오른쪽 식 목록을 감싸는 괄호는 선택이다. 전체 핸들러는 오른쪽 식의 처리되지 않은 오류와 대입 검증 오류를 처리할 수 있다.
- 오른쪽 식 자체의 오류를 따로 처리하려면 괄호 안에서 해당 식 바로 뒤에 `handle`을 붙인다. 식과 핸들러만 괄호로 감싸거나, 오른쪽 식 목록을 괄호로 감싼 뒤 목록 내부에서 해당 식에 핸들러를 붙일 수 있다. 내부 핸들러에서 후보 값을 제공하면 대입 평가를 이어 간다. 외부 핸들러에는 남은 오른쪽 식의 결점과 대입 자체의 결점이 전달될 수 있다 (명세 검토 대화).

```text
a, b = f(), (g() handle {}) handle {};
```

이 구문 예제에서 괄호 안의 핸들러는 `g()`에 적용하고, 마지막 핸들러는 대입 전체에 적용한다. 빈 블록은 핸들러 위치를 보여 주는 자리표시자다.

```text
minimum, maximum = (Integer.from("oops"), reportAndReturn(80)) handle {
    print("대입 실패");
};
```

`Integer.from("oops")`가 실패하면 `reportAndReturn(80)`은 평가되지 않고, 외부 핸들러에서 `대입 실패`만 출력한다.

```text
minimum, maximum = (
    Integer.from("oops") handle { yield 20; },
    reportAndReturn(80)
) handle {
    print("대입 실패");
};
```

첫 식의 내부 핸들러가 후보 값 20을 제공하므로 두 번째 식을 평가한다. 후보 상태가 제약에 어긋나면 외부 핸들러가 실행된다.

```text
minimum = Integer.from("oops") handle {
    print("대입 실패");
};

minimum = (Integer.from("oops") handle { yield 20; }) handle {
    print("대입 실패");
};
```

첫 단일 대입에서는 변환 오류가 전체 핸들러로 전달된다. 둘째에서는 내부 핸들러가 변환 오류를 처리한 뒤 대입을 시도한다.

```text
let outer = scope recovery {
    let result = (f() + g() handle {
        yield errorable to recovery;
    });
    yield 0;
};
```

덧셈이 성공해 초기화가 끝나면 `result`에 합을 저장하고 `outer`에 `0`을 전달한다. 덧셈의 결점으로 핸들러가 실행되면 [대상을 지정한 yield](syntax.md#이름-있는-값-스코프)가 `recovery`를 즉시 종료하므로 `result`의 초기화와 마지막 `yield 0;`를 건너뛴다. 이 경로에서 `outer`는 `errorable`이 제공한 결과를 받는다.

## 미확정 제안

- 입력이 올바를 때까지 반복하는 `get_int()`는 초기 구상이다 (§7). §19의 암묵적 기본 처리기는 채택되지 않았다. `Fault`의 구체적인 타입 표기는 미정이다.
- 모든 산술 오류를 실행 전에 증명으로 제거하는 정책, 파일 I/O 실패의 구체적 표현 및 EOF 처리 방식은 확정되지 않았다.

## 미해결 문제

- `exit`와 `handle pass`의 문법과 타입, `quit`의 종료 단위.
- 종료 상태가 이미 있는 정리 결점 경로까지 포함해 `quit` 핸들러의 결과를
  일반적인 `Byte` 계약으로 표현할 수 있는지는 미정이다. 정리 결점만 처리한
  핸들러가 값 없이 끝나면 기존 상태로 종료를 계속한다.
- 전용 `try/catch`는 선호하지 않았지만 모든 처리 문법의 구체적 경계는 남았다 (§12–14).
