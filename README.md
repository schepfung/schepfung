# 프로그래밍 언어 설계

사용자가 내보낸 설계 대화와
[공유 대화](https://chatgpt.com/share/6b2624ff-059c-83ec-b06d-5e8b9006bced)를 바탕으로 정리한 초기
명세다. §번호는 내보낸 원문의 발화를 가리킨다.

| 문서                                                       | 내용                                |
| ---------------------------------------------------------- | ----------------------------------- |
| [자료형과 값](docs/design/types.md)                        | 수치, 제약, 합집합, 변환            |
| [실행과 실패](docs/design/execution.md)                    | 결점 타입, 예외와 복구              |
| [가변성, 복사와 수명](docs/design/memory.md)               | 저장 공간, 별칭, 동적 제약          |
| [구문과 제어 흐름](docs/design/syntax.md)                  | 함수, 스코프, 매치, 연산자          |
| [객체, 인터페이스와 제네릭](docs/design/objects.md)        | 상속, 접근 제어, 타입 추론          |
| [모듈과 이름공간](docs/design/modules.md)                  | 파일, 가져오기, 공개 범위           |
| [컬렉션과 인덱싱](docs/design/collections-and-generics.md) | 반복자, 슬라이스, 재귀 인덱싱       |
| [원문 검토 기록](docs/design/source-review.md)             | 출처, 변경 이력, 확인이 필요한 발화 |
| [문서 관리 원칙](AGENTS.md)                                | 승인 근거와 예제 관리               |

예제는 규칙을 설명하는 코드 조각이다. 후보 문법과 해석이 남은 동작은 각 주제 문서에 표시했다.

## Schepfung Core 0.2

Python 3.10 이상과 Clang으로 [조건 분기 예제](examples/core0_2.sch)를 빌드하고 실행할 수 있다.

```sh
python3 -m compiler examples/core0_2.sch -o /tmp/core0_2.ll
clang -Wno-override-module /tmp/core0_2.ll -o /tmp/core0_2
/tmp/core0_2
```

```text
42
```

Core 0.2는 `Boolean` 조건을 사용하는 문장형 `if`와 선택적인 `else`를 지원한다. 분기 본문은
별도의 스코프이며, 함수는 분기 안에서 `return`할 수 있다. [버전별 변경 이력](CHANGELOG.md)

CLI는 `python3 -m compiler`로 실행한다.

## Schepfung Core 0.1

Python 3.10 이상과 Clang으로 [함수 예제](examples/core0_1.sch)를 빌드하고 실행할 수 있다.

```sh
python3 -m compiler examples/core0_1.sch -o /tmp/core0_1.ll
clang -Wno-override-module /tmp/core0_1.ll -o /tmp/core0_1
/tmp/core0_1
```

```text
42
```

Core 0.1은 `Integer32`와 `Boolean`으로 매개변수와 반환 타입을 명시한 최상위 함수 선언, 위치 인수를
받는 직접 호출, `return`을 지원한다. 함수 본문은 매개변수와 지역 `let`으로 값을 읽으며, 최상위
변수를 읽거나 중첩 함수를 선언하는 기능은 아직 없다. 직접 호출하려면 대상 함수의 이름이 이미
선언돼 있어야 한다. 실행은 파일 최상위에서 시작하며, `main`이라는 이름의 함수도 명시적으로
호출할 때만 실행된다. [버전별 변경 이력](CHANGELOG.md)

## Schepfung Core 0

Core 0은 Python 3.10 이상에서 단일 `.sch` 파일을 LLVM IR로 컴파일하는 첫 구현이다. Python 패키지
설치는 필요 없으며, 실행 파일을 만들 때는 Clang을 사용한다.

```sh
python3 -m compiler examples/core0.sch -o /tmp/core0.ll
clang -Wno-override-module /tmp/core0.ll -o /tmp/core0
/tmp/core0
```

```text
42
true
-2147483648
```

현재 원시 기능 목록은 아래와 같다.

- `Integer32`는 부호 있는 32비트 정수다. 덧셈·뺄셈·곱셈과 단항 음수는 범위 경계에서 순환한다. `<`,
  `<=`, `>`, `>=`는 부호 있는 순서 비교다.
- `Boolean`은 `true`와 `false`를 갖는다. `!`는 부정이고, `&&`와 `||`는 왼쪽부터 평가하며 단락
  평가한다.
- 초깃값이 있는 불변 `let`으로 값을 이름에 바인딩한다. 타입은 IR을 생성하기 전에 검사한다.

실행 결과를 확인하기 위해 두 원시 타입을 출력하는 `print(...)`를 제공한다. 범위 안의 정수 리터럴은
`let n: Integer32 = 42;`처럼 타입이 정해진 자리에서 사용할 수 있다. 임의 정밀도 `Integer`, 사용자
정의 함수, 모듈과 값을 반환하는 제어 구조는 Core 0의 범위 밖이다.
