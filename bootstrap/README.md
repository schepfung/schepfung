# Schepfung 부트스트랩 컴파일러

[schc.schepf](schc.schepf)는 Schepfung으로 작성한 단일 파일 컴파일러다.
표준 입력에서 소스를 읽고 토큰화, 구문 분석, 타입 검사, LLVM IR 생성을 수행한다.
진단은 표준 오류에 쓰고 종료 상태 1을 반환한다. 컴파일 검사가 끝난 뒤 LLVM IR을 표준 출력에 쓴다.
이 직접 출력은 LLVM 최적화 전 IR이며 셀프호스팅 비교에 사용한다.

## 최적화된 LLVM IR 출력

[emit-llvm.sh](../scripts/emit-llvm.sh)는 컴파일러가 생성한 IR을 Clang의 `-O3`로 최적화하고 텍스트 IR을 표준 출력에 쓴다.

```sh
./scripts/emit-llvm.sh examples/core0_25_2.schepf > example.ll
```

## LLVM IR로 빌드

[schc.ll](schc.ll)은 이 버전의 `schc.schepf`를 셀프호스팅한 IR에 LLVM의 `-O3`를 적용한 파일이다.
특정 호스트의 타깃 트리플을 지정하지 않는다. 64비트 POSIX 환경의 저장소 루트에서 Clang으로 빌드한다.
이 경로로 처음 빌드할 때도 Python은 필요 없다.

```sh
mkdir -p build &&
clang -O0 -Wno-override-module bootstrap/schc.ll -o build/schc
```

태그별로 해당 버전의 컴파일러 소스와 `schc.ll`을 함께 관리한다. Core 0.14까지의 소스 이름은 `schc.sch`다.
소스를 갱신할 때는 아래 셀프호스팅 검증을 통과한 `schc2.ll`에 LLVM 20의 기본 `-O3` 파이프라인을 적용하고, 결과를 소스와 함께 반영한다.

```sh
opt -S -passes='default<O3>,verify' -o build/schc.optimized.ll < build/selfhost.XXXXXX/schc2.ll &&
cp build/schc.optimized.ll bootstrap/schc.ll
```

`build/selfhost.XXXXXX`에는 셀프호스팅 스크립트가 출력한 경로를 넣는다.

## 역사적 부트스트랩 재현과 현재 컴파일러 셀프호스팅

저장소 루트와 64비트 POSIX 환경에서 실행한다. Git 저장소에 `core-0.6-bootstrap`
태그와 각 버전의 기능을 이전 Core 문법으로 구현한 중간 커밋이 있어야 한다.
Python 3.10 이상과 Clang을 사용한다.

```sh
./scripts/bootstrap.sh
```

스크립트는 Core 0.6 컴파일러를 기존 Python 구현으로 빌드한다. 이후 비교 연산자,
바이트 처리, 레코드, 합집합, 레코드 빌리기, 값 매개변수, 가변 용량 버퍼, `Bytes`, 레코드·합집합·바이트열 반환을 지원하는 컴파일러를 차례로 Schepfung으로 빌드한다.
이 과정을 거쳐 `core-0.14` 태그의 컴파일러를 `build/schc-core0_14`로 빌드한다.
Core 0.15 및 0.16의 역사적 `hold` 예제에는 `core-0.16`의 IR로 빌드한 `build/schc-core0_16`을 사용한다.
Core 0.15부터 컴파일러의 소스는 새 `match` 문법을 사용하므로, 현재 컴파일러는
저장소의 [LLVM IR](schc.ll)로 만든 시드에서 시작한다. 스크립트는 현재 `schc.schepf`를
세 세대에 걸쳐 빌드하고 LLVM IR이 바이트 단위로 일치하는지 확인한다.

기본 결과는 Git에서 무시하는 `build/`에 저장되며, 다른 위치가 필요하면
`./scripts/bootstrap.sh <디렉터리>`처럼 지정한다. 최종 컴파일러의 기본 경로는
`build/schc`다.

```sh
./scripts/emit-llvm.sh examples/core0_25_2.schepf > build/example.ll &&
clang -Wno-override-module build/example.ll runtime/file.c -o build/example &&
printf 'Hello, Schepfung!\n' | build/example
```

## 기존 컴파일러로 셀프호스팅 검증

[selfhost.sh](../scripts/selfhost.sh)는 검증된 `build/schc`와 Clang을 사용한다.
`build/schc`가 현재 [schc.schepf](schc.schepf)를 컴파일할 수 있으면 저장소 루트에서
인자 없이 실행한다.

```sh
./scripts/selfhost.sh
```

현재 소스에서 새 문법을 사용한다면 중간 컴파일러 소스 경로를 넘긴다.
중간 소스는 `build/schc`가 지원하는 문법으로 작성해야 하며, 빌드된 중간 컴파일러는
현재 `schc.schepf`를 컴파일할 수 있어야 한다.

