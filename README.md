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

## Schepfung Core 0.13

`Bytes`는 함수에 값으로 전달할 수 있는 불변 바이트열이다. 바이트 단위
`.length`와 인덱싱을 지원하며, `appendBytes`에 리터럴이나 `Bytes` 변수를 넘길 수 있다.
[바이트열 예제](examples/core0_13.sch)는 길이와 바이트 값을 출력한 뒤 NUL과 `0xFF`를 그대로 쓴다.

64비트 POSIX 환경에서 처음 빌드하거나 설치된 컴파일러를 갱신하려면
저장소의 [LLVM IR](bootstrap/schc.ll)을 Clang으로 빌드한다.

```sh
mkdir -p build &&
clang -O0 -Wno-override-module bootstrap/schc.ll -o build/schc &&
build/schc < examples/core0_13.sch > build/example.ll &&
clang -Wno-override-module build/example.ll -o build/example &&
build/example | od -An -tx1
```

```text
32 0a 30 0a 32 35 35 0a 00 ff
```

부트스트랩의 기본 출력 위치인 `build/`는 Git 추적에서 제외한다. 컴파일러는
[Schepfung 소스](bootstrap/schc.sch)에서 개발한다. 새 Core 기능은 컴파일러에서
적용할 수 있는 곳을 갱신하고, 기능 명세와 예제를 함께 기록한다.
현재 소스를 지원하는 `build/schc`가 있으면 [selfhost.sh](scripts/selfhost.sh)로
다시 빌드하고 검증할 수 있다.

[Core 기능 명세](docs/core/README.md) · [부트스트랩 재현 절차](bootstrap/README.md) · [버전별 변경 이력](CHANGELOG.md)

### 회귀 테스트

프로젝트 루트에서 실행한다. Python 표준 라이브러리와 Clang을 사용한다.

```sh
python3 -B -m unittest discover -s tests -v
```

테스트는 이전 버전 예제와 현재 원시 기능의 실행 결과를 검증하고, 잘못된 프로그램이 LLVM IR을
생성하기 전에 거부되는지 확인한다. 빌드 파일은 테스트별 임시 디렉터리에 생성한다.
