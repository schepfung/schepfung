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

## Schepfung Core 0.6

64비트 POSIX 환경에서 Python 3.10 이상과 Clang으로 [바이트 복사 예제](examples/core0_6.sch)를 빌드하고 실행할 수 있다.

```sh
python3 -m compiler examples/core0_6.sch -o /tmp/core0_6.ll \
&& clang -Wno-override-module /tmp/core0_6.ll -o /tmp/core0_6
printf 'Schepfung\n' | /tmp/core0_6
```

```text
Schepfung
```

[버전별 변경 이력](CHANGELOG.md)

### Schepfung으로 작성한 컴파일러

[부트스트랩 컴파일러](bootstrap/README.md)는 Core 0.6 기능을 사용해 Schepfung 소스를 LLVM IR로
변환한다. 재현 절차에는 자기 소스를 두 세대에 걸쳐 컴파일하는 검증이 포함되어 있다.

이후 컴파일러 기능은 `bootstrap/schc.sch`에서 Schepfung으로 개발한다. 기존 Python 컴파일러는
Core 0.6 부트스트랩의 첫 실행 파일을 만드는 데 사용한다.

### 회귀 테스트

프로젝트 루트에서 실행한다. Python 표준 라이브러리와 Clang을 사용한다.

```sh
python3 -B -m unittest discover -s tests -v
```

테스트는 이전 버전 예제와 현재 원시 기능의 실행 결과를 검증하고, 잘못된 프로그램이 LLVM IR을
생성하기 전에 거부되는지 확인한다. 빌드 파일은 테스트별 임시 디렉터리에 생성한다.
