# 바이트 입출력

## 확정

읽기와 쓰기 기능은 각각 `Readable`과 `Writable` 인터페이스로 구분한다.
읽기만 필요한 코드는 `Readable`을, 쓰기만 필요한 코드는 `Writable`을 요구할 수 있다.
두 기능을 제공하는 타입은 두 인터페이스를 모두 구현할 수 있다.
구현을 명시하는 방식은 [기존 인터페이스 규칙](objects.md#객체와-접근-범위)을 따른다.

경로로 파일을 여는 API에는 `File::open`을 사용한다. 열린 파일과 표준 입출력에서
사용하는 바이트 스트림의 공통 이름은 `ByteStream`이다. 이 API의 호출 표기와 관련된
일반 정적 멤버 규칙은 [모듈과 이름공간](modules.md#미확정-제안과-미해결-문제)에서 다룬다.

열기 연산은 읽기 전용, 쓰기 전용, 읽기·쓰기로 구분하고 각각 `Readable`,
`Writable`, 두 인터페이스 모두를 제공한다. `File::open`은 읽기 전용이다.
쓰기용 연산은 각각 `File::openWrite`와 `File::openReadWrite`다.

쓰기 권한을 제공하는 열기 연산은 `File::FLAGS` 계열의 존재 조건과 쓰기 방식을
별도 인자로 받는다. 각 인자에서 값 하나를 선택하며 아홉 가지 조합을 모두 허용한다.

| 인자 | 옵션 | 동작 |
| --- | --- | --- |
| 존재 조건 | `OPEN_EXISTING` | 기존 파일만 연다. 없으면 `OpenError`다. |
| 존재 조건 | `CREATE_IF_MISSING` (기본값) | 있으면 열고, 없으면 생성한다. |
| 존재 조건 | `CREATE_NEW` | 존재 확인과 생성을 한 열기 연산으로 수행한다. 이미 있으면 `OpenError`다. |
| 쓰기 방식 | `OVERWRITE_FROM_START` | 내용을 유지한 채 열고, 처음부터 쓰는 만큼 덮어쓴다. |
| 쓰기 방식 | `TRUNCATE` (기본값) | 열기에 성공할 때 기존 파일의 길이를 0으로 줄인다. |
| 쓰기 방식 | `APPEND` | 매 쓰기 시점에 파일 끝에 추가한다. |

두 인자를 생략하면 파일이 없을 때 생성하고, 있으면 열 때 비운다.

입출력 실패는 [기존 결점 처리 방식](execution.md)으로 표현하고 처리한다.

- `Readable.readByte()`의 반환 타입은 `Byte | Null ! ReadError`다. 읽기에 성공하면
  `Byte`, EOF이면 `null`, 읽기에 실패하면 `ReadError`를 반환한다.
  타입 식의 결합은 [자료형과 값](types.md#확정)을 따른다.
- `Writable.writeByte(byte: Byte)`의 반환 타입은 `Null ! WriteError`다.
  운영체제가 바이트를 받아들이면 `null`, 쓰기에 실패하면 `WriteError`를 반환한다.

현재 [Core 표준 입력의 바이트 읽기](../core/README.md#정수-버퍼와-바이트-입출력)는
성공한 바이트를 `Integer32`로 표현한다.

초기 `ByteStream`은 자체 쓰기 버퍼를 두지 않는다. 한 바이트 쓰기 호출마다 해당 바이트를
운영체제에 전달하고 그 결과를 확인한다. 버퍼가 있는 스트림은 후속 설계에서 검토한다.

파일 열기 실패는 `OpenError`로, 바이트 쓰기 실패는 `WriteError`로 표현한다.
첫 POSIX Core에서 `OpenError.code`와 `CloseError.code`는 각각 해당 연산의 호스트
오류 번호를 담는 읽기 전용 `Integer32` 필드다.

열린 파일의 접근과 수명 이동에는 [일반 메모리 관리 규약](memory.md)을 적용한다.
파일은 그 수명을 관리하는 스코프가 끝날 때 자동으로 닫힌다.
명시적인 닫기 연산은 제공하지 않는다.

첫 파일 입출력 Core에서는 열린 파일의 소유권을 복사하면 컴파일 오류다.
다른 함수나 스코프에서 파일을 사용할 때는 일반 빌림 규약을 적용한다. 소유권 이동은
후속 설계에서 다룬다.

### 자원 반환 인터페이스

[인터페이스 선언 초안](interfaces.schepf)은 열린 파일을
`ScopedResource<CloseError>`와 읽기·쓰기 계약의 조합으로 표현한다.
`File`, `ReadableFile`, `WritableFile`, `ReadWriteFile`의 합성 선언은
후보다. 파일 열기 옵션과 기본값은 위 열기 규칙을, 표준 스트림의 공개
함수는 [표준 스트림](#표준-스트림)을 따른다.

```schepfung
let ScopedResource = interface<E> {
    let release = method() ! E;
};
```

`E`는 `Error` 타입이다. `method() ! E`는 `method(): Null ! E`와 같다.
`release()`는 자원 하나를 정리하고 성공 시 `null`, 실패 시 `E`를 반환한다.
스코프의 자동 정리만 이 메서드를 호출할 수 있다. 파일의 열기 성공값이 소유한 자원은
`ScopedResource<CloseError>`를 구현한다. 열기 실패는 `OpenError`이며 정리할 자원을
남기지 않는다. 자원을 빌린 스코프에는 정리 의무가 생기지 않는다.

### 자동 닫기 결점

파일을 소유해 자동 닫기를 수행하는 스코프는 `ScopeExit` 결점 가능성을 갖는다.
`ScopeExit`은 스코프 정리 중 발생한 결점을 모으는 언어의 표준 타입이다.
스코프 반환기는 정리 결점을 집계할 때 이 타입을 사용한다. 사용자 정의 자원도 자신의
반환 함수에서 정리 결점을 선언할 수 있다.
자원별 반환 함수(수집기)는 자원을 반환하고, 그 과정에서 생긴 결점을 반환 타입으로
선언한다. 파일의 기본 반환 함수는 `CloseError`를, 사용자 정의 자원의 반환 함수는
해당 구현에서 선언한 결점 타입을 반환할 수 있다. 스코프의 반환 과정은 정리를 실행하고,
실패가 있으면 `ScopeExit` 객체 하나를 만들어 각 반환 함수에서 나온 결점을
`errors`에 정리 시도 순서대로 추가한다. 같은 스코프에서 정리 결점의 타입이 달라도
모두 같은 객체에 모인다. 이 목록은 반환 과정에서 구성하며 호출자에게는 읽기 전용이다.

스코프에서 발생할 수 있는 정리 결점 타입이 여러 개면 그 합집합을 `ScopeExit`의 타입
인자로 사용한다. 예를 들어 파일에서 `CloseError`, 사용자 정의 자원에서 `CustomError`가
발생할 수 있으면 스코프의 정리 결점 타입은 `ScopeExit<CloseError | CustomError>`다.
`errors`의 각 항목은 `CloseError | CustomError` 타입이며 `is`로 구분할 수 있다.

자동 닫기가 실패하면 결과에 `ScopeExit` 결점이 생긴다. `ScopeExit`은 `Error`의
한 종류이며 [기존 결점 처리와 `handle` 규칙](execution.md)을 따른다.
오류 객체는 닫기 실패를 나타내는 결점을 담으며, 그 결점 타입을 타입 인자로 표시한다.
한 스코프에서 여러 파일의 자동 닫기가 실패하면 각 `CloseError`를 같은
`ScopeExit<CloseError>` 객체 하나에 담는다. 읽기 전용 `errors` 목록으로 접근하며,
닫기 실패가 한 건일 때도 같은 목록을 제공한다. 목록은 닫기를 시도한 순서를 보존한다.
`ScopeExit<CloseError>`의 목록에서 꺼낸 각 값의 타입은 `CloseError`다.

`ScopeExit<E>`는 정리 결점이 하나 이상일 때만 생긴다. `errors`는
읽기 전용이며 길이가 양수임을 보장한다. 따라서
[`List`의 조건부 인덱싱 계약](collections-and-generics.md#음수-요소-인덱스)에
따라 `errors[0]`의 타입은 `E`이고 `EmptyListError`를 포함하지 않는다.
[확정 근거](source-review.md#scopeexit의-비어-있지-않은-오류-목록)

```text
// result에 ScopeExit<CloseError> 결점이 포함될 수 있다고 가정한다.
result handle (exitError: ScopeExit<CloseError>) {
    let first: CloseError = exitError.errors[0];
    print(first.code);
};
```

정리에 실패하면 핸들러가 첫 정리 오류의 코드를 출력한다. 정리가 모두
성공한 경로에는 이 스코프의 정리에서 생긴 `ScopeExit`이 없으므로,
이 핸들러는 그 정리를 이유로 실행되지 않는다.

스코프 내부의 호출이 반환한 `ScopeExit`에는 [일반 호출 결과의 처리와 폐기 규칙](execution.md)을
적용한다. 호출 결과를 버리면 그 결점도 함께 버려진다. 호출 결과의 결점은 현재 스코프가
소유한 파일을 자동으로 닫다가 생기는 결점과 별개다.

스코프는 파일의 소유권을 얻은 역순으로 닫는다. 다른 스코프에서 파일을 넘겨받은
경우에는 현재 스코프가 소유권을 얻은 시점을 기준으로 한다. 닫기 하나가 실패해도
남은 파일의 닫기를 계속 시도한다. 예를 들어 `a`, `b`, `c` 순서로 소유권을 얻은
스코프는 `c`, `b`, `a` 순서로 닫는다. `c`와 `a`의 닫기가 실패하면
`errors`에는 두 파일의 `CloseError`가 `c`, `a` 순서로 들어간다.

자동 닫기의 결점이 `CloseError`이고 `yield` 값의 타입이 `Number ! AError`라면,
스코프 결과 타입은 `Number ! ScopeExit<CloseError>, AError`다.
둘 다 발생하면 같은 결과값에 `ScopeExit<CloseError>`와 `AError`가 함께 남는다.
각 결점은 해당 타입을 대상으로 하는 `handle`에서 검출된다. 한 결점을 처리해도
같은 결과값에 있는 다른 결점은 그대로 남는다.

스코프 식의 결과 타입에 포함되는 결점은 `yield`의 결점과 스코프가 맡는 자동 닫기에서
추론한다. 스코프 식에 별도의 결점 선언을 요구하지 않는다. 추론된 결점이 함수 밖으로
전파될 때는 [함수 반환 계약](execution.md#함수-경계에서의-결점-전파)에 직접 선언한다.

| 본문 결과 | 자동 닫기 | 스코프 결과 |
| --- | --- | --- |
| 정상값 | 성공 | 본문의 정상값 |
| 전파 중인 결점 | 성공 | 본문의 결점 |
| 정상값 | 실패 | `CloseError`를 담은 `ScopeExit<CloseError>` |
| 전파 중인 `AError` | 실패 | 같은 결과값에 `ScopeExit<CloseError>`와 `AError`가 함께 존재 |

### 표준 스트림

표준 스트림은 `io::stdin()`, `io::stdout()`, `io::stderr()`로 얻는다.
표준 입력은 `Readable`을, 표준 출력과 표준 오류는 `Writable`을 제공한다.
실행 환경이 스트림의 수명을 관리하고 프로그램은 일반 메모리 규약에 따라 빌려 쓴다.
빌림이 끝나도 표준 스트림은 닫히지 않으므로 빌린 스코프에는 이로 인한 `ScopeExit`가 없다.

[사용자 결정](source-review.md#바이트-입출력-인터페이스)

### Core 1 문자열 출력

`print(content)`는 `Stringifiable` 값에서 얻은 문자열을 표준 출력에
쓴다. `printLine(content)`은 같은 문자열 뒤에 `"\n"`을 붙인다.
`printLine()`은 개행만 쓴다. `print("*"); printLine();`의 출력은
`"*\n"`이다.

두 함수는 `Writable`인 `stream` 인수를 받는다. 기본 스트림은
`io::stdout()`이다. 표준 오류로 출력하려면
`printLine(message, stream: io::stderr())`처럼 명시한다.
`printLine(stream: io::stderr())`는 표준 오류에 개행만 쓴다.
Core 1의 출력 API는 이 두 함수로 구성한다.
[기본 동작의 근거](source-review.md#core-1-출력과-제어-흐름-및-연산자) · [일괄 승인 근거](source-review.md#core-1-일괄-검토-결과)

문자열 출력 도중 쓰기에 실패하면 `WriteError`를 전파한다. 실패 전에
이미 스트림에 기록한 부분은 남는다. `printLine`은 본문과 개행을
모두 기록해야 성공한다. 본문을 쓴 뒤 개행 쓰기가 실패해도 호출 결과는
`WriteError`를 포함한다. [두 번째 일괄 승인 근거](source-review.md#core-1-두-번째-일괄-검토-결과)

### 줄 입력

`inputLine()`은 `Readable`인 `stream` 인수를 받으며 기본값은
`io::stdin()`이다. `inputLine(stream: file)`도 같은 줄 끝, EOF,
결점 규칙을 적용한다. [네 번째 일괄 검토 결과](source-review.md#core-1-네-번째-일괄-검토-결과)

`inputLine()`은 선택한 입력에서 다음 `\n`까지 읽고 그 `\n`을 결과에
포함한다. 입력에 `\r\n`이 있으면 두 문자 모두 보존한다. 읽을 내용이
없는 상태에서 EOF에 도달하면 `""`를 반환한다. 개행 없이 끝나는 마지막
줄은 EOF까지 읽은 내용으로 반환하고, 다음 호출이 `""`를 반환한다.

| 남은 입력 | `inputLine()` 반환값 |
| --- | --- |
| `"42\n"` | `"42\n"` |
| `"42\r\n"` | `"42\r\n"` |
| `"\n"` | `"\n"` |
| 개행 없이 끝나는 `"42"` | `"42"`, 다음 호출은 `""` |
| 읽을 내용이 없는 EOF | `""` |

입력 스트림을 읽다가 실패하면 `ReadError`를 전파한다.
`inputLine()`에서 발생한 `ReadError`의 `bytesRead: UnsignedInteger64`는
이번 호출이 실패 전에 성공적으로 읽은 바이트 수다. 첫 바이트를 읽기
전에 실패하면 0이고, 세 바이트를 읽은 뒤 실패하면 3이다.

잘못된 UTF-8에는 `InvalidUTF8Error`를 반환한다. 그 결점의
`byteOffset: UnsignedInteger64`는 이번 줄에서 첫 번째로 잘못되거나
EOF에서 미완성으로 끝난 바이트열의 시작 위치이며, 줄의 첫 바이트가
위치 0이다. 줄 읽기 자체가 성공하면 줄 전체를 읽은 뒤 UTF-8을
검사한다. 잘못된 줄의 디코딩 결점을 호출자가 처리하면 다음 호출은
다음 줄부터 읽는다. 표현 범위를 넘는 입력의 처리 정책과 위치 필드의
임의 정밀도 타입 전환은 추가 검토 사항이다. [후속 사용자 결정](source-review.md#인덱싱종료입력의-후속-결정) [네 번째 일괄 검토 결과](source-review.md#core-1-네-번째-일괄-검토-결과)

읽다가 실패하면 모은 일부를 성공한 줄로 반환하지 않고, 이미 읽은
바이트를 되감지 않는다. `""`는 읽을 내용이 없는 EOF를 뜻한다.
[줄 끝과 EOF 결정](source-review.md#inputline의-줄-끝과-eof) · [세 번째 일괄 승인 근거](source-review.md#core-1-세-번째-일괄-검토-결과)

### 파일 열기 실패 원인

파일 열기 연산이 경로의 부재로 실패하면 `OpenError`의 원인은 `Missing`이다.
대상 파일이 없는 경우와 부모 디렉터리가 없는 경우에 같은 원인을 사용한다.
예를 들어 `config/settings.schepf`를 읽기 전용으로 열 때 `config`는 있고
`settings.schepf`가 없는 경우와 `config` 디렉터리가 없는 경우 모두
`OpenError`의 원인이 `Missing`이다.
[확정 근거](source-review.md#파일-열기-실패의-missing)

### 열기와 닫기 결점의 원인 타입

`OpenError`와 `CloseError`의 원인을 각각 독립적인
[`Enumeration`](types.md#enumeration) 값으로 표현한다.
[선언 초안](interfaces.schepf)에서는 오류 객체와 이름을 구별해
`OpenErrorReason`, `CloseErrorReason`을 사용하고, 각 오류 객체의
`reason` 필드가 해당 값을 담는 방안을 제시한다.

Core 1의 `OpenError.reason`에서 경로 부재는 `Missing`, 권한으로
거부된 경우는 `PermissionDenied`, 나머지는 `Other`로 분류한다.
호스트 오류 번호는 `OpenError.code`에 보존한다. 닫기 실패의 구체적인
원인 목록과 운영체제 오류 번호의 분류는 미정이다. [세 번째 일괄 승인 근거](source-review.md#core-1-세-번째-일괄-검토-결과)
[결정 근거](source-review.md#열기와-닫기-원인의-열거-타입)

## 미확정 제안

디렉터리나 파일을 준비하는 연산이 필요해지면 `ensureDirectory`나 `touch` 같은
함수를 검토할 수 있다. 함수 이름, 계약과 기존 원시 기능으로 표현할 수 있는 범위는
후속 검토 사항이다. [제안 근거](source-review.md#파일-열기-실패의-missing)

## 미해결 문제

닫기 결점의 원인 목록과 호스트 오류 번호의 구체적인 분류표는 미정이다.
