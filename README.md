# Schepfung

[Core 1.0 표준](docs/core/1.0.md)과 [기준 프로그램](docs/core/1.0-programs.md)은
현재 언어 설계 기준이다. 주제별 문서의 §번호는 보존된 설계 대화의 발화를 가리킨다.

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
| [결정 데이터베이스](docs/design/decisions.md)              | 대화 목록, 설계 결정과 변경 이력    |
| [문서 관리 원칙](AGENTS.md)                                | 승인 근거와 예제 관리               |

예제는 규칙을 설명하는 코드 조각이다. 후보 문법과 해석이 남은 동작은 각 주제 문서에 표시했다.

## 현재 컴파일러 실행

저장소의 부트스트랩 컴파일러는 Core 1.0의 제어 흐름, 결점 처리, 텍스트 입출력,
`Integer32`·`Byte`의 산술·비트 연산과 시프트, 이름 있는 인수와 `=`·`?=` 매개변수 기본값을 단계적으로 지원한다. 새 체크아웃에서는 Clang 20으로 LLVM 시드와 컴파일러 런타임을 링크한다.

```sh
mkdir -p build
clang -O0 -Wno-override-module bootstrap/schc.ll "$PWD/runtime/compiler_driver.c" -o build/schc
printf 'print(inputLine() handle quit 1) handle quit 1;\n' > build/copy-line.schepf
build/schc build/copy-line.schepf
build/schc --emit-llvm build/copy-line.schepf
build/schc --emit-llvm -o copy.ll build/copy-line.schepf
```

기본 출력은 작업 디렉터리의 실행 파일 `a.out`이며,
`--emit-llvm`의 기본 출력은 텍스트 LLVM IR `a.ll`이다.
`-o FILE` 또는 `--output FILE`로 출력 경로를 바꿀 수 있다.
`build/`가 `PATH`에 있으면 `schc`로 호출할 수 있다.

이 예제는 표준 입력에서 한 줄을 읽고 줄 끝을 보존해 표준 출력에 쓴다. 성공 시 종료 상태는 0이고
읽기 또는 쓰기 실패 시 1이다.

64비트 POSIX 환경에서 Clang이 있으면 [run.sh](scripts/run.sh)로 소스를 컴파일하고 바로 실행할 수 있다.
`build/schc`가 있으면 재사용하고, 없으면 저장소의 LLVM IR에서 컴파일러를 임시로 빌드한다.
스크립트는 POSIX 파일 런타임을 링크하고, 프로그램 실행이 끝나면 임시 실행 파일을 정리한다.
소스 경로 표기는 프로그램의 `process::argv()` 첫 항목으로 전달한다. 경로 뒤의 인수는 모두
프로그램에 전달한다. `./scripts/run.sh --help`로 실행기 사용법을 확인할 수 있다.

```sh
printf 'Hello, Schepfung!\n' | ./scripts/run.sh build/copy-line.schepf
```

실행 파일 없이 LLVM IR을 저장하려면 [emit-llvm.sh](scripts/emit-llvm.sh)를 사용한다.
스크립트는 Clang의 `-O3`를 적용한 LLVM IR을 표준 출력에 쓴다.

```sh
./scripts/emit-llvm.sh build/copy-line.schepf > example.ll
```

64비트 POSIX 환경에서 처음 빌드하거나 설치된 컴파일러를 갱신하려면
저장소의 [LLVM IR](bootstrap/schc.ll)을 Clang으로 빌드한다. 예제의 IR을 실행 파일로 만들 때는
[POSIX 파일 런타임](runtime/file.c)을 함께 링크한다.

```sh
mkdir -p build &&
clang -O0 -Wno-override-module bootstrap/schc.ll "$PWD/runtime/compiler_driver.c" -o build/schc &&
./scripts/emit-llvm.sh build/copy-line.schepf > build/example.ll &&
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

[Core 1.0 표준](docs/core/1.0.md) · [부트스트랩 재현 절차](bootstrap/README.md) · [버전별 변경 이력](CHANGELOG.md)

### 회귀 테스트 직접 실행

테스트 소스는 [Core 0](tests/core0)과 [Core 1](tests/core1)에서 테스트 이름별로
찾을 수 있다. 같은 디렉터리 안의 번호는 컴파일러에 입력한 순서다.
일부 파일은 컴파일 오류나 실행 실패를 확인하는 입력이다. 기대 출력, 종료 상태와
필요한 표준 입력·파일은 대응하는 Python 테스트에 기록돼 있다. 파일 입출력
케이스를 직접 실행할 때는 별도 작업 디렉터리에서 필요한 입력 파일을 준비한다.
이 케이스의 독립 실행용 소스는 테스트의 임시 절대 경로를 상대 경로로 바꿔 저장했다.

프로젝트 루트에서 개별 소스를 실행한다.

```sh
./scripts/run.sh tests/core1/block_comments_separate_tokens_and_end_at_first_closer/01-comments.schepf

mkdir -p build
python3 -B -m compiler tests/core0/released_examples/01-core0.sch -o build/core0-test.ll
clang -Wno-override-module build/core0-test.ll -o build/core0-test
./build/core0-test
```

회귀 테스트 전체 또는 특정 테스트를 실행할 때는 다음 명령을 사용한다.
Core 1 테스트는 LLVM 시드와 컴파일러 소스의 셀프호스팅도 검증한다.

```sh
python3 -B -m unittest discover -s tests -p test_bootstrap.py -v
python3 -B -m unittest discover -s tests -p test_compiler.py -v
python3 -B -m unittest discover -s tests -p test_bootstrap.py -k block_comments -v
```
