# 프로그래밍 언어 설계

사용자가 내보낸 설계 대화와
[공유 대화](https://chatgpt.com/share/6b2624ff-059c-83ec-b06d-5e8b9006bced)를 바탕으로 정리한 초기
명세다. §번호는 내보낸 원문의 발화를 가리킨다.

| 문서                                                       | 내용                                |
| ---------------------------------------------------------- | ----------------------------------- |
| [자료형과 값](docs/design/types.md)                        | 수치, 제약, 합집합, 변환            |
| [실행과 실패](docs/design/execution.md)                    | 결점 타입, 예외와 복구              |
| [바이트 입출력](docs/design/io.md)                       | 읽기와 쓰기 인터페이스             |
| [가변성, 복사와 수명](docs/design/memory.md)               | 저장 공간, 별칭, 동적 제약          |
| [구문과 제어 흐름](docs/design/syntax.md)                  | 함수, 스코프, 매치, 연산자          |
| [객체, 인터페이스와 제네릭](docs/design/objects.md)        | 상속, 접근 제어, 타입 추론          |
| [모듈과 이름공간](docs/design/modules.md)                  | 파일, 가져오기, 공개 범위           |
| [컬렉션과 인덱싱](docs/design/collections-and-generics.md) | 반복자, 슬라이스, 재귀 인덱싱       |
| [컴파일러와 LLVM의 책임](docs/design/compiler.md)         | 백엔드 위임, IR 생성, 구현 우선순위  |
| [원문 검토 기록](docs/design/source-review.md)             | 출처, 변경 이력, 확인이 필요한 발화 |
| [문서 관리 원칙](AGENTS.md)                                | 승인 근거와 예제 관리               |

예제는 규칙을 설명하는 코드 조각이다. 후보 문법과 해석이 남은 동작은 각 주제 문서에 표시했다.

## Schepfung Core 0.25.2

Core는 공개 배포 버전과 독립적으로 부트스트랩 컴파일러의 기능 구현 단계를 기록하는 버전이다.
각 `core-0.x` 태그는 해당 단계에서 구현하고 검증한 기능 범위를 가리킨다.

모든 문장은 표현식을 평가하고 결과를 버리는 세미콜론으로 끝난다. 블록형
`if`와 `while`도 같은 규칙을 따른다. [Core 0.25.2 예제](examples/core0_25_2.schepf)는
표준 입력을 표준 출력에 복사한다. 정상 종료 상태는 0이고 읽기 또는 쓰기 실패 시 상태는 1이다.

64비트 POSIX 환경에서 Clang이 있으면 [run.sh](scripts/run.sh)로 소스를 컴파일하고 바로 실행할 수 있다.
`build/schc`가 있으면 재사용하고, 없으면 저장소의 LLVM IR에서 컴파일러를 임시로 빌드한다.
스크립트는 POSIX 파일 런타임을 링크하고, 프로그램 실행이 끝나면 임시 실행 파일을 정리한다.

```sh
printf 'Hello, Schepfung!\n' | ./scripts/run.sh examples/core0_25_2.schepf
```

실행 파일 없이 LLVM IR을 저장하려면 [emit-llvm.sh](scripts/emit-llvm.sh)를 사용한다.
스크립트는 Clang의 `-O3`를 적용한 LLVM IR을 표준 출력에 쓴다.

```sh
./scripts/emit-llvm.sh examples/core0_25_2.schepf > example.ll
```

64비트 POSIX 환경에서 처음 빌드하거나 설치된 컴파일러를 갱신하려면
저장소의 [LLVM IR](bootstrap/schc.ll)을 Clang으로 빌드한다. 예제의 IR을 실행 파일로 만들 때는
[POSIX 파일 런타임](runtime/file.c)을 함께 링크한다.

```sh
mkdir -p build &&
clang -O0 -Wno-override-module bootstrap/schc.ll -o build/schc &&
./scripts/emit-llvm.sh examples/core0_25_2.schepf > build/example.ll &&
clang -Wno-override-module build/example.ll runtime/file.c -o build/example &&
printf 'Hello, Schepfung!\n' | build/example
```

```text
Hello, Schepfung!
```

컴파일 오류는 표준 오류에 표시한다. 다음 명령은 세미콜론이 빠진 위치를 보여 준다.

```sh
printf 'if true { print(1); }\n' | build/schc
```

```text
1:22: error: expected ';'
```

부트스트랩의 기본 출력 위치인 `build/`는 Git 추적에서 제외한다. 컴파일러는
[Schepfung 소스](bootstrap/schc.schepf)에서 개발한다. 새 Core 기능은 컴파일러에서
적용할 수 있는 곳을 갱신하고, 기능 명세와 예제를 함께 기록한다.
현재 소스를 지원하는 `build/schc`가 있으면 [selfhost.sh](scripts/selfhost.sh)로
다시 빌드하고 검증할 수 있다.

[Core 기능 명세](docs/core/README.md) · [부트스트랩 재현 절차](bootstrap/README.md) · [버전별 변경 이력](CHANGELOG.md)

### 회귀 테스트

프로젝트 루트에서 실행한다. Python 표준 라이브러리와 Clang을 사용한다.

```sh
python3 -B -m unittest discover -s tests -v
```

테스트는 이전 버전 예제와 현재 기능의 실행 결과를 검증한다. 이전 문장 종결 규칙을 쓰는 예제는 해당 구문을 지원하는 컴파일러로 실행한다. 옛 바이트 읽기 규칙이나 `!=`를 쓰는 Core 0.6, 0.7 및 0.20 예제는 Core 0.22로 실행한다. Core 0.10 및 0.14의 `match` 예제는
Core 0.14로, 이전 `hold` 표기를 쓰는 Core 0.15 및 0.16 예제는 Core 0.16으로 실행한다.
현재 컴파일러가 해당 이전 구문을 거부하는지도 확인한다. 빌드 파일은 테스트별 임시 디렉터리에 생성한다.
