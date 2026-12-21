# Schepfung Core 기능 명세

부트스트랩 컴파일러에서 사용할 수 있는 기능을 주제별로 정리한다. 소스 확장자는 `.schepf`다. 전체
언어 설계는 [설계 문서](../design/types.md)에서 다룬다. 이 문서에 연결된 과거 버전 예제는 해당
버전의 구문을 지원하는 컴파일러로 실행할 수 있다.

[Core 1.0 기능 명세 초안](1.0.md)은 다음 목표와 출시 판정 기준을 정리한다.

## 문장 종결

Core 0.25.2는 [문장과 세미콜론 규칙](../design/syntax.md#값을-내는-스코프의-세미콜론)을 적용한다.
[실행 예제](../../examples/core0_25_2.schepf)

## 컴파일러 진단

컴파일 오류는 `줄:칸: error: 메시지`로 표시한다. 줄과 칸은 1부터 세며, 칸은 해당 줄의 바이트
인덱스에 1을 더한 값이다. 세미콜론을 기대하는 자리에 세미콜론이 없으면 직전 토큰 끝에
`expected ';'`를 표시한다. [진단 예시](../../bootstrap/README.md#컴파일러-진단)

## 일반 변수와 확정 대입

[변수 선언 규칙](../design/memory.md#변수-선언과-초기화)을 일반 가변 및 불변 변수에 적용한다. 타입
주석이 없으면 `let n = 3;`은 불변이고 `hold n = 3;`은 `*Integer32`로 추론한다.
`let n: *Integer32 = 3;`과 `hold n: *Integer32 = 3;`은 모두 가변 선언이다.
`hold n: Integer32 = 3;`은 불변 타입을 명시했으므로 컴파일 오류다.

가변 선언은 명시적 타입과 함께 초기식을 생략할 수 있다. `if`와 `match` 분기, 값 스코프의 종료,
루프의 조건 실패와 `break`에서 다음 코드로 도달하는 경로가 모두 대입했을 때 초기화가 확정된다. 단락
평가의 오른쪽 식에서만 대입하는 경우에는 조건 결과에 따른 추가 상관관계를 추론하지 않는다.
[변수 선언 예제](../../examples/core0_17.schepf)

## 값 스코프와 조건식

[`scope`와 `if` 분기 규칙](../design/syntax.md#if-표현식)에 따라 실행한다. `scope`는 `yield`로
종료하거나 끝까지 실행해 `null`을 낸다. `if`는 선택한 분기만 평가한다. 분기 안의 `yield`는 가장
가까운 값 스코프를 종료한다.

`if`, `match`, `scope`, `while`은 함수 인수, 연산 피연산자, 변수 초기식, `return`·`yield`의
결과식으로 쓸 수 있다. 이들 표현식을 포함하는 문장은 바깥 문장의 종결 규칙을 따른다.
[세미콜론 규칙](../design/syntax.md#값을-내는-스코프의-세미콜론)

```schepfung
let readyFlag = true;
print(if readyFlag 1 else 0);
print(10 + (scope { yield 2; }));
```

예상 출력은 `1`과 `12`다. 결과 타입은 동일 타입, 타입 문맥에 이름이 지정된 레코드 합집합, 또는 단일
값 타입과 `null`의 조합을 지원한다. [표현식 조합 예제](../../examples/core0_19.schepf)

## 컴파일 시점 평가

[`compile`](../design/syntax.md#컴파일-시점-평가)은 산술과 비교, 상수 참조, 함수 호출, `if`,
`match`, `scope`를 평가한다. 함수나 스코프 내부의 임시 가변 변수와 버퍼도 사용할 수 있다. 런타임으로
전달할 수 있는 결과는 `Integer32`, `Boolean`, `null`, `Bytes`, 레코드, 이름 있는 레코드 합집합이다.
먼저 선언한 최상위 정수 상수는 고정 버퍼 용량으로 사용할 수 있다.

`let name = compile function(...): T { ... };`은 이름 있는 컴파일 시점 전용 함수를 선언한다. 런타임
코드에서 이 함수를 호출할 때는 호출을 `compile` 식 안에 둔다. 컴파일 시점 평가 중에는 일반 함수와
컴파일 시점 전용 함수를 모두 호출할 수 있다.

선택한 분기만 평가하고 `&&`와 `||`는 단락 평가한다. 실행 중 입력과 출력을 실제로 요구하는 경로,
0으로 나누는 경로, 평가 한도를 넘는 계산은 컴파일 오류다.
[컴파일 시점 평가 예제](../../examples/core0_20.schepf)

## 타입과 내장 호출 한눈에 보기

### 타입

| 표기                            | 값과 용도                                                                                          |
| ------------------------------- | -------------------------------------------------------------------------------------------------- |
| `Integer32`                     | 부호 있는 32비트 정수. 단일 바이트 리터럴 `b'A'`도 이 타입이다.                                    |
| `Boolean`                       | `true`와 `false`.                                                                                  |
| `Bytes`                         | 불변 바이트열. `b"ABC"`로 만들고 `.length`와 인덱스로 읽는다. 인수와 반환값으로 쓸 수 있다.        |
| `String`                        | UTF-8 문자열 값. 인수와 반환값으로 쓸 수 있다.                                                     |
| `let name: *T`, `hold name: *T` | 명시적 가변 지역 변수 선언. `hold name = expr`로 가변 타입을 추론할 수도 있다.                     |
| `&*T`                           | 가변 레코드 `T`를 호출 동안 빌리는 함수 매개변수 타입.                                             |
| `Buffer`                        | 고정 용량의 가변 정수 버퍼. 각 칸의 타입은 `Integer32`다.                                          |
| `Buffer<T>`                     | 고정 용량의 가변 버퍼. `T`는 이름 있는 레코드 또는 레코드 합집합이다.                              |
| `&Buffer`, `&Buffer<T>`         | 호출 동안 고정 용량 버퍼의 저장 공간을 명시적으로 빌리는 매개변수 타입.                            |
| `GrowBuffer<T>`                 | 길이가 0에서 시작하고 원소를 추가하면서 커지는 버퍼.                                               |
| `&GrowBuffer<T>`                | 호출 동안 가변 용량 버퍼를 빌린다. 추가된 원소와 길이는 호출자에게 보인다.                         |
| `let Name = record { ... };`    | `Integer32`와 `Boolean` 필드를 가진 레코드 타입을 선언한다. 인수와 반환값으로 쓸 수 있다.          |
| `let Name = A \| B;`            | 서로 다른 레코드들을 구성 타입으로 갖는 이름 있는 합집합을 선언한다. 인수와 반환값으로 쓸 수 있다. |

`b"ABC"` 같은 고정 바이트열 리터럴은 `Bytes` 값이다.

### 내장 호출

| 호출                             | 동작과 결과                                                                                        |
| -------------------------------- | -------------------------------------------------------------------------------------------------- |
| `print(value)`                   | `Integer32`, `Boolean` 또는 `null`을 표준 출력에 줄바꿈과 함께 쓰고 `null`을 반환한다.             |
| `buffer(N)`                      | 각 칸이 0인 `Buffer`를 만든다.                                                                     |
| `buffer<T>(N)`                   | `T`가 레코드일 때 `Buffer<T>`를 만든다. 각 행의 정수 필드는 0, 불리언 필드는 `false`로 초기화된다. |
| `buffer<T>(N, initial)`          | `T`가 레코드 합집합일 때 `Buffer<T>`를 만든다. 초기값을 한 번 평가하고 모든 행에 복사한다.         |
| `growBuffer<T>()`                | 빈 가변 용량 버퍼를 만든다.                                                                        |
| `append(&values, value)`         | 원소를 하나 추가하고 추가한 위치의 인덱스를 반환한다.                                              |
| `appendBytes(&values, bytes)`    | `Bytes` 값을 `GrowBuffer<Integer32>`에 추가하고 시작 인덱스를 반환한다.                            |
| `readByte()`                     | 표준 입력에서 한 바이트를 읽는다. 반환 타입은 `(Integer32 \| Null) ! ReadError`다.                 |
| `writeByte(byte)`                | 표준 출력에 한 바이트를 쓴다. 성공하면 0, 실패하거나 값이 범위 밖이면 −2다.                        |
| `writeErrorByte(byte)`           | 표준 오류에 한 바이트를 쓴다. 반환 규칙은 `writeByte`와 같다.                                      |
| `copyBytes(&cells, start, b"…")` | `Buffer`에 바이트열을 복사하고 다음 인덱스를 반환한다.                                             |
| `quit;`, `quit 상태;`            | 실행을 종료한다. 기본 상태는 0이며, 상태 식은 `Byte`다.                                            |

## 스칼라 연산과 제어 흐름

`if`의 분기를 `else if`로 연결하면 앞 조건이 거짓일 때만 다음 조건을 평가한다.

- `Integer32`는 부호 있는 32비트 정수다. `+`, `-`, `*`의 결과는 32비트 범위에서 순환한다. `<`, `<=`,
  `>`, `>=`는 부호 있는 비교이며 결과는 `Boolean`이다.
- `Boolean`은 `true`와 `false`를 갖는다. `!`는 논리 부정이고, `&&`와 `||`는 오른쪽 식을 평가하지
  않고 결과를 정할 수 있다. `print`는 `Integer32`, `Boolean`, `null`을 줄바꿈과 함께 출력한다.
- `let`은 지역 이름을 선언한다. `let n: *Integer32 = 0;`으로 가변 정수 변수를 만들고, `n = 1`로 값을
  갱신한다. 대입식은 쓴 값을 반환한다.
- 최상위 `let name = function(...): Type { ... };`은 직접 호출할 수 있는 함수를 선언한다. 스칼라,
  바이트열, 레코드, 레코드 합집합과 버퍼는 값 인수로 전달한다. 함수는 `Integer32`, `Boolean`,
  레코드, 레코드 합집합, `Bytes`를 값으로 반환할 수 있다.
  [함수 인수의 복사와 빌리기](#함수-인수의-복사와-빌리기) · [함수의 값 반환](#함수의-값-반환)
- `if`와 `while`은 `Boolean` 조건을 받는다. 값 없는 `break;`와 `continue;`는 가장 가까운 반복문을
  종료하거나 그 반복문의 조건 검사로 돌아간다. `for`와 값을 전달하는 `break 식`은
  [언어 설계](../design/syntax.md#값을-내는-반복문)에 정의되어 있다.

## 정수 버퍼와 바이트 입출력

- `let cells = buffer(N);`은 고정 용량 `Buffer`를 만든다. `N`은 1부터 1,048,576까지의 정수
  리터럴이다. 선언을 실행할 때 모든 `Integer32` 칸은 0으로 초기화된다.
- `cells[i]`와 `cells[i] = value`는 0부터 시작하는 인덱스로 읽고 쓴다. 음수 인덱스나 용량 이상의
  인덱스를 사용하면 실행이 종료 상태 1로 끝난다.
- 함수의 `Buffer` 매개변수는 호출자와 독립된 버퍼를 받는다. 저장 공간을 공유하려면 매개변수를
  `&Buffer`로 선언하고 호출 시 `&cells`로 전달한다.
- Core 0.23의 `readByte()`는 성공하면 0–255의 `Integer32`를 반환하고, 입력이 끝나면 `null`, 읽기가
  실패하면 `ReadError`를 반환한다. 결과를 그대로 저장하거나 같은 타입의 인수와 반환값으로 전달할 수
  있다. `match getType`은 `Integer32`, `Null`, `ReadError` 분기를 각각 한 번씩 요구하며, 분기 안에서
  대상 변수의 값 타입을 선택한다. [실행 예제](../../examples/core0_23.schepf) ·
  [결정 근거](../design/source-review.md#core-023의-기존-입력-호출)
- `writeByte`와 `writeErrorByte`는 각각 표준 출력과 표준 오류에 바이트를 쓰고, 성공하면 `0`, 범위 밖
  입력이나 쓰기 실패면 `-2`를 반환한다. 실패 경로를 종료 상태 1로 끝내려면 `quit 1;`을 사용한다.

## 정수 비교·나눗셈과 바이트 리터럴

- Core 0.24의 `Integer32` 비교는 `==`, `!==`, `<`, `<=`, `>`, `>=`, `!<`, `!<=`, `!>`, `!>=`를
  지원한다. 모두 `Boolean`을 반환하며 같은 우선순위에서 왼쪽부터 결합한다. 두 `Boolean` 값에는 `==`,
  `!==`를 사용할 수 있다. `!&&`, `!||`는 각각 `&&`, `||`와 같은 우선순위와 단락 평가 규칙을 따른다.
  이전 Core의 `!=`는 `!==`로 바꿔야 한다. [연산자 명세](../design/syntax.md#연산자)
- `Integer32`의 `/`와 `%`는 `*`와 우선순위가 같고 왼쪽부터 결합한다. 몫은 0 방향으로 버리고, 0이
  아닌 나머지는 피제수와 부호가 같다. 0으로 나누면 실행이 종료 상태 1로 끝난다. `-2147483648 / -1`은
  `-2147483648`로 순환하며 `-2147483648 % -1`은 0이다.
- `b'A'`는 바이트 하나를 담은 `Integer32` 값 65다. `b"ABC"`는 불변 `Bytes` 값이다.
  [바이트열 값](#바이트열-값) 두 리터럴은 출력 가능한 ASCII와 다음 이스케이프를 지원한다.

  | 이스케이프             | 값                             |
  | ---------------------- | ------------------------------ |
  | `\0`, `\n`, `\r`, `\t` | NUL, LF, CR, 탭                |
  | `\\`, `\'`, `\"`       | 역슬래시, 작은따옴표, 큰따옴표 |
  | `\xNN`                 | 두 자리 16진수로 지정한 바이트 |

- `copyBytes`는 스칼라 `Buffer`의 각 칸에 바이트 하나를 복사하고 다음 인덱스를 반환한다. 전체 범위를
  쓰기 전에 검사한다. 범위 위반은 종료 상태 1이고, 빈 바이트열은 버퍼 끝 위치에도 복사할 수 있다.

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

- 최상위 `let Name = record { ... };`은 이름으로 구분되는 레코드 타입을 선언한다. 타입은 사용하기
  전에 선언한다. 하나 이상의 필드가 필요하고, 각 필드 이름은 고유해야 한다. 필드 타입은 `Integer32`
  또는 `Boolean`이다.
- 같은 순서와 타입의 필드를 가진 두 선언도 서로 다른 레코드 타입이다. 생성식에는 선언된 필드가 각각
  한 번씩 있어야 한다. 필드 초기화 식은 생성식에 적힌 순서대로 평가되며, 각 결과의 타입은 선언과
  일치해야 한다.
- `entry.count`는 이름으로 필드를 읽는다. 레코드 값은 불변 지역 이름으로 보관할 수 있다. 가변 지역
  변수에 저장하거나 함수 호출에 그 저장 공간을 빌려줄 수도 있다.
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

- `buffer<Entry>(N)`은 고정 용량 레코드 버퍼다. `N`은 양의 정수 리터럴 또는 상수이며, 한 버퍼의
  `N × 필드 수`는 1,048,576 이하여야 한다. 버퍼 선언을 실행할 때 각 행의 정수 필드는 `0`, 불리언
  필드는 `false`로 초기화한다.
- `rows[i]`는 레코드 값을 복사해 읽는다. `rows[i] = entry`는 선언된 타입이 일치하는 값으로 행 전체를
  교체하고, 그 값을 반환한다. 인덱스 범위는 `0 <= i < N`이며, 읽기나 쓰기에서 벗어나면 종료 상태 1로
  끝난다.
- `Buffer<Entry>` 매개변수는 각 행을 복사한 독립 버퍼를 받는다. `&Buffer<Entry>` 매개변수에는
  호출에서 `&rows`로 같은 버퍼를 빌려줄 수 있다. 버퍼를 별도 지역 이름에 복사하거나 함수에서
  반환하는 구문은 지원하지 않는다. 행을 읽어 얻은 레코드 값은 이후 버퍼 갱신의 영향을 받지 않는다.

## 레코드 합집합과 합집합 버퍼

### 합집합 선언과 `match`

[`getType` 타입 분기](../design/syntax.md#gettype으로-타입-분기)는 레코드 합집합의 실제 구성 타입을
검사한다. 다음 예는 `42`를 출력한다.

```schepfung
let Empty = record { reserved: Integer32; };
let Item = record { value: Integer32; };
let Row = Empty | Item;

let row: Row = Item { value: 42 };
print(match getType(row) {
    Empty { yield row.reserved; },
    Item { yield row.value; },
});
```

- 최상위 `let Name = A | B;`는 앞서 선언한 서로 다른 레코드 두 개 이상으로 구성된 이름 있는 합집합을
  선언한다. 구성 타입은 선언 이름으로 구분한다.
- `let value: Name = expr;`에서 `expr`은 해당 합집합 값이거나 구성 레코드 값일 수 있다. 구성 레코드
  값은 이름과 필드 값을 보존한 채 합집합에 담긴다.
- `match getType(...)`은 합집합 식을 한 번 평가하고 실제 구성 레코드에 해당하는 분기만 실행한다.
  분기에서는 검사한 변수의 구성 타입 필드를 읽을 수 있다. `getType(let name = expr)`에서 선언한
  이름은 분기 안에서만 유효하다.
- 값을 사용하는 `match`는 바깥으로 실행이 이어지는 경로마다 `yield`로 결과를 낸다.
- 모든 구성 타입에 정확히 한 분기가 필요하다. 누락, 중복, 합집합에 속하지 않는 타입의 분기, 합집합
  값에서 분기 없이 직접 필드를 읽는 식은 컴파일 오류다.

### 초기값이 있는 합집합 버퍼

```schepfung
let rows = buffer<Row>(2, Empty { reserved: 0 });
rows[1] = Item { value: 42 };
```

- `buffer<Name>(N, initial)`은 양의 정수 리터럴 또는 상수로 용량을 지정하고 초기값 하나를 받는다.
  초기값은 합집합 값 또는 구성 레코드 값이어야 한다. 선언을 실행할 때 한 번 평가해서 모든 행에
  값으로 복사한다.
- 행의 인덱스는 0부터 시작한다. 읽으면 합집합 값의 복사본을 얻고, 쓸 때는 같은 합집합 값 또는 구성
  레코드 값으로 행 전체를 교체한다. 허용 범위를 벗어난 인덱스는 종료 상태 1로 끝난다.
- `Buffer<Name>` 매개변수에는 독립 복사본을 전달하고, `&Buffer<Name>`에는 호출 동안 같은 버퍼를
  빌려준다. 값의 실제 레코드 종류와 필드는 복사, 빌리기, 읽기, 대입을 거쳐도 유지된다. 합집합 버퍼의
  저장 한도는 1,048,576칸이다. 한 행은 구성 레코드 중 가장 많은 필드 수에 태그 한 칸을 더한 크기를
  사용한다.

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

- `let name: *T = value;`는 이름 있는 레코드 `T`의 가변 지역 저장 공간을 선언한다. 선언을 실행할 때
  같은 타입의 값으로 초기화한다. 레코드를 읽어 얻은 값은 복사본이므로 이후 필드 갱신의 영향을 받지
  않는다.
- `name.field = value`는 가변 레코드에서 지정한 필드만 갱신하고 쓴 값을 반환한다. 존재하는 필드에
  선언 타입과 일치하는 값을 대입해야 한다. `name = value`는 같은 타입의 레코드로 전체 값을 교체한다.
- `&name`은 가변 레코드 지역 변수의 저장 공간을 `&*T` 매개변수에 빌려준다. 함수는 `*parameter`로
  값을 읽거나 교체하고, `(*parameter).field`로 필드를 읽거나 쓸 수 있다. 이 변경은 호출자에게도
  보인다.
- 빌린 매개변수를 같은 타입을 받는 다른 직접 호출에 전달할 수 있다. 참조를 지역 변수에 저장하거나
  함수에서 반환하는 구문은 지원하지 않는다. `&`의 대상은 가변 레코드 지역 변수여야 하며, 불변 값,
  임시값, 버퍼 행이나 필드에는 사용할 수 없다.

[실행 예제](../../examples/core0_11.sch)

## 함수 인수의 복사와 빌리기

- 인수 식을 왼쪽에서 오른쪽으로 평가하고, 일반 매개변수마다 새 바인딩에 값을 복사한다. 스칼라,
  레코드, 레코드 합집합의 값은 독립적으로 전달한다.
- 일반 `Buffer` 및 `Buffer<T>` 인수는 용량과 모든 행을 독립 저장 공간으로 복사한다. 복사는 해당
  인수를 평가할 때 완료되므로 뒤쪽 인수에서 원본을 수정해도 먼저 만든 복사본에는 반영되지 않는다.
  버퍼 복사본은 호출이 끝날 때 회수한다.
- 같은 버퍼를 사용하려면 매개변수를 `&Buffer` 또는 `&Buffer<T>`로 선언하고 호출에서 `&name`을
  전달한다. 함수가 빌린 버퍼를 다시 빌려줄 때도 `&name`을 쓴다. 가변 레코드의 `&*T` 빌리기는 기존
  방식대로 동작한다.
- 가변 용량 버퍼에도 같은 복사와 명시적 빌리기 규칙이 적용된다.
- 참조 카운팅은 사용하지 않는다. 버퍼와 레코드의 빌린 참조는 호출을 벗어나 저장하거나 반환할 수
  없다.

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

- `let values = growBuffer<T>();`는 빈 버퍼를 지역 스코프에 만든다. `T`는 `Integer32`, 이름 있는
  레코드 또는 이름 있는 레코드 합집합이다.
- `values.length`는 현재 원소 수를 나타내는 읽기 전용 `Integer32`다. (0 <= i < values.length)인
  `values[i]`는 해당 값을 읽거나 교체한다. 범위를 벗어난 접근은 종료 상태 1로 끝난다. 저장 공간을
  늘려도 기존 인덱스와 값은 유지된다.
- `append(&values, value)`는 원소 하나를 추가한다. 합집합 버퍼는 구성 레코드 값도 받는다.
  `appendBytes(&values, bytes)`는 `GrowBuffer<Integer32>`에 `Bytes` 값의 바이트를 순서대로 추가한다.
  두 호출 모두 추가 전 길이를 반환한다. 빈 바이트열은 길이를 바꾸지 않는다.
- 일반 `GrowBuffer<T>` 인수는 해당 인수를 평가할 때 원소를 독립 복사한다. `&GrowBuffer<T>`
  매개변수에 `&values`를 넘기면 원소 수정과 길이 변경이 호출자에게 보인다.
- 버퍼는 선언된 스코프가 소유한다. 정상 종료, `return`, `break`, `continue`로 소유 스코프를 벗어나면
  그 저장 공간을 해제한다. 호출을 위해 복사한 버퍼의 수명은 호출이 끝날 때까지다. 메모리를 확보할 수
  없거나 길이가 `Integer32` 범위를 벗어나면 종료 상태 1로 끝난다.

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

- `b"..."` 리터럴은 불변 `Bytes` 값이다. `b""`의 길이는 0이다. 리터럴의 ASCII 문자와 이스케이프는
  그대로 바이트로 해석하며, NUL도 다른 바이트처럼 포함한다.
- `.length`는 바이트 수를 반환한다. `payload[i]`는 0부터 센 위치의 바이트를 `Integer32` 값 0–255로
  반환한다. 음수 또는 길이 이상의 인덱스는 종료 상태 1로 끝난다. 바이트 인덱스와 길이에 대입하는
  식은 컴파일 오류다.
- `Bytes` 값은 지역 변수에 보관하고 함수에 전달하거나 반환할 수 있다. 매개변수에는 독립된 값
  바인딩이 생긴다. 구현은 불변 리터럴 저장 공간을 공유할 수 있으며 참조 카운팅을 사용하지 않는다.
- `appendBytes(&output, payload)`는 `Bytes` 리터럴이나 변수의 바이트를 `GrowBuffer<Integer32>` 끝에
  추가하고, 추가 직전의 길이를 반환한다.

[실행 예제](../../examples/core0_13.sch)

## 함수의 값 반환

```schepfung
let Number = record { value: Integer32; };
let Empty = record { reserved: Integer32; };
let Result = Number | Empty;

let lookup = function(foundFlag: Boolean): Result {
    if foundFlag { return Number { value: 42 }; };
    return Empty { reserved: 0 };
};

match getType(let found = lookup(true)) {
    Number { print(found.value); },
    Empty { print(found.reserved); },
};  // 42
```

- 이름 있는 레코드를 반환하는 함수의 `return` 식은 선언된 레코드 타입과 일치해야 한다. 호출 결과는
  독립된 레코드 값이며, 필드를 바로 읽을 수 있다.
- 레코드 합집합을 반환하는 함수는 같은 합집합 값이나 구성 레코드 값을 반환할 수 있다. 구성 레코드의
  종류와 필드는 호출 결과에 보존되며 `match`로 읽을 수 있다.
- `Bytes` 반환값은 지역 변수에 보관하거나, 인덱싱·`.length`·`appendBytes`에 바로 사용할 수 있다.
  불변 리터럴 저장 공간은 인수 전달과 마찬가지로 공유할 수 있다.
- 반환식의 타입과 반환 경로는 컴파일 시점에 검사한다. 버퍼와 빌린 참조는 반환 타입으로 선언할 수
  없다.

[표현식 조합 예제](../../examples/core0_19.schepf)

## 문자열 리터럴

큰따옴표 리터럴은 `String` 값을 만든다. 원문 UTF-8과 이스케이프로 만든 바이트를 함께 검사하며 잘못된
UTF-8은 컴파일 오류다. 리터럴에서는 바이트열 리터럴과 같은 이스케이프를 지원한다. `String.length`는
코드 포인트를 세므로 `"가👩‍💻나".length`는 5다. 문자열 인덱싱과 슬라이스는 후속 구현 범위다.
[실행 예제](../../examples/core0_21.schepf) ·
[문자열 설계](../design/collections-and-generics.md#문자열-요소-인덱스)

## 클래스와 인터페이스

`let Counter = class { ... };`는 클래스 타입을 선언하고 `Counter()`는 선언된 필드 초기값으로
인스턴스를 만든다. 인스턴스는 값으로 복사된다. 필드에는 `Integer32`와 `Boolean`을 쓸 수 있고, 기본
접근 권한은 `private`다. 공개 멤버는 `public`으로 표시한다. 메서드 본문에서 `this`를 사용하고,
인스턴스에서 `counter.read()`처럼 호출한다. `Method<*Self>`를 지정한 메서드는 가변 인스턴스에서
호출할 수 있고, `*Type`으로 선언된 필드를 수정할 수 있다.

`let Readable = interface { ... };`는 메서드 계약을 선언한다. 첫 Core에서는 `class @ Readable`에
인터페이스 하나를 명시할 수 있다. 명시한 클래스의 공개 메서드가 요구하는 매개변수 이름·타입, 반환
타입과 수신자 가변성에 맞는지 검사한다. 인터페이스 메서드 선언은 `Method<Self>` 또는
`Method<*Self>`에 이어 `method(...): Type;`을 쓰고, 본문을 제공하면 해당 메서드를 구현하지 않은
클래스의 기본 구현으로 쓴다.

이 단계의 메서드 매개변수와 반환값은 `Integer32`와 `Boolean`을 지원한다. 클래스 상속, 인터페이스
상속 및 제네릭 인터페이스는 후속 범위다. [실행 예제](../../examples/core0_22.schepf) ·
[객체 설계](../design/objects.md#객체와-접근-범위)

## 종료 상태

Core 0.25.1에서 `quit;`과 `quit 0;`은 종료 상태 0이다. `quit 1;`은 종료 상태 1이다. `quit`은
`Byte`를 받으므로 정수 리터럴은 기대 타입에 따라 0–255 범위의 `Byte`로 해석한다. `quit 256;`과
`Integer32` 값의 직접 전달은 컴파일 오류다. `let status: Byte = 1; quit status;`처럼 타입을 지정한
값도 쓸 수 있다.

`handle quit`은 결점을 처리한 경로를 상태 0으로 끝낸다. 실패를 상태 1로 알리려면 `handle quit 1`을
사용한다. 기존 내장 `fail()`은 Core 0.25.1에서 제거했다.
[종료 상태 설계](../design/execution.md#종료-상태)

## 읽기 전용 파일 입출력

64비트 POSIX 환경에서 [run.sh](../../scripts/run.sh)는 생성된 프로그램에 파일 런타임을 링크한다.
현재 구현에서 읽기용 파일은 `scope { ... } handle quit`의 본문에 직접 선언한다. 파일을 열 때는
`File::open(String) handle quit`를 쓰며, `handle (_: OpenError) quit`로 실패 타입을 명시할 수도
있다.

```schepfung
scope {
    let file = File::open("examples/core0_24.schepf") handle (_: OpenError) quit 1;
    let next = file.readByte();
    match getType(next) {
        Byte { print(next); },
        Null { print(null); },
        ReadError { quit 1; },
    };
} handle (_: ScopeExit<CloseError>) quit 1;
```

저장소 루트에서 실행하면 예제 파일의 첫 바이트를 십진수로 출력한다. 같은 스코프의 파일은 소유권을
얻은 역순으로 닫으며 실패가 있어도 나머지 파일을 계속 닫는다. 열린 파일을 대입으로 복사하면 컴파일
오류다. 함수는 `&File` 매개변수와 `&file` 인수를 사용해 호출 동안 파일을 빌릴 수 있다.

### 오류 객체와 함수 경계

`File::open`에 `handle (error: OpenError) { ... }`를 붙이면 `error.code`에서 POSIX 오류 번호를 읽을
수 있다. 본문이 그대로 끝나면 그 경로의 성공값은 `null`이다. `match getType(file)`의 `File`, `Null`
분기로 파일이 열린 경우만 사용할 수 있다.

```schepfung
let readInput = function(): Null ! ScopeExit<CloseError> {
    return scope {
        let file = File::open("examples/core0_24.schepf") handle (error: OpenError) {
            print(error.code);
        };
        match getType(file) {
            File {
                let next = file.readByte();
                match getType(next) {
                    Byte { print(next); },
                    Null { print(null); },
                    ReadError { quit 1; },
                };
            },
            Null { print(null); },
        };
    };
};

let result = readInput();
result handle (error: ScopeExit<CloseError>) {
    hold index = 0;
    while index < error.errors.length {
        print(error.errors[index].code);
        index = index + 1;
    };
};
```

저장소 루트에서 실행하면 정상 경로에서 `108`을 출력한다. `errors`는 읽기 전용이며 닫기 시도 순서대로
실패를 담는다. `.length`는 실패 개수이고 `[index]`로 얻는 `CloseError`의 `.code`는 POSIX 오류
번호다. 스코프 정리 결점은 `Null ! ScopeExit<CloseError>` 반환 계약을 통해 함수 밖으로 전파할 수
있으며, 전파된 결과는 호출자가 보관하거나 처리할 수 있다.

### 숫자 결과와 남은 결점

파일을 소유한 스코프는 `Integer32 ! ScopeExit<CloseError>`를 반환할 수 있다. `yield 5` 이후 닫기가
실패해도 숫자 5는 결과에 보존된다. 이 결과를 숫자로 사용하려면 남은 결점을 처리해야 한다.
`5 ! ScopeExit<CloseError>`는 이 상태를 설명하는 표기다.

현재 Core는 읽기 결점이 함께 있을 때 `Integer32 ! ScopeExit<CloseError>, ReadError`도 지원한다. 타입
목록의 순서를 바꿔도 같은 타입이다.

```schepfung
let readNumber = function(): Integer32 ! ScopeExit<CloseError>, ReadError {
    return scope {
        let file = File::open("examples/core0_24.schepf") handle quit 1;
        let next = file.readByte();
        yield match getType(next) {
            Byte { yield 5; },
            Null { yield 5; },
            ReadError { yield next; },
        };
    };
};

let result = readNumber();
let afterClose: Integer32 ! ReadError = result handle (error: ScopeExit<CloseError>) {
    print(error.errors.length);
    keep;
};
let number = afterClose handle (_: ReadError) {
    keep else 0;
};
print(number);
```

저장소 루트에서 정상 실행하면 `5`를 출력한다. 닫기만 실패하면 닫기 오류 개수 뒤에 원래 값 `5`를
출력한다. 읽기와 닫기가 모두 실패하면 첫 핸들러의 `keep;`은 닫기 결점만 없앤다. 두 번째 핸들러의
`keep else 0;`은 성공값 없이 마지막 결점을 제거하므로 `0`을 사용한다. 이 자리에서 대체값 없는
`keep;`을 쓰면 컴파일 오류다. `yield`로 대체 숫자를 명시하는 방식도 지원한다.

지원하는 성공 타입은 `Null`과 `Integer32`다. 숫자 결과의 결점 조합은 `ScopeExit<CloseError>`와
`ReadError`를 지원한다. 사용자 정의 정리 인터페이스, 일반 결점 타입 조합은
[전체 입출력 설계](../design/io.md)의 후속 구현 범위다.

## 쓰기용 파일 입출력

`File::openWrite(path)`로 연 파일은 `writeByte`를, `File::openReadWrite(path)`로 연 파일은
`readByte`와 `writeByte`를 모두 제공한다. 두 함수 모두 기본값으로 파일이 없으면 생성하고, 기존
파일을 열면 즉시 비운다. 열기 옵션의 전체 목록은 [바이트 입출력 설계](../design/io.md#확정)를
참조한다.

```schepfung
scope {
    let input = File::open("examples/core0_24.schepf") handle quit 1;
    let output = File::openWrite("output.bin") handle quit 1;
    let next = input.readByte();
    match getType(next) {
        Byte { output.writeByte(next) handle quit 1; },
        Null { print(null); },
        ReadError { quit 1; },
    };
} handle quit 1;
```

저장소 루트에서 실행하면 `output.bin`을 만들거나 비우고, 입력 파일의 첫 바이트인 `l`을 쓴다. 기존
내용을 보존하면서 이어 쓰려면 출력 파일을 다음처럼 연다.

```schepfung
let output = File::openWrite(
    "output.bin", File::FLAGS::CREATE_IF_MISSING, File::FLAGS::APPEND
) handle quit 1;
```

`writeByte`는 `Byte` 값 하나를 받아 자체 버퍼 없이 운영체제에 쓴다. 결과는 `Null ! WriteError`이며
`handle (_: WriteError) { ... }`로 실패를 처리할 수 있다. 읽기 전용 파일에 쓰거나 쓰기 전용 파일에서
읽으면 컴파일 오류다. 스코프 종료 시 쓰기용 파일에도
[자동 닫기 규칙](../design/io.md#자동-닫기-결점)이 적용된다.

## 표준 스트림과 빌린 바이트 입출력

`io::stdin()`은 `&Readable`을, `io::stdout()`과 `io::stderr()`는 `&Writable`을 제공한다. 표준
스트림을 가져오는 코드는 이 스트림을 빌리며, 스코프에서 나가도 닫지 않는다. 파일은 `&file`로 빌려
같은 매개변수에 전달할 수 있다. 읽기·쓰기 파일은 매개변수가 요구하는 방향으로 빌린다.

```schepfung
let copy = function(input: &Readable, output: &Writable): Null {
    while true {
        let next = input.readByte();
        match getType(next) {
            Byte { output.writeByte(next) handle quit 1; },
            Null { return null; },
            ReadError { quit 1; },
        };
    };
};

copy(io::stdin(), io::stdout());

scope {
    let input = File::open("examples/core0_24.schepf") handle quit 1;
    let output = File::openWrite("output.bin") handle quit 1;
    copy(&input, &output);
} handle quit 1;
```

표준 입력의 바이트를 표준 출력에 그대로 보내고, 이후 같은 복사 함수가 예제 파일을 `output.bin`에
복사한다. 복사 목적지에 `io::stderr()`를 전달하면 표준 오류에 출력한다. 끊어진 파이프에 쓰면
`WriteError`로 처리할 수 있다. 이 Core는 내장 파일과 표준 스트림에 이 빌림 타입을 적용한다.
