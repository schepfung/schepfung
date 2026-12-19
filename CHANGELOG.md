# 변경 이력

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
