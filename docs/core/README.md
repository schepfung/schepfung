# Schepfung Core 기능 명세

이 문서는 부트스트랩 컴파일러가 지원하는 Core 기능의 범위를 정리한다. 정수 리터럴,
타입 추론, 모듈 등 전체 언어 설계는 [설계 문서](../design/types.md)에서 다룬다.

## Core 0.18 컴파일러 진단

컴파일 오류는 `줄:칸: error: 메시지`로 표시한다. 줄과 칸은 1부터 세며, 칸은 해당 줄의 바이트 인덱스에 1을 더한 값이다.
세미콜론을 기대하는 자리에 세미콜론이 없으면 직전 토큰 끝에 `expected ';'`를 표시한다.
[진단 예시와 기존 오류 코드](../../bootstrap/README.md#컴파일러-진단)

## Core 0.17 일반 변수와 확정 대입

[변수 선언 규칙](../design/memory.md#변수-선언과-초기화)을 일반 가변 및 불변 변수에 적용한다.
타입 주석이 없으면 `let n = 3;`은 불변이고 `hold n = 3;`은 `*Integer32`로 추론한다.
`let n: *Integer32 = 3;`과 `hold n: *Integer32 = 3;`은 모두 가변 선언이다.
`hold n: Integer32 = 3;`은 불변 타입을 명시했으므로 컴파일 오류다.

가변 선언은 명시적 타입과 함께 초기식을 생략할 수 있다. `if`와 `match` 분기, 값 스코프의 종료, 루프의 조건 실패와 `break`에서
다음 코드로 도달하는 경로가 모두 대입했을 때 초기화가 확정된다. 단락 평가의 오른쪽 식에서만 대입하는 경우에는
조건 결과에 따른 추가 상관관계를 추론하지 않는다. [Core 0.17 예제](../../examples/core0_17.schepf)

`GuardedMutable`은 [동적 제약 명세](../design/memory.md#동적-제약)에서 다루며, 부트스트랩에는 아직 구현되어 있지 않다.

## Core 0.16 값 스코프와 조건식

[`scope`와 `if` 분기 규칙](../design/syntax.md#if-표현식)을 지원한다. 값 스코프는 `yield`로 종료하거나 끝까지 실행해 `null`을 낸다. [Core 0.16 예제](../../examples/core0_16.schepf)는 일반 분기 블록의 바깥 `yield`와 명시적 분기 스코프의 안쪽 `yield`를 보여 준다.

부트스트랩에서 값 제어식은 변수 초기식, `return`·`yield`의 결과식, 값 `if`의 분기식, 결과를 버리는 문장에 쓸 수 있다. 값을 받는 `if`에는 `else`가 있어야 하며, 일반 분기 블록이 그 자리에서 끝까지 실행되는 경로는 거부한다. 일반 분기 블록에서 `yield`나 `return`으로 빠져나가는 경로는 허용한다.

결과 타입은 동일 타입, 주석으로 지정한 이름 있는 레코드 합집합, 또는 단일 값 타입과 `null`의 조합을 지원한다. `print`는 정수·불리언·`null`을 출력한다. 예제의 출력 접두어는 `Bytes`와 `writeByte`로 쓴다.

## 부트스트랩 컴파일러의 상수

부트스트랩의 [컴파일 시점 평가](../design/syntax.md#컴파일-시점-평가)는 부호 있는 정수 리터럴을 지원한다. 먼저 선언한 최상위 `let NAME = compile 정수;` 상수는 함수에서 직접 읽거나 고정 버퍼 용량으로 쓸 수 있다.

## Core 0.15 소스와 타입 분기

새 소스 파일은 `.schepf`를 사용한다. Core 0.15에서 도입한 `hold name: T;` 표기와
[`getType` 타입 분기](../design/syntax.md#gettype으로-타입-분기)는 [Core 0.15 예제](../../examples/core0_15.schepf)에서 실행할 수 있다.

부트스트랩 컴파일러의 `getType`은 레코드 합집합을 대상으로 한 독립 `match`와 변수 선언의
`match` 초기식에서 지원한다. 초기식에서 분기 밖으로 실행이 이어지는 경로는 `yield`로 값을 제공한다.
초기식의 타입을 생략하려면 `yield` 값의 타입이 같아야 한다. 서로 다른 구성 레코드를 낼 때는
변수에 이름 있는 합집합 타입을 주석으로 지정할 수 있다. 분기 안에서 좁혀진 구성 타입의 필드는 읽을 수 있다.
이 예제의 `hold`는 기본 타입을 주석에 적는 부트스트랩 표기를 사용한다. 현행 설계는 [변수 선언과 초기화](../design/memory.md#변수-선언과-초기화)에 있다.
Core 0.15의 초기화 검사는 서로 다른 제어 흐름에서의 첫 대입을 합쳐 판정하지 않았다.
Core 0.15 컴파일러는 Core 0.10–0.14의 비표준 `match` 구문을 거부한다.
[`match`의 세미콜론](../design/syntax.md#값을-내는-스코프의-세미콜론)은 현재 부트스트랩에서 검증한다.
값을 내는 `while`과 `for`는 설계 단계다.

## 타입과 내장 호출 한눈에 보기

### 타입

| 표기 | 값과 용도 |
| --- | --- |
| `Integer32` | 부호 있는 32비트 정수. 단일 바이트 리터럴 `b'A'`도 이 타입이다. |
| `Boolean` | `true`와 `false`. |
| `Bytes` | 불변 바이트열. `b"ABC"`로 만들고 `.length`와 인덱스로 읽는다. 인수와 반환값으로 쓸 수 있다. |
| `let name: *T`, `hold name: *T` | 명시적 가변 지역 변수 선언. `hold name = expr`로 가변 타입을 추론할 수도 있다. |
| `&*T` | 가변 레코드 `T`를 호출 동안 빌리는 함수 매개변수 타입. |
| `Buffer` | 고정 용량의 가변 정수 버퍼. 각 칸의 타입은 `Integer32`다. |
| `Buffer<T>` | 고정 용량의 가변 버퍼. `T`는 이름 있는 레코드 또는 레코드 합집합이다. |
| `&Buffer`, `&Buffer<T>` | 호출 동안 고정 용량 버퍼의 저장 공간을 명시적으로 빌리는 매개변수 타입. |
| `GrowBuffer<T>` | 길이가 0에서 시작하고 원소를 추가하면서 커지는 버퍼. |
| `&GrowBuffer<T>` | 호출 동안 가변 용량 버퍼를 빌린다. 추가된 원소와 길이는 호출자에게 보인다. |
| `let Name = record { ... };` | `Integer32`와 `Boolean` 필드를 가진 레코드 타입을 선언한다. 인수와 반환값으로 쓸 수 있다. |
| `let Name = A \| B;` | 서로 다른 레코드들을 구성 타입으로 갖는 이름 있는 합집합을 선언한다. 인수와 반환값으로 쓸 수 있다. |

`b"ABC"` 같은 고정 바이트열 리터럴은 `Bytes` 값이다.

### 내장 호출

| 호출 | 동작과 결과 |
| --- | --- |
| `print(value)` | 문장으로 사용한다. `Integer32` 또는 `Boolean`을 표준 출력에 줄바꿈과 함께 쓴다. |
| `buffer(N)` | 각 칸이 0인 `Buffer`를 만든다. |
| `buffer<T>(N)` | `T`가 레코드일 때 `Buffer<T>`를 만든다. 각 행의 정수 필드는 0, 불리언 필드는 `false`로 초기화된다. |
| `buffer<T>(N, initial)` | `T`가 레코드 합집합일 때 `Buffer<T>`를 만든다. 초기값을 한 번 평가하고 모든 행에 복사한다. |
| `growBuffer<T>()` | 빈 가변 용량 버퍼를 만든다. |
| `append(&values, value)` | 원소를 하나 추가하고 추가한 위치의 인덱스를 반환한다. |
| `appendBytes(&values, bytes)` | `Bytes` 값을 `GrowBuffer<Integer32>`에 추가하고 시작 인덱스를 반환한다. |
| `readByte()` | 표준 입력에서 한 바이트를 읽는다. 바이트는 0–255, 입력 끝은 −1, 실패는 −2다. |
| `writeByte(byte)` | 표준 출력에 한 바이트를 쓴다. 성공하면 0, 실패하거나 값이 범위 밖이면 −2다. |
| `writeErrorByte(byte)` | 표준 오류에 한 바이트를 쓴다. 반환 규칙은 `writeByte`와 같다. |
| `copyBytes(&cells, start, b"…")` | `Buffer`에 바이트열을 복사하고 다음 인덱스를 반환한다. |
| `fail();` | 문장으로 사용한다. 실행을 종료 상태 1로 끝낸다. |

## 스칼라 연산과 제어 흐름

- `Integer32`는 부호 있는 32비트 정수다. `+`, `-`, `*`의 결과는 32비트 범위에서
  순환한다. `<`, `<=`, `>`, `>=`는 부호 있는 비교이며 결과는 `Boolean`이다.
- `Boolean`은 `true`와 `false`를 갖는다. `!`는 논리 부정이고, `&&`와 `||`는
  오른쪽 식을 평가하지 않고 결과를 정할 수 있다. `print`는 `Integer32`와 `Boolean`을
  줄바꿈과 함께 출력한다.
- `let`은 지역 이름을 선언한다. `let n: *Integer32 = 0;`으로 가변 정수 변수를
  만들고, `n = 1`로 값을 갱신한다. 대입식은 쓴 값을 반환한다.
- 최상위 `let name = function(...): Type { ... };`은 직접 호출할 수 있는 함수를
  선언한다. 스칼라, 바이트열, 레코드, 레코드 합집합과 버퍼는 값 인수로 전달한다.
  함수는 `Integer32`, `Boolean`, 레코드, 레코드 합집합, `Bytes`를 값으로 반환할 수 있다.
  [함수 인수의 복사와 빌리기](#함수-인수의-복사와-빌리기) · [함수의 값 반환](#함수의-값-반환)
- 문장형 `if`·`else`와 `while`은 `Boolean` 조건을 받는다. 값 없는 `break;`와
  `continue;`는 가장 가까운 반복문을 종료하거나 그 반복문의 조건 검사로 돌아간다.

## 정수 버퍼와 바이트 입출력

- `let cells = buffer(N);`은 고정 용량 `Buffer`를 만든다. `N`은 1부터
  1,048,576까지의 정수 리터럴이다. 선언을 실행할 때 모든 `Integer32` 칸은 0으로
  초기화된다.
- `cells[i]`와 `cells[i] = value`는 0부터 시작하는 인덱스로 읽고 쓴다. 음수
  인덱스나 용량 이상의 인덱스를 사용하면 실행이 종료 상태 1로 끝난다.
- 함수의 `Buffer` 매개변수는 호출자와 독립된 버퍼를 받는다. 저장 공간을
  공유하려면 매개변수를 `&Buffer`로 선언하고 호출 시 `&cells`로 전달한다.
- `readByte()`는 표준 입력에서 바이트를 읽고 0–255를 반환한다. 입력 끝은 `-1`,
  실패는 `-2`다. `writeByte`와 `writeErrorByte`는 각각 표준 출력과 표준 오류에
  바이트를 쓰고, 성공하면 `0`, 범위 밖 입력이나 쓰기 실패면 `-2`를 반환한다.
  `fail();`은 실행을 종료 상태 1로 끝낸다.

## 정수 비교·나눗셈과 바이트 리터럴

- `Integer32`의 `==`와 `!=`는 `Boolean`을 반환하며, 나머지 정수 비교와
  우선순위가 같다.
- `Integer32`의 `/`와 `%`는 `*`와 우선순위가 같고 왼쪽부터 결합한다. 몫은 0
  방향으로 버리고, 0이 아닌 나머지는 피제수와 부호가 같다. 0으로 나누면 실행이
  종료 상태 1로 끝난다. `-2147483648 / -1`은 `-2147483648`로 순환하며
  `-2147483648 % -1`은 0이다.
- `b'A'`는 바이트 하나를 담은 `Integer32` 값 65다. `b"ABC"`는 불변
  `Bytes` 값이다. [바이트열 값](#바이트열-값)
  두 리터럴은 출력 가능한 ASCII와 다음 이스케이프를 지원한다.

  | 이스케이프 | 값 |
  | --- | --- |
  | `\0`, `\n`, `\r`, `\t` | NUL, LF, CR, 탭 |
  | `\\`, `\'`, `\"` | 역슬래시, 작은따옴표, 큰따옴표 |
  | `\xNN` | 두 자리 16진수로 지정한 바이트 |

- `copyBytes`는 스칼라 `Buffer`의 각 칸에 바이트 하나를 복사하고 다음 인덱스를
  반환한다. 전체 범위를 쓰기 전에 검사한다. 범위 위반은 종료 상태 1이고, 빈
  바이트열은 버퍼 끝 위치에도 복사할 수 있다.

## 레코드와 레코드 버퍼

### 레코드

```schepfung
let Entry = record {
    count: Integer32;
    readyFlag: Boolean;
};

let entry = Entry { readyFlag: true, count: 41 };
print(entry.count);      // 41
print(entry.readyFlag);  // true
```

- 최상위 `let Name = record { ... };`은 이름으로 구분되는 레코드 타입을 선언한다.
  타입은 사용하기 전에 선언한다. 하나 이상의 필드가 필요하고, 각 필드 이름은
  고유해야 한다. 필드 타입은 `Integer32` 또는 `Boolean`이다.
- 같은 순서와 타입의 필드를 가진 두 선언도 서로 다른 레코드 타입이다.
  생성식에는 선언된 필드가 각각 한 번씩 있어야 한다. 필드 초기화 식은
  생성식에 적힌 순서대로 평가되며, 각 결과의 타입은 선언과 일치해야 한다.
- `entry.count`는 이름으로 필드를 읽는다. 레코드 값은 불변 지역 이름으로 보관할 수
  있다. 가변 지역 변수에 저장하거나 함수 호출에 그 저장 공간을 빌려줄 수도 있다.
  [가변 레코드와 빌리기](#가변-레코드와-빌리기)

### 고정 용량 레코드 버퍼

```schepfung
let revise = function(rows: &Buffer<Entry>): Integer32 {
    rows[0] = Entry { count: rows[0].count + 1, readyFlag: true };
    return rows[0].count;
};

let rows = buffer<Entry>(2);
rows[0] = Entry { count: 41, readyFlag: false };
let snapshot = rows[0];

revise(&rows);
print(rows[0].count);  // 42
print(snapshot.count); // 41
```

- `buffer<Entry>(N)`은 고정 용량 레코드 버퍼다. `N)은 양의 정수 리터럴이며,
  한 버퍼의 `N × 필드 수`는 1,048,576 이하여야 한다. 버퍼 선언을 실행할 때
  각 행의 정수 필드는 `0`, 불리언 필드는 `false`로 초기화한다.
- `rows[i]`는 레코드 값을 복사해 읽는다. `rows[i] = entry`는 선언된 타입이
  일치하는 값으로 행 전체를 교체하고, 그 값을 반환한다. 인덱스 범위는
  `0 <= i < N`이며, 읽기나 쓰기에서 벗어나면 종료 상태 1로 끝난다.
- `Buffer<Entry>` 매개변수는 각 행을 복사한 독립 버퍼를 받는다. `&Buffer<Entry>`
  매개변수에는 호출에서 `&rows`로 같은 버퍼를 빌려줄 수 있다. 버퍼를 별도 지역
  이름에 복사하거나 함수에서 반환하는 구문은 지원하지 않는다. 행을 읽어 얻은
  레코드 값은 이후 버퍼 갱신의 영향을 받지 않는다.

[실행 예제](../../examples/core0_9.sch) · [부트스트랩 재현](../../bootstrap/README.md)

## 레코드 합집합과 합집합 버퍼

### 합집합 선언과 `match`

아래 예시는 Core 0.10–0.14에서 사용한 비표준 표기다. 현재 표준은 [`getType`으로 타입 분기](../design/syntax.md#gettype으로-타입-분기)를 따른다.

```schepfung
let Empty = record { reserved: Integer32; };
let Item = record { value: Integer32; };
let Row = Empty | Item;

let row: Row = Item { value: 42 };
match row {
    Empty(empty) { print(empty.reserved); }
    Item(item) { print(item.value); }
}
```

- 최상위 `let Name = A | B;`는 앞서 선언한 서로 다른 레코드 두 개 이상으로
  구성된 이름 있는 합집합을 선언한다. 구성 타입은 선언 이름으로 구분한다.
- `let value: Name = expr;`에서 `expr`은 해당 합집합 값이거나 구성 레코드 값일
  수 있다. 구성 레코드 값은 이름과 필드 값을 보존한 채 합집합에 담긴다.
- 문장형 `match expr { Record(binding) { ... } ... }`는 합집합 식을 한 번 평가하고
  실제 구성 레코드에 해당하는 본문을 실행한다. 바인딩은 해당 본문에서만 유효하며
  그 레코드의 타입을 갖는다.
- 모든 구성 타입에 정확히 한 분기가 필요하다. 누락, 중복, 합집합에 속하지 않는
  타입의 분기, 합집합 값에서 분기 없이 직접 필드를 읽는 식은 컴파일 오류다.

### 초기값이 있는 합집합 버퍼

```schepfung
let rows = buffer<Row>(2, Empty { reserved: 0 });
rows[1] = Item { value: 42 };
```

- `buffer<Name>(N, initial)`은 양의 정수 리터럴인 용량과 초기값 하나를 받는다.
  초기값은 합집합 값 또는 구성 레코드 값이어야 한다. 선언을 실행할 때 한 번
  평가해서 모든 행에 값으로 복사한다.
- 행의 인덱스는 0부터 시작한다. 읽으면 합집합 값의 복사본을 얻고, 쓸 때는
  같은 합집합 값 또는 구성 레코드 값으로 행 전체를 교체한다. 허용 범위를
  벗어난 인덱스는 종료 상태 1로 끝난다.
- `Buffer<Name>` 매개변수에는 독립 복사본을 전달하고, `&Buffer<Name>`에는
  호출 동안 같은 버퍼를 빌려준다. 값의 실제 레코드 종류와 필드는 복사,
  빌리기, 읽기, 대입을 거쳐도 유지된다. 합집합 버퍼의 저장 한도는
  1,048,576칸이다. 한 행은 구성 레코드 중 가장 많은 필드 수에 태그 한 칸을 더한
  크기를 사용한다.

[실행 예제](../../examples/core0_10.sch)


## 가변 레코드와 빌리기

```schepfung
let Counter = record {
    count: Integer32;
    readyFlag: Boolean;
};

let advance = function(counter: &*Counter): Integer32 {
    (*counter).count = (*counter).count + 1;
    (*counter).readyFlag = true;
    return (*counter).count;
};

let counter: *Counter = Counter { count: 41, readyFlag: false };
let snapshot = counter;
advance(&counter);
print(counter.count);      // 42
print(counter.readyFlag);  // true
print(snapshot.count);     // 41
```

- `let name: *T = value;`는 이름 있는 레코드 `T`의 가변 지역 저장 공간을 선언한다.
  선언을 실행할 때 같은 타입의 값으로 초기화한다. 레코드를 읽어 얻은 값은
  복사본이므로 이후 필드 갱신의 영향을 받지 않는다.
- `name.field = value`는 가변 레코드에서 지정한 필드만 갱신하고 쓴 값을 반환한다.
  존재하는 필드에 선언 타입과 일치하는 값을 대입해야 한다. `name = value`는 같은
  타입의 레코드로 전체 값을 교체한다.
- `&name`은 가변 레코드 지역 변수의 저장 공간을 `&*T` 매개변수에 빌려준다.
  함수는 `*parameter`로 값을 읽거나 교체하고, `(*parameter).field`로 필드를 읽거나
  쓸 수 있다. 이 변경은 호출자에게도 보인다.
- 빌린 매개변수를 같은 타입을 받는 다른 직접 호출에 전달할 수 있다. 참조를 지역
  변수에 저장하거나 함수에서 반환하는 구문은 지원하지 않는다. `&`의 대상은 가변
  레코드 지역 변수여야 하며, 불변 값, 임시값, 버퍼 행이나 필드에는 사용할 수 없다.

[실행 예제](../../examples/core0_11.sch)


## 함수 인수의 복사와 빌리기

- 인수 식을 왼쪽에서 오른쪽으로 평가하고, 일반 매개변수마다 새 바인딩에 값을
  복사한다. 스칼라, 레코드, 레코드 합집합의 값은 독립적으로 전달한다.
- 일반 `Buffer` 및 `Buffer<T>` 인수는 용량과 모든 행을 독립 저장 공간으로
  복사한다. 복사는 해당 인수를 평가할 때 완료되므로 뒤쪽 인수에서 원본을
  수정해도 먼저 만든 복사본에는 반영되지 않는다. 버퍼 복사본은 호출이 끝날 때
  회수한다.
- 같은 버퍼를 사용하려면 매개변수를 `&Buffer` 또는 `&Buffer<T>`로 선언하고
  호출에서 `&name`을 전달한다. 함수가 빌린 버퍼를 다시 빌려줄 때도
  `&name`을 쓴다. 가변 레코드의 `&*T` 빌리기는 기존 방식대로 동작한다.
- 가변 용량 버퍼에도 같은 복사와 명시적 빌리기 규칙이 적용된다.
- 참조 카운팅은 사용하지 않는다. 버퍼와 레코드의 빌린 참조는 호출을 벗어나
  저장하거나 반환할 수 없다.

[복사와 명시적 빌리기 예제](../../examples/value_arguments.sch)


## 가변 용량 버퍼

```schepfung
let bytes = growBuffer<Integer32>();
print(bytes.length);                // 0
print(appendBytes(&bytes, b"AB"));   // 0
print(append(&bytes, b'C'));         // 2
print(bytes.length);                // 3
print(bytes[2]);                     // 67
```

- `let values = growBuffer<T>();`는 빈 버퍼를 지역 스코프에 만든다.
  `T`는 `Integer32`, 이름 있는 레코드 또는 이름 있는 레코드 합집합이다.
- `values.length`는 현재 원소 수를 나타내는 읽기 전용 `Integer32`다.
  (0 <= i < values.length)인 `values[i]`는 해당 값을 읽거나 교체한다.
  범위를 벗어난 접근은 종료 상태 1로 끝난다. 저장 공간을 늘려도 기존 인덱스와
  값은 유지된다.
- `append(&values, value)`는 원소 하나를 추가한다. 합집합 버퍼는 구성 레코드
  값도 받는다. `appendBytes(&values, bytes)`는 `GrowBuffer<Integer32>`에
  `Bytes` 값의 바이트를 순서대로 추가한다. 두 호출 모두 추가 전 길이를 반환한다.
  빈 바이트열은 길이를 바꾸지 않는다.
- 일반 `GrowBuffer<T>` 인수는 해당 인수를 평가할 때 원소를 독립 복사한다.
  `&GrowBuffer<T>` 매개변수에 `&values`를 넘기면 원소 수정과 길이 변경이
  호출자에게 보인다.
- 버퍼는 선언된 스코프가 소유한다. 정상 종료, `return`, `break`, `continue`로
  소유 스코프를 벗어나면 그 저장 공간을 해제한다. 호출을 위해 복사한 버퍼의
  수명은 호출이 끝날 때까지다. 메모리를 확보할 수 없거나 길이가
  `Integer32` 범위를 벗어나면 종료 상태 1로 끝난다.

[실행 예제](../../examples/core0_12.sch)


## 바이트열 값

```schepfung
let writePayload = function(output: &GrowBuffer<Integer32>, payload: Bytes): Integer32 {
    appendBytes(&output, payload);
    return payload.length;
};

let output = growBuffer<Integer32>();
let payload: Bytes = b"\0\xFF";
print(writePayload(&output, payload)); // 2
print(output[0]);                     // 0
print(output[1]);                     // 255
```

- `b"..."` 리터럴은 불변 `Bytes` 값이다. `b""`의 길이는 0이다. 리터럴의
  ASCII 문자와 이스케이프는 그대로 바이트로 해석하며, NUL도 다른 바이트처럼 포함한다.
- `.length`는 바이트 수를 반환한다. `payload[i]`는 0부터 센 위치의 바이트를
  `Integer32` 값 0–255로 반환한다. 음수 또는 길이 이상의 인덱스는 종료 상태
  1로 끝난다. 바이트 인덱스와 길이에 대입하는 식은 컴파일 오류다.
- `Bytes` 값은 지역 변수에 보관하고 함수에 전달하거나 반환할 수 있다.
  매개변수에는 독립된 값 바인딩이 생긴다. 구현은 불변 리터럴 저장 공간을
  공유할 수 있으며 참조 카운팅을 사용하지 않는다.
- `appendBytes(&output, payload)`는 `Bytes` 리터럴이나 변수의 바이트를
  `GrowBuffer<Integer32>` 끝에 추가하고, 추가 직전의 길이를 반환한다.

[실행 예제](../../examples/core0_13.sch)


## 함수의 값 반환

```schepfung
let Number = record { value: Integer32; };
let Empty = record { reserved: Integer32; };
let Result = Number | Empty;

let lookup = function(foundFlag: Boolean): Result {
    if foundFlag { return Number { value: 42 }; }
    return Empty { reserved: 0 };
};

match lookup(true) {
    Number(number) { print(number.value); } // 42
    Empty(empty) { print(empty.reserved); }
}
```

- 이름 있는 레코드를 반환하는 함수의 `return` 식은 선언된 레코드 타입과 일치해야
  한다. 호출 결과는 독립된 레코드 값이며, 필드를 바로 읽을 수 있다.
- 레코드 합집합을 반환하는 함수는 같은 합집합 값이나 구성 레코드 값을 반환할 수
  있다. 구성 레코드의 종류와 필드는 호출 결과에 보존되며 `match`로 읽을 수 있다.
- `Bytes` 반환값은 지역 변수에 보관하거나, 인덱싱·`.length`·`appendBytes`에
  바로 사용할 수 있다. 불변 리터럴 저장 공간은 인수 전달과 마찬가지로 공유할 수 있다.
- 반환식의 타입과 반환 경로는 컴파일 시점에 검사한다. 버퍼와 빌린 참조는 반환
  타입으로 선언할 수 없다.

[실행 예제](../../examples/core0_14.sch)
