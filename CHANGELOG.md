# 변경 이력

## Core 0

- Python으로 작성한 단일 파일 Schepfung 컴파일러가 텍스트 LLVM IR을 생성한다.
- 불변 `let`, `Integer32` 순환 산술과 부호 있는 비교, `Boolean` 단락 논리를 지원한다.
- `print`로 두 원시 타입의 값을 출력할 수 있다.
- [Core 0 예제](examples/core0.sch)는 Clang으로 빌드해 `42`, `true`, `-2147483648`을 출력한다.
