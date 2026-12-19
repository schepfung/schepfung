# 변경 이력

## Core 0.3

- 초깃값이 있는 `let n: *Integer32 = 식;`으로 가변 정수 변수를 선언할 수 있다.
- `n = 식`으로 같은 저장 공간의 값을 갱신한다. 대입식은 갱신한 값을 반환한다.
- `Boolean` 조건을 반복마다 다시 검사하는 문장형 `while`을 추가했다.
- [Core 0.3 예제](examples/core0_3.sch)는 1부터 10까지 더해 `55`를 출력한다.

## Core 0.2

- 문장형 `if`와 선택적인 `else` 블록을 추가했다. 조건은 `Boolean`이어야 하며, 실행은 선택된 분기의 본문으로 이어진다.
- 분기에서 선언한 지역 이름은 그 분기 안에서만 사용할 수 있다.
- 반환 타입이 명시된 함수에서 도달 가능한 경로가 `return` 없이 끝나는지 검사한다. 양쪽 분기가 반환하면 뒤에 별도 `return`이 필요 없다.
- 컴파일러를 `compiler/` 패키지로 나누고 CLI 진입점을 `python3 -m compiler`로 변경했다.
- [Core 0.2 예제](examples/core0_2.sch)는 분기마다 값을 반환하는 `max(21, 42)`를 빌드해 `42`를 출력한다.

## Core 0.1

- 최상위에서 `let name = function(...): T { ... };`로 함수를 선언할 수 있다.
- 위치 인수로 직접 호출하고, `return 식;`으로 값을 반환한다. 매개변수와 반환 타입에 `Integer32`와 `Boolean`을 사용할 수 있다.
- LLVM IR 생성 전에 호출 인수의 개수와 타입, 반환 타입, 필수 `return`을 검사한다.
- [Core 0.1 예제](examples/core0_1.sch)는 `double(21)`을 호출해 `42`를 출력한다.

## Core 0

- Python으로 작성한 단일 파일 Schepfung 컴파일러가 텍스트 LLVM IR을 생성한다.
- 불변 `let`, `Integer32` 순환 산술과 부호 있는 비교, `Boolean` 단락 논리를 지원한다.
- `print`로 두 원시 타입의 값을 출력할 수 있다.
- [Core 0 예제](examples/core0.sch)는 Clang으로 빌드해 `42`, `true`, `-2147483648`을 출력한다.
