# 자료형과 값

숫자는 [원문 발화 번호](source-review.md)를 가리킨다. 예제는 해당 규칙을 보여 주는 조각이며, 보류된 문법은 별도로 표시한다.

## 확정

- 두 `Boolean` 값의 내장 비교는 `==`와 `!==`만 제공한다. `==`는 두 값이 같을 때 참이고, `!==`는 두 값이 다를 때 참이다. Boolean 순서 비교와 별도 XOR 연산자는 두지 않는다. [Boolean 비교의 근거](source-review.md#boolean-비교와-접두-연산) · [현재 연산자 표기](syntax.md#연산자)
- 타입 합집합 `|`와 타입 차집합 `-`는 우선순위가 같으며 왼쪽부터 결합한다. `A | B | C`는 `(A | B) | C`, `A - B | C`는 `(A - B) | C`로 묶는다. [확정 근거](source-review.md#논리와-타입-연산의-결합)
- 타입 식에서 합집합 `|`는 결점 표기 `!`보다 먼저 결합한다. `A | B ! E`는
  `(A | B) ! E`와 같다. [확정 근거](source-review.md#바이트-입출력-메서드와-결점-표기)
- `!` 뒤의 결점 목록에는 `Error` 타입만 올 수 있다. 목록의 순서는 타입을 바꾸지
  않으므로 `T ! A, B`와 `T ! B, A`는 같은 타입이다.
  [확정 근거](source-review.md#스코프-결점-추론과-결점-타입-순서)
- 자료형 주석은 이름 뒤에 둔다. `Type`은 값으로 다루며 `Type` 및 그 하위 객체에 가변성을 부여할 수 없다. `getType(Type)`은 `InvalidValueError`를 낸다. 실행 중 입력을 바탕으로 타입을 만드는 것은 허용한다 (§10, §12–13). 정적 제네릭의 요건은 [객체와 제네릭](objects.md#제네릭)을 따른다.
- 범위와 값 제약을 자료형으로 표현한다. 타입 동치는 허용 값 집합의 일치만으로 판정하지 않고 정의 자체를 비교한다 (§7, §12–13).
- `|`는 타입 합집합이고 `||`는 논리합이다. 교집합과 차집합도 논의에서 사용한다. 합집합은 멱등적이며 교환과 결합을 적용해 정규화하지 않는다. 순서와 표층 정의를 보존하고 조상 타입을 포함한다는 이유로 자동 축약하지 않는다. 별도의 `Union` 및 `Enum` 생성 타입은 두지 않으며 순회가 필요하면 `Iterator`를 구현하는 방향이다 (§12, §102, §133–135, §152, §155).
- 타입이 다른 값의 변환에는 명시적 변환을 요구한다 (§66, §155). 다만 목적지 타입을 명시한 대입, 타입이 이미 정해진 함수 인수 전달, 명시된 반환 타입으로의 반환에서는 값 제약으로 좁힌 타입을 그 선언상의 기반 타입으로 확대할 수 있다. 예를 들어 `PositiveInteger`가 `Integer`를 제약해 정의됐다면 `let wide: Integer = positive;` 및 `function(): Integer { return positive; }`를 허용한다. 반대 방향은 `PositiveInteger.from(wide)`처럼 명시적으로 검사한다 (명세 검토 대화). [인수 전달과 타입 추론](objects.md#인수-전달과-타입-추론)
- `Null`을 허용하고, 부재를 표현할 때 별도 `Optional` 없이 `T | Null`을 쓴다. 기본 함수 반환형은 `Null`이다. §11의 null 금지는 §16–17에서 변경됐다.
- 임의 정밀도 `Integer`를 제공하고 `Byte`, `Integer16`, `Integer32`, `Integer64`를 별도로 둔다. `Integer32` 기본 산술은 표현 범위 경계에서 순환한다. 십진형과 32·64비트 부동소수점형을 구별한다 (§8–9, §18, §33–34, §136).
- 숫자 리터럴은 고유한 `LiteralNumber` 타입을 갖고 여러 수치 타입의 문맥에 적용할 수 있다. 임의 정밀도 유리수를 사용하며 평가를 지연시키지 않는다. 숫자 리터럴을 유한 정밀도에 대입할 때 정밀도 손실을 허용하는 방향을 채택했다 (§157–161).

```text
let Direction = "north" | "south" | "east" | "west";
let a: PositiveInteger = 10;
let b: Integer = identity(a);
let literal = 10;
// identity(a)의 타입은 PositiveInteger이고 대입에서 Integer로 확대한다.
// literal의 타입은 LiteralNumber.
```

```text
let a: Integer32 = 2147483647;
let b: Integer32 = 1;
let result = a + b;
// Integer32 기본 산술에서 result는 -2147483648.
```

## Core 1.0의 타입 범위

| 영역 | Core 1.0에 포함 |
| --- | --- |
| 부재와 논리 | `Null`, `null`, `Boolean`, `false`, `true` |
| 인터페이스 | 일급 `Interface` 값과 인터페이스 선언 |
| 정수 | `IntegerType`, 부호 있는 이진·십진·십육진 정수 리터럴, `Byte`, `Integer8`, `UnsignedInteger16`, `Integer16`, `UnsignedInteger32`, `Integer32`, `UnsignedInteger64`, `Integer64` |
| 부동소수점 | 부동소수점 리터럴, `Float32`, `Float64` |
| 문자열 | `Bytes`와 바이트열 리터럴 `b"Hello"`, `String`과 UTF-8 문자열 리터럴 `"Hello. 😎"`, `Stringifiable` |
| 구조와 제약 | `Record`, 레코드 타입 선언과 리터럴, 타입 합집합, 제약 타입 |

합집합과 제약 타입은 기존의 타입 합집합 규칙과 [제약 선언](#제약-타입의-선언)을
따른다. 임의 정밀도 `Integer`와 `Number`는 후속 범위다. 전체 언어의
`Integer` 설계와 이미 정한 혼합 정수 비교 규칙은 후속 타입을 위한 규칙으로
유지한다. 기본 타입의 합성, `FloatType`과 `NumeralType`, 개별 연산자와
문자열화 인터페이스는 [기본 값의 인터페이스](value-interfaces.md)에서 다룬다.
[확정 근거](source-review.md#core-10의-기본-타입과-인터페이스)

## 제약 타입의 선언

기반 타입에 조건을 붙일 때 `Type.where(조건 함수)`를 사용한다. 조건 함수는 기반 타입의 값을 받아 `Boolean`을 반환한다. 이 표기는 매개변수를 파이프로 감싸던 제약 예제를 대체한다 (명세 검토 대화).

```text
let PositiveNumber = Number.where(function(x: Number): Boolean {
    return x > 0;
});
```

`Number.where`가 받는 조건 함수의 매개변수 타입은 기반 타입 `Number`로 정해져 있다. 따라서 짧은 익명 함수의 `x`는 그 문맥에서 `Number`로 추론할 수 있다.

```text
let PositiveNumber = Number.where((x) => x > 0);
```

여기서는 호출의 목적지 타입이 매개변수의 타입을 제공한다. 이미 정해지지 않은 제네릭 타입을 찾기 위해 인수 타입을 확대하는 경우와는 별개다. [익명 함수](syntax.md#익명-함수)

## 추가 확대 규칙

- 선언상 기반 타입으로의 확대는 여러 단계에 걸쳐 적용한다. `SmallPositive`가 `PositiveInteger`를 좁히고 `PositiveInteger`가 `Integer`를 좁혔다면, `let n: Integer = small;`을 허용한다.
- 합집합에 원래 타입이 직접 포함되거나, 허용되는 확대를 거쳐 구성 타입에 들어갈 수 있으면 대입할 수 있다. `positive: PositiveInteger`를 `PositiveInteger | Null`과 `Integer | Null`에 모두 대입할 수 있다.
- 표현이 다른 수치 타입은 출발 타입의 모든 값을 목적지 타입으로 표현할 수 있다고 해당 방향을 명시적으로 지정한 경우에 묵시적으로 확대할 수 있다. 표준 `Integer32 → Integer`는 이 관계를 지정할 예정이며, 이 확대는 `Integer.from(fixedWidth)`와 같은 변환이다.

## 타입 단언과 명시적 축소

일반 값에 대한 아래의 타입 관계 판정과 별개로, 결점 타입을 가진 결과에 `result is InvalidValueError`를 쓰면 실제 결과가 지정한 오류 타입의 인스턴스인지 검사한다. [결점이 있는 결과에 대한 사후 처리](execution.md#결점이-있는-결과에-대한-사후-처리)

`n is T`는 `n`의 타입과 `T` 사이에 정의된 타입 관계를 판정한다. 이 판정이 참이면 `let result: T = n;`으로 결점 없이 초기화할 수 있어야 한다. 언어는 사용자 정의 관계에도 이 조건을 적용한다. `is`는 변환을 실행하지 않으며, 현재 값이 `T`의 제약을 우연히 만족한다는 이유로 성공하지 않는다. 아래 예에서는 `assert n is PositiveInteger`가 실패하여 `quit`이 실행된다 (명세 검토 대화).

성공 타입 `A`에서 결점 가능 타입 `A ! B`로의
[결점 없는 초기화](execution.md#결점이-있는-결과에-대한-사후-처리)는
`is`가 인정하는 관계다. `a: A`에 대해 `a is (A ! B)`가 참이고,
타입 값으로 같은 관계를 직접 물은 `A is (A ! B)`도 참이다.
[확정 근거](source-review.md#성공값을-결점-가능-타입에-담기)

```text
let n: *(Integer | Null) = 7;
let pointer = &n;

assert n is PositiveInteger handle quit;

*pointer = -1;
let positive: PositiveInteger = n;
```

일반 `Integer`를 `PositiveInteger`로 좁힐 때는 `PositiveInteger.from(integer)`로 명시적으로 변환하고, 그 변환에서 발생할 수 있는 오류를 처리하거나 전파한다. 이 예제에서 단언 이후의 줄은 실행되지 않는다. 이미 성공한 타입 검사에 대한 저장 공간 변경의 영향은 별도 문제다.

더 넓은 타입으로 대입하기 전의 값의 타입을 근거로, 목적지에서 더 좁은 제약 타입을 추론하지 않는다. 다음 예에서 `n`은 선언된 `Integer | Null`이고 `assert n is PositiveInteger`는 실패한다 (명세 검토 대화).

```text
let positive: PositiveInteger = 7;
let n: Integer | Null = positive;

assert n is PositiveInteger handle quit;
```

`is`는 표준 타입 검사 연산자로 사용한다. 현재 값이 합집합의 어느 구성 타입에 들어가는지 보고 선언 타입을 좁히지는 않는다. 아래 예에서 `n`의 타입에는 `Null`이 포함되어 있으므로 `n is Integer`가 실패하고 `quit`이 실행된다 (명세 검토 대화).

```text
let n: Integer | Null = positive;

assert n is Integer handle quit;

let i: Integer = n;
```

`is`는 선언상 기반 타입 관계를 인정한다. `PositiveInteger`가 `Integer`를 제약해 선언된 타입이라면 다음 단언은 성공한다. 이 경우 현재 값이 우연히 어떤 제약을 만족하는지가 아니라 타입 선언의 관계를 사용한다 (명세 검토 대화).

```text
let positive: PositiveInteger = 7;

assert positive is Integer handle quit;
```

`Integer32 → Integer`는 표준에서 확대 관계로 지정할 예정이다. `Integer.from(Integer32)`가 반환 타입에 결점을 포함하지 않으면 이 확대에 대해 다음 단언이 성공한다 (명세 검토 대화).

```text
let fixed: Integer32 = 7;

assert fixed is Integer handle quit;
```

반면 결점 없는 `String.from(Integer)`가 있더라도, `Integer is String` 관계를 성립시키는 정의가 없다면 아래 단언은 실패할 수 있다.

```text
let number: Integer = 42;
let text = String.from(number);  // "42"

assert number is String handle quit;
```

### 사용자 정의 타입의 관계

사용자 정의 관계는 타입 정의에서 출발 타입과 목적지 타입 사이에 명시한다. 아래 예는 `PositiveInteger is Count`를 선언하려는 형태다. 그러나 이 관계로 초기화할 때 사용할 변환이 `OutOfRangeError`를 반환할 수 있다면, 이 선언은 `is`의 표준 계약을 만족하지 않는다. 어떤 선언을 검사하고 오류를 어느 위치에서 보고할지는 미정이다. `interface` 구문과 `isIs` 이름은 의도를 보여 주기 위한 임시 표기다 (명세 검토 대화).

사용자 정의 `is` 관계는 실행 중 바뀔 수 있는 상태에 의존할 수 있다. 다만 컴파일러가 관계를 예측할 수 있어야 하며, 관계가 참인 경우의 결점 없는 초기화 계약도 적용된다 (명세 검토 대화).

컴파일 시점에 관계가 의존하는 상태의 실제 값을 알 필요는 없다. 실행 중 `assert`를 통과한 경로에서 관계가 참이라는 사실을, 초기화까지 관계의 의존 상태가 바뀌지 않는다고 컴파일러가 보장할 수 있으면 사용한다 (명세 검토 대화).

이 보장은 초기화에 도달할 수 있는 모든 경로에 적용한다. 함수 호출이나 별칭을 통해 의존 상태가 바뀐 채 초기화까지 도달할 수 있다면 이전 단언을 근거로 초기화할 수 없다. 변경이 일어나는 모든 경로가 `quit` 등으로 초기화 전에 종료됨을 컴파일러가 보장하면, 초기화에 도달하는 경로에서는 이전 단언을 사용할 수 있다. 별칭을 통한 변경은 같은 저장 공간에 대한 변경으로 검사한다 (명세 검토 대화).

상태를 바꿀 수 있는 호출 뒤에 같은 관계를 다시 단언할 수 있다. 초기화에 도달하는 각 경로에서 가장 최근에 성공한 관련 `assert`를 기준으로, 그 단언 이후 초기화까지 의존 상태가 바뀌지 않음을 검사한다. 그보다 앞에 있는 단언의 결과가 유지됐는지는 요구하지 않는다 (명세 검토 대화).

```text
let enabled: GuardedMutable<Boolean> = readFlag();
let positive: PositiveInteger = 7;

assert positive is Count handle quit;
let count: Count = positive;
```

이 예에서 `Count`의 `isIs`는 출발 타입이 `PositiveInteger`일 때 `enabled`를 읽는다고 가정한다. `PositiveInteger` 자체의 정의는 `enabled`에 의존하지 않는다. `readFlag()`의 결과가 컴파일 시점에 알려지지 않아도, 단언을 통과한 경로에서 `enabled`가 초기화까지 바뀌지 않음이 보장되면 초기화할 수 있다.

```text
let &flag = &enabled;

assert positive is Count handle quit;

if readFlag() {
    flag = false handle quit;
    quit;
};

let count: Count = positive;
```

이 예에서는 대입이 실패하면 핸들러의 `quit`이, 성공하면 다음 줄의 `quit`이 실행된다. 따라서 `flag`를 바꾼 경로에서는 초기화에 도달하지 않는다. 성공 경로의 `quit`을 생략하면 `handle quit`은 대입 실패 경로에만 적용되므로, 변경된 상태로 초기화에 도달할 수 있어 이전 단언을 사용할 수 없다. 호출 경로에도 이 기준을 동일하게 적용한다.

```text
let Count = interface @ Integer {
    let from = method (input: PositiveInteger): Self ! OutOfRangeError;

    let isIs = method (another: Type): Boolean {
        match another {
            PositiveInteger true,
            otherwise false,
        }
    }
};
```

#### 호출 안에서 종속 타입을 갱신하는 경우

`positive: PositiveInteger`가 불변이어도, `Count`의 관계 판정에 쓰이는
가드가변 상태가 바뀌면 `positive is Count`의 성립 여부도 바뀔 수 있다.
그 상태를 갱신하는 함수 안에서 [대입의 제약 위반을 처리한다](memory.md#동적-제약).
호출 뒤에는 그 시점에도 관계가 성립하는 경로에서 `Count`를 초기화할 수 있다.
[결정 근거](source-review.md#호출-안에서-종속-타입을-갱신하는-경우)

```text
// Count의 관계 판정이 가드가변 변수 enabled에 의존한다고 가정한다.
// record는 enabled를 갱신하며, 그 대입의 제약 위반은 함수 안에서 처리한다.
logger::record(positive);
assert positive is Count handle quit;
let count: Count = positive;
```

호출 뒤 단언이 성공하면 `count`가 초기화된다. 단언이 실패하면 `quit`으로
종료한다. 함수가 대입의 제약 위반을 처리한 사실만으로 관계의 성립을 보장하지 않는다.

## 값과 타입의 동등성

`Integer`는 임의 정밀도 정수 타입이다. 표준 라이브러리의 `==`는
`Integer32`와 `Integer`를 비교할 수 있다. 비교에서 `Integer32`를
`Integer`로 값 손실 없이 확대해 정수값이 같은지 판단한다. 피연산자의 순서를
바꿔도 결과는 같다.

`===`는 두 값의 타입과 값이 모두 같은지 비교한다. 의미상
`(getType(a) == getType(b) && a == b)`에 해당한다. `!===`는
`===` 결과의 논리 부정이다.

```text
let fixed: Integer32 = 7;
let wide: Integer = 7;

fixed == wide;    // true
fixed !== wide;   // false
fixed === wide;   // false
fixed !=== wide;  // true
```

타입 값의 동등성 비교는 결점 목록을 포함한다. `A`가 성공 타입이고
`B`와 `C`가 서로 다른 오류 타입이면 `(A ! B) !== (A ! C)`와
`(A ! B) !== A`는 모두 참이다. 같은 오류 타입 목록의 순서만 바뀌면
타입은 같다.
[확정 근거](source-review.md#임의-정밀도-정수와-동등성-비교)

## 미확정 제안

- `&a === &b`를 주소 동등성 비교로 사용하는 안은 미확정이다. 별도 `====`는 불필요하다는 견해가 있었다 (§8, §12, §174).
- 제한된 `Any`는 API 응답의 복잡한 JSON을 위한 예외로 제안됐다. 허용 위치와 처리 의무를 정해야 한다 (§16).
- 단위 타입, 리터럴 접미사 `10i32`, 범위를 벗어난 연산 결과의 최근접 조상 타입 선택은 논의 중 나온 후보들이다 (§7, §138–141, §158). `10: Number` 리터럴 표기는 §158에서 철회했다.

## 미해결 문제

- 타입 값끼리의 비교에 `===`를 제공할지, `Integer32`와 `Integer` 외의 혼합 타입 비교를 어디까지 허용할지 미정이다.
- `is`를 성립시키는 사용자 정의 관계의 정확한 선언 문법, 결점 없는 초기화를 검증하는 방식, 합집합 구성 타입의 검사와 여러 변환을 연결하는 조건은 미정이다. `let` 초기화 밖에서 같은 관계를 어디까지 적용할지도 확인이 필요하다. 이전에 언급한 `Integer | Null`에 대한 `is PositiveInteger | Null`의 성공 경로는 현재 값으로 선언 타입을 좁히는 규칙의 근거로 사용하지 않는다.
- 상태에 의존하는 `is` 관계에서 가변 상태의 세부 허용 조건과 함수 효과를 외부에 표현하는 방법은 구현에 필요할 때 다시 검토한다.

- 타입 정의 비교에서 이름, 제약식, 기본값 및 상속이 각각 차지하는 역할. 합집합의 중복 제거와 중첩 보존의 정확한 범위. §153–154의 선택지는 첨부본에 없다.
- §162–163에서 0 방향 절삭을 선택했으나 질문이 빠져 있다. 적용 대상 연산을 확인해야 한다.
- 제한 타입의 산술 실패를 후속 처리기에 넘기는 방식은 §142에서 선호했고, §145에서는 `ConstraintViolationError`가 남을 수 있음을 받아들였다. 연산자별 처리 및 복구의 최종 선언 문법은 §141·§144의 예제 단계에 있다.
- 리터럴 타입에서 일반 타입으로 넘어가는 규칙과 일반 값의 명시적 변환 규칙의 경계. `Decimal`의 정밀도와 유리수 타입의 공개 이름.
- 수치 확대를 등록하는 문법과 이를 여러 단계에 걸쳐 연결하는 규칙, 가변 값 타입과 함수 타입에서의 확대는 미정이다.
