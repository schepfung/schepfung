# Schepfung 부트스트랩 컴파일러

[schc.sch](schc.sch)는 Core 0.6 기능으로 작성한 단일 파일 컴파일러다.
표준 입력에서 소스를 읽고 토큰화, 구문 분석, 타입 검사, LLVM IR 생성을 수행한다.
진단은 표준 오류에 쓰고 종료 상태 1을 반환한다. 컴파일 검사가 끝난 뒤 LLVM IR을 표준 출력에 쓴다.

## 빌드와 셀프호스팅 재현

저장소 루트와 64비트 POSIX 환경에서 실행한다. 초기 컴파일러를 만드는 데 Python 3.10 이상과
Clang을 사용한다. 이후 단계는 Schepfung 컴파일러와 Clang으로 실행한다.

```sh
build=$(mktemp -d)
python3 -B -m compiler bootstrap/schc.sch -o "$build/seed.ll" &&
clang -Wno-override-module "$build/seed.ll" -o "$build/schc1" &&
"$build/schc1" < bootstrap/schc.sch > "$build/schc2.ll" &&
clang -Wno-override-module "$build/schc2.ll" -o "$build/schc2" &&
"$build/schc2" < bootstrap/schc.sch > "$build/schc3.ll" &&
cmp "$build/schc2.ll" "$build/schc3.ll"
```

자기 소스로 만든 컴파일러로 기존 사용자 프로그램도 빌드할 수 있다.

```sh
"$build/schc2" < examples/core0_5.sch > "$build/example.ll" &&
clang -Wno-override-module "$build/example.ll" -o "$build/example" &&
"$build/example"
```

예제는 `42`를 출력한다.

## 첫 구현의 범위

- Core 0부터 0.6까지의 저장소 예제와 컴파일러 자기 소스를 지원한다. 입력은 단일 파일이며,
  렉서는 ASCII 토큰과 공백을 인식하고 줄 주석의 바이트는 LF까지 건너뛴다.
- 입력은 최대 128 KiB이며, 토큰·구문 트리·심벌·LLVM 출력에도 각각 고정 용량이 있다.
  파서는 구문 중첩에 제한을 둔다. 컴파일러를 실행하려면 4 MiB 버퍼 및 호출 프레임을 담을
  수 있는 스택이 필요하다.
- 정수 리터럴은 부호를 적용한 `Integer32` 범위에서 읽는다. Python 구현의
  `LiteralNumber` 문맥 검사와 임의 정밀도 리터럴 연산을 그대로 재현하지 않는다.
- 진단 형식은 `바이트 오프셋:코드`다. 오프셋은 0부터 센다.

| 코드 | 뜻 |
| --- | --- |
| 1 | 저장 공간 또는 중첩 한도 초과 |
| 2 | 표준 입력 읽기 실패 |
| 3 | 인식할 수 없는 문자 |
| 4 | 구문 오류 |
| 5 | 정수 또는 버퍼 용량 범위 오류 |
| 6 | 타입, 인수 또는 대입 대상 오류 |
| 7 | 변수 또는 함수 이름을 찾지 못함 |
| 8 | 제어문 위치, 도달 가능성 또는 반환 경로 오류 |

## 저장 공간

`Buffer` 하나에서 앞 32칸은 파서와 코드 생성기가 공유하는 상태에 쓴다. 소스는 칸당
한 바이트로 저장하고, 이후 영역은 토큰, 노드, 심벌, LLVM 출력에 차례로 사용한다.
토큰은 종류·바이트 오프셋·길이를 저장한다. 노드는 종류·토큰 참조·종류별 데이터 세 칸·
다음 노드를 저장한다. 참조는 버퍼 인덱스이며, `0`은 비어 있는 참조다.
`emitText` 호출은 고정 LLVM 문구의 ASCII 바이트를 최대 세 개씩 출력 버퍼에 추가한다.
