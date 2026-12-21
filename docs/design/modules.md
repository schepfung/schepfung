# 모듈과 이름공간

발화 번호는 [원문 검토 기록](source-review.md)을 참조한다.

## 확정

- 파일 하나를 모듈로 본다. 모듈 최상위 선언의 기본 접근은 `internal`이다. 클래스에서의 `private` 기본값과 구별한다 (§38–39).
- 모듈 이름은 파일과 모듈 경로를 해석해 정한다. 모듈 본문이나 헤더에서 그 이름을 다시 선언하거나 덮어쓸 수 없다 (명세 검토 대화).
- `internal(%)`은 파일 자체로 제한하며 인자 없는 `internal`의 기본값이다. `internal(.)`은 현재 디렉터리를 나타내며 형제 파일에도 접근을 열어 준다. 그 외 범위는 상대적인 `..` 대신 이름을 직접 지정하는 방향으로 정했다 (§49–52).
- 이름공간 구분을 위한 `::` 계열과 멤버 호출은 구분한다. 단일 콜론은 자료형 주석 때문에 쓰지 않기로 했다. 선택적 가져오기와 별칭을 지원한다 (§42–45).

```text
// mathematics.sch
internal let internalConstant = 10;
public let add = function(a: Integer, b: Integer): Integer {
    return a + b;
};

// main.sch
import mathematics;
import mathematics::{ square as sq, sqrt };
```

두 번째 가져오기 예에서는 모듈이 `square`와 `sqrt`도 공개한다고 가정한다. `main.sch`에서 기본 `internal` 상수에 접근할 수 없다.

## 파일 실행과 가져오기

파일을 실행하면 먼저 `import`를 해석해 실행에 필요한 모듈과 종속성을 파악한다. 종속성 처리가 끝나면 각 모듈의 최상위 코드를 소스 순서대로 실행한다. 가져온 모듈도 이 초기화의 대상이다. `main`이라는 이름의 함수는 명시적으로 호출해야 실행된다 (명세 검토 대화).

`import`는 파일 최상위뿐 아니라 중첩 스코프에도 둘 수 있다. 해당 스코프에 `import`가 있으면 그 스코프의 다른 코드보다 앞에 모아 둔다. 컴파일 시 가져올 모듈의 이름과 타입을 연결할 수 있지만, 중첩 스코프의 가져오기는 실행이 그 스코프에 도달할 때 모듈을 초기화한다. 이미 초기화한 모듈은 기존 인스턴스를 사용한다 (명세 검토 대화).

```text
// helper.sch
print("helper 초기화");

// main.sch
let run = function() {
    import helper;
    print("run");
};

print("main");
```

`run()`을 호출하지 않으면 `main`만 출력된다. 다른 곳에서 `helper`를 가져오지 않은 상태로 `run()`을 호출하면, 그 호출에서 `helper 초기화`가 `run`보다 먼저 출력된다.

중첩 스코프에서 `import`로 가져온 이름은 그 스코프 안에서 사용할 수 있다. 모듈이 이미 초기화됐어도 이 가져오기는 바깥 스코프에 이름을 추가하지 않는다 (명세 검토 대화).

```text
scope {
    import helper;
    helper::greet();
};

helper::greet();  // 컴파일 오류: 바깥 스코프에 helper를 가져오지 않음
```

```text
// math.sch
print("math 초기화");

public let twice = function(x: Integer): Integer {
    return x + x;
};

// main.sch
import math;

let main = function() {
    print("main 시작");
    print(math::twice(21));
};
```

`main.sch`를 실행하면 `math 초기화`만 출력된다.