```sh
./scripts/selfhost.sh /path/to/intermediate.sch
```

인자를 주면 `build/schc`로 중간 컴파일러를 먼저 빌드하고, 그 결과로 현재 소스의
1세대를 빌드한다. 두 실행 방식 모두 생성된 컴파일러로 현재 소스를 연속해서
다시 컴파일한다. 2·3세대 LLVM IR인
`schc2.ll`과 `schc3.ll`을 바이트 단위로 비교하고, 차이가 있으면 실패 상태로 종료한다.
실행할 때마다 새 `build/selfhost.*` 디렉터리에 결과를 저장한다. IR이 일치하면
검증된 컴파일러로 `build/schc`를 교체해 다음 실행에 사용한다. 컴파일이나 IR 비교가
실패하면 기존 `build/schc`를 유지한다.
기존 `build/schc`가 없으면 위의 LLVM IR 빌드로 만들 수 있다.

## 첫 구현의 범위

- 현재 Core의 저장소 예제와 컴파일러 자기 소스를 지원한다. 이전 버전 예제에 필요한 컴파일러는 회귀 테스트에서 빌드한다. 입력은 단일 파일이며,
  렉서는 ASCII 토큰과 공백을 인식하고 줄 주석의 바이트는 LF까지 건너뛴다.
- 입력, 토큰, LLVM 출력 버퍼는 필요에 따라 힙에서 커진다. 입력 바이트 오프셋에는
  `Integer32`를 사용하며, 구문 트리와 심벌 테이블에는 고정 용량이 있다.
  파서는 구문 중첩에 제한을 둔다.
- 정수 리터럴은 일반 문맥에서 부호를 적용한 `Integer32` 범위로 읽고, 기대 타입이
  `Byte`이면 0–255로 제한한다. Core 컴파일러의 리터럴 지원 범위는 이 두 정수 타입이다.

## 컴파일러 진단

Core 0.18부터 진단 형식은 `줄:칸: error: 메시지`다. 줄과 칸은 1부터 세고, 탭은 한 바이트로 센다.
세미콜론이 빠진 `print(1)`을 컴파일하면 출력은 다음과 같다.

```text
1:9: error: expected ';'
```

Core 0.17까지는 `바이트 오프셋:코드`를 표시했고 오프셋은 0부터 셌다. 아래 번호는 그 출력에 쓰인 컴파일러 진단 코드다. 입력 실패와 한도 초과도 컴파일 과정의 진단에 포함된다.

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
| 9 | 누락된 `match` 분기 |

## 저장 공간

`ParserState`는 현재 토큰 위치와 구문 노드 할당 위치를 관리한다. `CodegenState`는
레지스터 번호, 현재 블록, 바인딩과 함수 상태를 기록한다.
두 상태는 가변 레코드이며, 파서와 코드 생성 함수는 필요한 레코드만 호출 동안 빌린다.
입력 바이트는 전용 `GrowBuffer<Integer32>`에 담고, 렉서는 해당 범위를
키워드 `Bytes` 값과 비교한다. 별도의 `Buffer`는 구문 노드 헤더와 기존 노드용
저장 칸을 담는다.
`while`, 호출, 이항 연산의 데이터는 `Buffer<SyntaxNode>`에 저장한다.
`if`는 같은 표현식 노드로 조건과 두 분기 블록을 가리킨다.
`emitNode`는 식의 타입과 LLVM 레지스터 번호를 `EmittedValue`로 반환한다.
각 호출의 변환된 인수는 호출 명령을 생성할 때까지 지역 버퍼에 저장한다.
`compile` 평가기는 같은 구문 트리에서 선택된 경로를 해석하고, 그 결과를 LLVM IR에 값으로 넣는다.

`GrowBuffer<Token>`은 토큰 종류, 바이트 오프셋, 길이를 저장한다. `Buffer<Binding>`은 이름
토큰, 타입 코드, LLVM 레지스터 번호와 가변 여부를 저장한다. 각 테이블의 0번 행은
비어 있는 참조를 나타낸다. 함수는 테이블을 빌려 같은 토큰과 바인딩을 읽거나 갱신한다.

LLVM 출력은 전용 `GrowBuffer<Integer32>`에 담는다. 코드 생성 함수는 출력 버퍼를
빌려 `appendBytes`로 문구를 추가하고, 검사를 마치면 `.length`만큼 표준 출력에 쓴다.
컴파일러 내부 버퍼는 저장 공간을 공유하는 호출에서 명시적으로 빌려준다.
이전 버전의 암묵적 버퍼 빌리기를 사용하는 예제는 부트스트랩 회귀 테스트에서 해당
규칙을 지원하는 이전 세대의 컴파일러로 실행한다.