한 프로그램 실행에서 같은 모듈을 여러 파일에서 가져오면 하나의 모듈 인스턴스를 공유한다. 초기화에 성공하면 이후의 가져오기에서 최상위 코드를 다시 실행하지 않는다. 실패한 시도 후의 동작은 [가져오기 결점](#가져오기-결점)을 따른다 (명세 검토 대화).

```text
// counter.sch
print("counter 초기화");
public let count: *Integer = 0;

// first.sch
import counter;
counter::count += 1;

// second.sch
import counter;
print(counter::count);

// main.sch
import first;
import second;
```

`main.sch`의 출력은 아래와 같다. `second`는 `first`가 갱신한 `count`를 읽는다.

```text
counter 초기화
1
```

## 순환 가져오기

순환 가져오기를 허용한다. 종속성을 파악할 때 이미 발견한 모듈은 다시 로드하지 않으며, 초기화 순서를 결정할 때 순환을 따라 같은 모듈의 초기화에 재진입하지 않는다 (명세 검토 대화).

```text
// a.sch
import b;

public let greetA = function() {
    print("A");
};

// b.sch
import a;

public let greetB = function() {
    a::greetA();
    print("B");
};

// main.sch
import b;
b::greetB();
```

종속성은 `main → b → a → b`다. 마지막 참조는 이미 발견한 `b`에 연결한다. 이 예에서 합의한 초기화 순서는 `a → b → main`이다. `main.sch`에서 `greetB`를 호출하면 `A`, `B` 순으로 출력된다.

같은 종속성에서 각 파일의 최상위 코드가 각각 `print("A");`, `print("B");`, `print("main");`을 실행한다면 출력 순서는 `A → B → main`이다.

초기화 전에 읽을 수 있는 값 선언은 컴파일 시점에 초깃값이 결정되는 불변 상수로 제한한다. 불변 변수라도 초깃값 계산에 런타임 실행이 필요하면, 그 변수의 선언이 실행되기 전에 읽을 수 없다 (명세 검토 대화).

```text
// a.sch
import b;
print(b::port);       // 허용: 8080
// print(b::inputPort);  // 오류: b의 본문에서 아직 초기화되지 않음

// b.sch
import a;
public let port: Integer = 8080;
public let inputPort: Integer = readPortFromUser();

// main.sch
import b;
```

## 가져오기 결점

모듈은 자신의 초기화에서 가져오는 쪽으로 전파될 수 있는 결점을 선언한다. 초기화 중 처리되지 않은 결점은 `import`로 전파되며, 가져오는 쪽이 해당 `import`에 핸들러를 붙여 처리할 수 있다. 가져오기 핸들러의 세부 문법은 미정이다 (명세 검토 대화).

이름 없는 모듈 헤더에서 초기화 결점 목록을 `causes`로 선언한다. 아래의 `implements`는 모듈 인터페이스 구현을 나타내는 후보 표기다.

```text
// counter.sch — 구문 제안
implements CounterModule;
causeable InvalidValueError, FileNotFoundError;
```

함수가 전파할 결점을 선언하는 것처럼, 모듈도 밖으로 전파할 초기화 결점을 자신의 `causes`에 명시해야 한다. 의존 모듈의 결점은 이 목록에 자동으로 추가되지 않는다. 가져오기의 미처리 결점이 모두 `causes`에 포함되면 일반 `import config;`로 전파할 수 있다. 가져오기 지점에서 처리한 결점은 이 목록에 넣을 필요가 없다 (명세 검토 대화).

```text
// config를 가져올 때 발생할 수 있는 FileNotFoundError를 전파한다.
causes FileNotFoundError;
import config;
```

```text
// 같은 결점을 이 가져오기에서 처리한다.
import config handle (_: FileNotFoundError) {
    quit;
};
```

함수 내부의 `import`에서 전파되는 결점은 함수 결점으로 다룬다. 함수가 명시적 반환 타입을 가지면 그 타입에 결점을 포함해야 한다. 함수 선언만으로는 모듈의 `causes`에 이 결점이 추가되지 않는다. 모듈 초기화 중 함수를 호출하고 그 결점이 초기화 밖으로 전파된다면 모듈의 `causes`에도 선언한다 (명세 검토 대화).

```text
public let load = function(): Integer ! FileNotFoundError {
    import config;
    return config::port;
};
```

`import`가 성공하면 그 결과는 가져온 모듈 자체다. 같은 모듈의 후속 가져오기는 이전에 초기화한 인스턴스를 반환한다. 이 결과를 식에서 사용하는 구문과 스코프 시작에 두는 가져오기 선언의 관계는 미정이다 (명세 검토 대화).

```text
// config.sch
// 이 모듈은 초기화 중 InvalidValueError를 전파할 수 있다고 선언한다.
print("config 초기화");
public let port: Integer = Integer.from(readLine());

// main.sch — 가져오기 핸들러 개념 예시
import config handle (_: InvalidValueError) {
    print("포트 번호가 올바르지 않습니다.");
    quit;
};
```

`Integer.from(readLine())`이 `InvalidValueError`를 반환하면 가져오기 핸들러가 실행된다.

초기화에 실패한 모듈은 초기화 완료로 표시하지 않는다. 결점을 처리하고 실행을 계속하면 다음 가져오기에서 모듈의 초기화를 다시 시도한다. 위 예에서 첫 입력이 `oops`이고 다음 입력이 `8080`이면, 첫 결점을 처리한 뒤 다시 가져왔을 때 두 번째 입력을 읽고 `port`가 `8080`으로 초기화된다 (명세 검토 대화).

재시도에서는 실패한 모듈의 본문을 처음부터 실행하고 그 모듈 자신의 바인딩을 새로
초기화한다. 아래는 가져오기 핸들러의 설명용 표기를 사용한다.
[확정 근거](source-review.md#실패한-모듈의-초기화-재시도)

```text
// config.schepf
causes InvalidValueError;
hold localAttempts = 0;
localAttempts = localAttempts + 1;
print(localAttempts);
public let port: Integer = Integer.from(readLine());

// main.schepf
import config handle (_: InvalidValueError) {
    yield import config;
};
print(config::port);
```

표준 출력에 쓴 줄이 남는 조건에서 첫 입력이 `oops`이고 두 번째 입력이 `8080`이면,
첫 시도에서 `1`, 재시도에서 `1`, 가져오기 완료 후 `8080`을 각각 한 줄에 출력한다.

재시도하는 모듈이 가져온 의존 모듈이 이미 초기화에 성공했다면, 그 인스턴스와 상태를 계속 공유한다. 예를 들어 `config`가 `counter`를 가져와 `counter::attempts`를 1 증가시킨 뒤 실패할 수 있다면, 첫 시도의 증가분도 남는다. 첫 시도가 실패하고 두 번째가 성공한 뒤 `attempts`는 `2`다 (명세 검토 대화).

가져오기 실패를 복구하고 해당 이름을 사용하려면 모듈이 필요하다는 조건은 `import`의 계약이다. 일반 핸들러의 반환 규칙에는 그대로 따른다. 모듈을 얻지 못한 실패를 `Fault`로 분류할지는 미정이다 (명세 검토 대화).

가져오기 핸들러에서 모듈을 가져오기의 결과로 제공할 때는 `yield`를 사용한다. 아래 재시도 예에서 오류 검사 문법은 설명용이다 (명세 검토 대화). [구문과 제어 흐름](syntax.md#확정)

핸들러를 마치고 가져오기 다음 문장으로 진행하는 경로에서는 가져오기가 요구하는 모듈 인터페이스를 충족하는 `Module`을 결과로 제공해야 한다. 다음 핸들러는 메시지만 출력하고 `Null`을 반환하므로 `import`에서 컴파일 오류가 발생한다. `quit`으로 실행을 끝내는 경로에서는 모듈 결과가 필요 없다 (명세 검토 대화).

```text
import counter handle (_: ImportError) {
    print("counter를 가져오지 못했어");
};  // 컴파일 오류: 핸들러가 Module을 제공하지 않음
```

```text
import counter handle {
    while import counter is ImportError;
    yield counter;
};
```

핸들러는 원래 모듈과 동일한 모듈 인터페이스를 충족하는 다른 모듈을 결과로 제공할 수 있다. 대체 모듈은 현재 파일이 실제로 사용하는 멤버의 범위와 관계없이 같은 API를 제공해야 한다 (명세 검토 대화).

모듈 인터페이스의 구현은 명시적으로 선언해야 한다. 필요한 공개 멤버와 시그니처가 전부 일치하더라도 구현 선언이 없으면 해당 인터페이스의 구현체로 사용할 수 없다. 예를 들어 원래 모듈이 `CounterModule`을 구현했다면, 대체 모듈도 `CounterModule`의 구현을 명시해야 한다 (명세 검토 대화).

```text
// 원래 모듈과 대체 모듈이 같은 모듈 인터페이스를 충족한다고 가정한다.
import counter handle (_: ImportError) {
    yield import backupCounter;
};

print(counter::attempts);
```

위 예에서 `counter`의 가져오기가 실패하고 `backupCounter`의 가져오기가 성공하면, 이후 `counter` 이름은 핸들러가 제공한 대체 모듈을 가리킨다. 모듈 인터페이스를 선언하는 구문과 핸들러 안에서 가져오기 결과를 식으로 쓰는 구문은 미정이다.

대체 결과는 그 가져오기가 도입한 스코프의 이름에만 연결한다. 다른 스코프에서 `import counter;`를 실행하면 원래 `counter`를 가져오며, 앞선 대체 결과를 재사용하지 않는다. 원래 모듈의 초기화가 실패한 상태라면 일반 재시도 규칙을 따른다 (명세 검토 대화).

```text
scope {
    import counter handle (_: ImportError) {
        yield import backupCounter;
    };
    print(counter::attempts);  // 핸들러가 실행됐다면 backupCounter의 값
};

scope {
    import counter;
    print(counter::attempts);  // 원래 counter의 값
};
```

## 미확정 제안과 미해결 문제

- `number.mathematics::square` 및 `.::`의 정확한 구문, 정적 멤버에 `::`가 필수인지, 이름 충돌 규칙 (§42–45).
- 디렉터리 대표 파일과 초기화, 외부에 재노출되는 조건. §46–48에서 세 가지 방안과 ‘B’를 채택했으나 선택지 본문이 첨부본에 없어 매핑할 수 없다.
- 순환 그룹의 일반적인 초기화 순서, 컴파일 시점에 결정되는 불변 상수의 정확한 판정 범위, 함수 선언을 초기화 전에 사용할 수 있는 조건은 미정이다.
- 모듈 헤더의 상세 문법은 미정이다.
- 모듈 인터페이스와 구현 관계를 선언하는 구체적인 문법은 미정이다.
- 명시적으로 지정하는 `internal` 범위의 해석과 절대 이름의 문법, 동일 모듈을 판별하는 규칙.
