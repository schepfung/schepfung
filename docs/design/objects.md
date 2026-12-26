# 객체, 인터페이스와 제네릭

발화 번호는 [원문 검토 기록](source-review.md)을 참조한다.

## 객체와 접근 범위

표준의 기본 값이 합성하는 연산 및 문자열화 계약은
[기본 값의 인터페이스](value-interfaces.md)에서 다룬다.

- 클래스와 상속을 지원한다. 인터페이스는 구현을 명시하는 타입 제약이며 구조가 맞는 것만으로 자동 구현되지 않는다. 인터페이스는 인스턴스화할 수 없고 클래스는 가능하다. `Self`와 다중 상속을 허용한다. 부모 계약을 보존하고 값의 허용 범위 제한은 더 좁힐 수 있다 (§57–61, §86).
- 다이아몬드에서 같은 조건의 멤버는 하나면 충분하다. 서로 다른 구현 또는 초기값이 충돌하면 명시적으로 해결한다. `super` 및 부모를 지정한 호출이 논의됐다 (§59–61).
- 클래스 멤버의 기본 접근은 `private`다. `protected`는 선언 클래스와 하위 클래스에, `public`은 외부에도 열려 있다. 두 접근 지정자를 쓰면 읽기, 쓰기 순이다. 불변 객체에 포함된 가변 멤버는 객체를 통해 변경할 수 없으며, 불변 멤버는 가변 객체 안에서도 초기화 이후 불변이다 (§38–39).
- `method`는 수신자 `this`를 사용할 수 있다. 가변 수신자를 요구하는 메서드는 `mutualMethod` 또는 `guardedMutualMethod`로 선언한다. 클래스에서 불변 멤버를 처음 한 번 초기화하는 대입으로 `:=`가 제시됐다 (§12–13, §39–41, §89).

```text
let Person = class {
    public private let age: *Integer = 20;
};
```

이 조각에서 외부 읽기는 허용되고 쓰기 권한은 클래스 내부에 있다.

클래스 안에서 `let name = method(something: Type): AnotherType ! Error { ... };`로 선언한
메서드 멤버의 타입은 `Method<Class>`다. 여기서 `Class`는 해당 메서드의 수신자 클래스다.
인터페이스의 메서드 요구사항은 `let getMethodName: Method<Self> = method(...` 형태로
적어 수신자를 `Self`로 표현한다. `Method @ Callable` 관계를 두고 메서드의 명시적 매개변수는
[`Callable`의 함수 인자 계약](#함수-인자-계약의-별도-타입)을 재사용한다. 매개변수의 위치, 이름, 타입과
기본값에는 같은 계약을 적용한다. 수신자 `Self`는 메서드의 수신자 타입으로 표현한다.
인터페이스의 `method` 선언은 본문을 생략할 수 있다. 본문이 있으면 구현 클래스에서 해당
메서드의 기본 구현으로 사용한다.
메서드 타입의 일반 가변 수신자는 `*Self`로 표현한다. 메서드 선언의
수신자 조건은 다음과 같다.

| 선언 | 호출할 수 있는 수신자 |
| --- | --- |
| `mutualMethod(...)` | 일반 가변 객체 또는 `GuardedMutual` 객체 |
| `guardedMutualMethod(...)` | `GuardedMutual` 객체 |

`GuardedMutual`은 가변 객체에 포함된다. 두 선언 모두 호출 자체는
`receiver.member(...)` 형태를 사용한다. 가드가변 수신자를
`Method<S, P, R>`의 `S`에 표시하는 정확한 타입 표기와
본문 없는 선언의 종결 표기는 별도로 정한다. [수신자와 구간 덧셈 결정](source-review.md#가변-메서드와-구간-덧셈-확정)
[후속 사용자 결정](source-review.md#메서드-멤버의-수신자-타입)

일반 `method`는 가변 객체와 `GuardedMutual` 객체에서도 호출할
수 있다. 본문에서 `this`는 읽기 전용이다. 가드가변 수신자의
상태를 쓰면 [기존 대입 검증과 `Fault` 규칙](memory.md#동적-제약)을
적용한다. 여러 쓰기를 함께 검증하려면 [동시 대입](memory.md#동시-대입의-제약-검사)을
사용한다. 메서드 호출 자체는 동시 대입을 구성하지 않는다. [수신자와 구간 연산 결정](source-review.md#수신자-조건의-축소와-구간-표시)

### 구현의 수신자 조건

메서드 구현은 계약이 허용하는 수신자를 모두 받아야 한다. 같은
수신자 범위를 유지하거나 더 넓은 범위를 받을 수 있다.
`mutualMethod`를 요구하는 계약은 `guardedMutualMethod`로 구현할 수
없다. 반대로 `guardedMutualMethod` 계약은 수신자를 더 넓게 받는
`mutualMethod`나 `method`로 구현할 수 있다. 호출자는 계약이 허용하는
수신자 범위를 기준으로 호출한다. 다른 매개변수 및 반환 계약은
기존 호환성 규칙을 따른다. [정정 및 승인](source-review.md#수신자-일반화와-구간-문자열화-정정)

첫 Core의 클래스 생성은 필드 선언에 적힌 초기값을 사용하는 `Counter()`를, 인스턴스
메서드 호출은 `counter.read()`를 사용한다. `class @ Readable`은 클래스가 인터페이스
계약을 명시적으로 구현한다는 표시다. [사용자 승인](source-review.md#첫-클래스-core-표기)

## 제네릭

- 제네릭을 언어 기능으로 제공하고 `<T @ Comparable>` 및 `<T: Type @ Comparable>` 표기를 허용한다. 같은 타입 변수는 같은 타입을 요구한다. 두 타입을 각각 추론하려면 별개의 타입 변수를 사용한다. 인수뿐 아니라 반환 문맥에서 추론하는 방향도 승인됐다 (§63–69).
- 타입을 매개변수로 받는 일반 함수로 타입을 만드는 구상도 있다. 정적 타입과 메모리 관리를 위해 컴파일 시점에 정해져야 하는 타입이 있다는 방향을 확인했다 (§12, §53–54).

```text
let identity = function<T>(a: T): T {
    return a;
};
let a: PositiveInteger = 10;
let b: Integer = identity(a);
```

`identity(a)`는 `PositiveInteger`다. 그 선언상 기반 타입이 `Integer`라면, 명시적으로 `Integer`를 지정한 바깥 대입에서 확대가 이루어진다. 목적지 타입은 이 예의 `identity(a)` 결과 타입을 바꾸지 않는다. [자료형과 값](types.md#확정)

### 인수 전달과 타입 추론

매개변수 타입이 이미 정해져 있으면, 제약 타입의 인수를 그 선언상 기반 타입인 매개변수에 전달할 수 있다. 제네릭 추론에서는 타입을 자동으로 확대하지 않는다. 동일한 `T`에 서로 다른 인수 타입이 대응했을 때도 두 타입을 확대해 자동으로 맞추지 않는다. 반환 타입이 `T`인 호출에서 명시적인 결과 타입은 그 `T`를 결정하는 데 사용할 수 있다. 이후 각 인수를 결정된 매개변수 타입에 전달할 수 있는지 검사한다 (명세 검토 대화).

```text
let PositiveInteger = Integer > 0;

let add = function<T @ Addable>(a: T, b: T): T {
    return a + b;
};

let a: Integer = 3;
let b: PositiveInteger = 7;

let inferred = add(a, b);              // 오류: T를 자동으로 결정할 수 없음
let wide: Integer = add(a, b);          // T = Integer, b는 기반 타입으로 확대
let narrow: PositiveInteger = add(a, b); // 오류: Integer인 a를 좁혀야 함
```

세 호출은 각각 독립적인 예다. 마지막 호출에서 `a`의 현재 값이 양수라는 사실만으로 `Integer` 타입의 인수를 `PositiveInteger`에 전달할 수는 없다. `Addable` 제약은 이런 축소를 보장하지 않는다.

명시적인 반환 타입이 있으면 반환 표현식의 타입이 그 반환 타입으로 묵시적으로 확대될 수 있는지 검사한다. 허용되는 경우 호출의 결과 타입은 선언된 반환 타입이다 (명세 검토 대화).

```text
let b: PositiveInteger = 7;

let make = function(): Integer {
    return b;
};
```

`make()`의 타입은 `Integer`다. 이 예는 `PositiveInteger`에서 선언상 기반 타입 `Integer`로의 확대가 허용된다는 규칙을 적용한다.

## 호출 가능 타입의 매개변수

초기 안에서는 호출 가능 타입을 `Callable<매개변수 튜플, 반환 타입>`으로
나타냈다. 이후 위치, 이름, 타입과 생략 가능 여부를 함께 표현하는
[별도의 인자 계약 타입](#함수-인자-계약의-별도-타입)을 사용하기로 했다.
아래와 이후 절에 등장하는 `Tuple<...>` 및 `NamedTuple<...>`의 예는
기존 호출 호환성의 설명용 표기다.

```text
let answer: Callable<Tuple<>, Number> = (): Number => 42;
```

### 호출 가능 타입의 매개변수 이름

호출 가능 타입에는 매개변수의 위치와 타입뿐 아니라 이름도 포함된다. 이름과 타입을 나타내는 데 `NamedTuple`을 사용하는 초기 안을 검토했다. 함수값 대입 시 대응하는 매개변수의 이름도 일치해야 한다. 이름을 다르게 공개하려면 새 이름의 매개변수를 받고 원래 함수를 호출하는 래퍼를 정의한다 (명세 검토 대화).

```text
// NamedTuple을 호출 계약에 직접 쓰는 초기 구문 예제
let double = (x: Integer): Integer => x * 2;
let doublePositive: Callable<NamedTuple<x: PositiveInteger>, Integer> = double;
doublePositive(x: positive);

let renamed: Callable<NamedTuple<value: PositiveInteger>, Integer> = double;
// 오류: 목적지의 value와 실제 함수의 x가 일치하지 않음

let doubleByValue = (value: PositiveInteger): Integer => double(value);
doubleByValue(value: positive);
```

`NamedTuple`은 각 요소의 이름을 타입에 저장하는 클래스다. 이름 없는 `Tuple`과의 관계, 타입과 인스턴스의 생성 문법, 필드 접근 문법은 미정이다 (명세 검토 대화).

`NamedTuple`의 필드를 구체화하면 이름, 선언 순서, 요소 타입을 담은 클래스의 `Type` 값을 얻는다. 예를 들어 `Endpoint`는 그 클래스의 타입 값이고, 해당 클래스를 통해 생성한 `endpoint`는 인스턴스다. 함수는 호출 계약에 따라 개별 인수를 배정하며, 그 계약을 표현하기 위한 `Endpoint` 인스턴스를 만들지 않는다 (명세 검토 대화).

### NamedTuple의 생성 예제

사용자가 제시한 설계에서는 컴파일 시점 함수가 이름과 타입의 쌍을 선언 순서대로 받아 클래스를 만든다. 아래에서는 선언에 `compile function`을 쓰고 직접 호출에도 `compile`을 명시한다. `ClassGenerator`, 반복 변수 구조 분해 및 `::new`는 구현 방향을 보여 주는 후보 문법과 API다. 이 예는 생성한 클래스에 필드 순서대로 값을 받는 생성자가 제공된다고 가정한다.

```text
let NamedTuple = compile function(
    nameAndTypes: List<Tuple<String, Type>>
): Type {
    let classGenerator: *ClassGenerator = ClassGenerator::new();

    for name, type in nameAndTypes {
        classGenerator.addField(name, type);
    };

    return classGenerator.generate();
};

let Endpoint = compile NamedTuple([
    ("host", String),
    ("port", UnsignedInteger16),
]);

let endpoint: Endpoint = Endpoint::new("localhost", 8080);
```

`Endpoint`는 클래스 정의의 생성 결과며, 마지막 줄에서 그 클래스의 인스턴스를 만든다. `generator`는 컴파일 시점 평가 안에서만 변경하고, 반환된 `Type`만 `Endpoint`의 상수 값으로 고정한다. 생성 API의 유효성 검사와 같은 필드 명세로 생성한 클래스의 타입 동일성은 미정이다. [컴파일 시점 평가](syntax.md#컴파일-시점-평가)

`compile NamedTuple(fields)`에서 `fields`가 실행 중에만 정해지는 값이면 컴파일 오류다. `NamedTuple`을 호환되는 일반 `Callable`에 담는 것은 허용한다. 그 함수값을 런타임에 간접 호출하면 결과 타입은 `Type ! Error`이며 실제로는 항상 `Error` 객체를 반환한다. 따라서 목적지의 반환 계약은 이 `Error`를 허용해야 한다. 구체적인 오류 하위 타입은 미정이다 (명세 검토 대화).

### 함수 인자 계약의 별도 타입

`NamedTuple`만으로는 함수 호출 시 인수 생략, 선언 시 평가하는 `=` 기본값, 호출 시 평가하는 `?=` 기본값을 표현하기 어렵다. 따라서 `Callable`의 인자 계약은 별도의 함수 인자 타입으로 표현하는 방향으로 바꾼다. 기존 `Callable<Endpoint, String>`은 이름과 타입만 표현하던 초기 안이다. 별도 인자 타입이 위치, 이름, 타입 및 기본값 정보를 어떻게 기술하는지와 빈 인자 계약의 표기는 미정이다. [매개변수 기본값](#매개변수-기본값)

#### Parameter, Callable, Method 선언 초안

[인터페이스 선언 초안](interfaces.schepf)에서 아래처럼 기존 인터페이스,
제네릭 및 제약 표기를 조합한다. 타입 매개변수 이름과 공개 표기는 제안이다.

| 타입 | 계약 |
| --- | --- |
| `Parameter` | 호출의 인자 계약을 분류한다. 각 고정 매개변수의 선언 순서, 이름, 받을 타입과 생략 가능 여부가 계약에 포함된다. |
| `Callable<P, R>` | `P`가 허용하는 호출에 대한 반환 계약 `R`을 가진다. 반환 결점은 기존 호출 가능 타입의 호환성 규칙을 따른다. |
| `Method<S, P, R>` | `Callable<P, R>`의 인자 계약을 재사용하며, 수신자 계약 `S`를 함께 가진다. `S`에 `*Self`를 쓰는 메서드는 가변 수신자가 필요하다. |

예를 들어 빈 인자 계약을 가진 반복자의 `getNext`는 가변 수신자를 요구하고
`T ! IterationEndError`를 반환한다. 이 메서드의 `P`에는 명시 인수가 없고,
수신자는 `S`로 표현된다. 기존 예제의 `Method<*Self>`는 수신자를
보여 주는 설명용 약식이다. 완전한 계약에서 나머지 인수를 추론하여 이 약식을
허용할지는 미정이다.

기본값 자체와 기본값 식은 함수값에 속한다. 간접 호출에서도 인수 생략에
따른 결점을 표현할 수 있어야 하며, 그 정보를 `P`와 `R`에 어떻게
배치할지, 빈 인자 계약과 개별 계약을 어떻게 생성할지는 후속 결정이다.
별도의 `call` 메서드는 이 초안에서 요구하지 않는다. 호출 구문과
인수 배정은 기존 규칙을 사용한다.

#### 이름 하나에 여러 메서드 계약

한 메서드 본문으로 표현할 수 있는 경우에는 기존 합집합 매개변수,
`match getType`, 조건부 반환 계약과 기본값을 조합할 수 있다.
독립적인 인자 계약과 본문을 한 이름으로 제공하려면 `overload`로 묶는다.

```text
class {
    let doThing = overload {
        method(key: Integer32) {
            // 정수 인수의 본문
        },
        method(name: String) {
            // 문자열 인수의 본문
        },
    };
};
```

`overload` 식은 각 `method` 절의 계약을 모두 제공하는 메서드 값을 만든다.
각 절의 인자 계약은 해당 메서드의 매개변수 선언에서 정해진다. 묶음의
타입은 여러 `Method` 계약의 교집합이며, 호출의 반환 타입은 선택된 절의
계약을 따른다.
[교집합의 결정 근거](source-review.md#오버로드-메서드의-교집합-타입) ·
[표기의 결정 근거](source-review.md#overload로-메서드-묶기)

Core 1.0에서는 기존 인수 배정과 타입 검사 규칙을 각 계약에 적용하고,
주어진 호출에 맞는 계약이 정확히 하나일 때만 해당 본문을 실행한다.
맞는 계약이 없으면 호출을 거부하고, 둘 이상이면 모호한 호출로 거부한다.
예를 들어 인수를 모두 생략한 `lookup()`이 기본값을 선언한 여러 계약에
맞으면 호출할 수 없다.
[선택 규칙의 결정 근거](source-review.md#오버로드에서-일치하는-계약의-수)

### 호출 가능 타입과 기본값

`Callable`의 매개변수 계약에는 각 인수를 생략할 수 있는지가 포함된다. 실제 기본값과 그것을 제공하는 식은 담긴 함수값에 속한다. 기본값을 함수 선언 때 계산하는지(`=`), 인수를 생략한 호출에서 계산하는지(`?=`)도 함수값의 동작이다. 나머지 계약이 같으면 두 함수의 기본값이나 기본값 평가 시점이 달라도 같은 `Callable` 타입을 사용할 수 있다 (명세 검토 대화).

```text
let readHttpPort = function(port: Integer = 80): Integer {
    return port;
};

let readHttpsPort = function(port: Integer = 443): Integer {
    return port;
};

readHttpPort();   // 80
readHttpsPort();  // 443
```

두 함수의 호출 계약은 `port: Integer`를 하나 받고 그 인수를 생략할 수 있으며 `Integer`를 반환한다는 점에서 같다. 함수값을 같은 `Callable` 타입에 담아 호출해도 현재 담긴 함수의 기본값이 적용된다. [매개변수 기본값](#매개변수-기본값)

다른 호출 계약도 호환된다면, 인수를 생략할 수 있는 함수를 그 인수를 필수로 요구하는 `Callable`에 담을 수 있다. 목적지 이름을 통해 호출할 때는 목적지의 필수 인수 규칙을 따른다. 아래의 `Parameters<...>`는 인자 계약의 설명용 표기다 (명세 검토 대화).

```text
let readPort = function(port: Integer = 80): Integer {
    return port;
};

let readRequired: Callable<Parameters<port: Integer>, Integer> = readPort;

readPort();                // 80
readRequired(port: 8080);  // 8080
readRequired();            // 컴파일 오류: port가 필요함
```

### 컴파일 시점 호출 계약

컴파일 중에 만들어진 일반 함수가 컴파일 시점 호출 계약을 자동으로 갖지는 않는다. 런타임에 실행할 일반 함수의 본문에서 컴파일 시점 전용 함수를 런타임에 호출하려 하면 컴파일 오류다. 컴파일 시점 전용 함수를 반환하려면 반환하는 함수에도 `compile function`을 명시하고, 반환 타입에 그 호출 계약을 보존한다. `Compile<Callable<...>>`은 이 계약을 표현하기 위해 제시한 표기다 (명세 검토 대화).

```text
let twice = compile function(x: Integer): Integer {
    return x + x;
};

let makeReader = compile function(): Compile<Callable<Tuple<>, Integer>> {
    return compile function(): Integer {
        return twice(21);
    };
};

let read = compile makeReader();
let result = compile read();  // 42로 고정
```

안쪽의 `twice(21)`은 반환된 `compile function`의 본문이 실제로 평가될 때 실행된다. `read`를 만드는 시점과 호출하는 시점은 구분한다. [컴파일 시점 평가](syntax.md#컴파일-시점-평가)

일반 함수값을 `Compile<Callable<...>>`에 담으면 컴파일 시점 전용 호출 계약으로 다룬다. 그 이름을 통해 컴파일 시점에 호출할 수 있고 런타임에는 호출할 수 없다. 호출 결과는 기존 컴파일 시점 평가 규칙에 따라 컴파일할 때 확정돼야 한다 (명세 검토 대화).

```text
let answer = function(): Integer {
    return 42;
};

let read: Compile<Callable<Tuple<>, Integer>> = answer;
let direct = compile answer();  // 42
let indirect = compile read();  // 42
read();                         // 오류: 런타임에 호출할 수 없음
```

`Compile<Callable<...>>`을 받는 컴파일 시점 함수는 위처럼 일반 함수에서 바꾼 값과 처음부터 `compile function`으로 선언한 값을 모두 호출할 수 있다. `Compile`은 허용되는 호출 시점을 제한한다. 함수 본문이 모든 호출에서 컴파일 중에 평가된다는 보장을 요구하지 않으므로, 런타임 상태를 읽는 일반 함수도 담을 수 있다. 실제 호출을 평가하다 런타임 값이 필요해 결과를 확정할 수 없으면 그 호출에서 컴파일 오류가 발생한다 (명세 검토 대화).

```text
let readInput = function(): String {
    return readLine();
};

let read: Compile<Callable<Tuple<>, String>> = readInput;  // 담을 수 있음
let text = compile read();  // 컴파일 오류: 실행 중 입력이 필요함
```

### 호출 가능 타입의 반환 결점

매개변수 타입과 성공 반환 타입이 같다면, 전달하는 함수가 반환할 수 있는 결점이 받는 쪽의 허용 범위에 모두 포함될 때 전달할 수 있다. 결점 없는 함수도 결점이 허용된 자리에 전달할 수 있지만, 받는 쪽에서 허용하지 않는 결점을 하나라도 반환할 수 있다면 전달할 수 없다 (명세 검토 대화).

```text
let call = function(
    read: Callable<Tuple<>, Integer ! InvalidValueError>
): Integer ! InvalidValueError {
    return read();
};

let readFixed = (): Integer => 42;
call(readFixed);  // 허용

let requireClean = function(read: Callable<Tuple<>, Integer>): Integer {
    return read();
};

let readInput = (): Integer ! InvalidValueError => Integer.from(input());
requireClean(readInput);  // 오류: 결점 없는 함수가 필요함
```

```text
let call = function(
    read: Callable<Tuple<>, Integer ! InvalidValueError, FileNotFoundError>
): Integer ! InvalidValueError, FileNotFoundError {
    return read();
};

let readInput = (): Integer ! InvalidValueError => Integer.from(input());
call(readInput);  // 허용: InvalidValueError는 받는 쪽이 허용함
```

받는 쪽의 결점 목록에 상위 오류 타입이 있으면 그 하위 결점도 허용 범위에 포함된다. 예를 들어 `InvalidValueError @ Error`라면 아래 대입을 허용한다 (명세 검토 대화).

```text
let read = (): Integer ! InvalidValueError => Integer.from(input());
let reader: Callable<Tuple<>, Integer ! Error> = read;
```

### 호출 가능 타입의 매개변수 호환성

실제 함수가 목적지 호출 가능 타입의 호출자가 넘길 수 있는 모든 인수를 받을 수 있다면 대입할 수 있다. 대입 후 목적지 이름을 통해 호출할 때는 목적지에 선언된 매개변수 타입을 사용한다 (명세 검토 대화).

```text
let double = (x: Integer): Integer => x * 2;
let doublePositive: Callable<Tuple<PositiveInteger>, Integer> = double;

let positive: PositiveInteger = 7;
doublePositive(positive);  // 허용
doublePositive(0);         // 오류: PositiveInteger가 필요함

let doubleAnyInteger: Callable<Tuple<Integer>, Integer> = doublePositive;
// 오류: doublePositive의 호출 계약은 Integer 전체를 받지 않음
```

### 호출 가능 타입의 성공 반환값

조건부 반환 계약의 조건은 함수 본문에 들어갈 때의 수신자와 인수를
기준으로 한다. 컴파일러는 각 호출의 반환 타입을 컴파일 시점에 결정한다.
호출 지점에서 특정 진입 조건이 보장되면 그 조건의 반환 계약을 적용한다.
한 분기로 좁힐 수 없으면 호출에서 가능한 반환 분기의 성공 타입과
결점을 모두 포함하는 정적 계약을 사용한다. 예를 들어 목록이 비어 있는지
알 수 없으면 인덱싱의 정적 반환 타입에 `EmptyListError`를 포함한다.
[두 번째 일괄 승인 근거](source-review.md#core-1-두-번째-일괄-검토-결과)

함수와 메서드의 반환 타입 위치에는 [`compile`에서 평가할 수 있는
식](syntax.md#컴파일-시점-평가)을 쓸 수 있다. 반환 타입 식은
매개변수를 참조할 수 있으며, 조건부 계약은 수신자와 인수의 호출 진입
시점 정보를 기준으로 한다. 정적으로 값이 확인되는 인수는 컴파일 시점
계산에 쓸 수 있다. 정적으로 값이 하나로 확인되지 않는 조건부 분기는
위의 가능한 반환 계약 규칙을 적용한다.

`if 조건 then 타입 else 타입`은 그중 하나다. 예를 들어
`method(index: Integer64): if this.length > 0 then T else (T ! EmptyListError)`
로 목록 읽기의 반환 계약을 쓸 수 있다. [세 번째 일괄 승인 근거](source-review.md#core-1-세-번째-일괄-검토-결과)

예를 들어 마지막 원소를 제거하더라도 호출 도중의 길이 변화는 그 호출의
계약을 바꾸지 않는다. [목록의 적용 예](collections-and-generics.md#음수-요소-인덱스)

같은 진입 조건에서 구현이 더 강한 계약을 제공하면 인터페이스를 충족한다.
예를 들어 양수 길이에서 결점 없는 반환을 요구하는 분기는, 그 조건에서
모든 반환 경로가 결점 없이 값을 돌려준다고 본문으로 증명해도 충족한다.
구현 선언에 같은 조건을 반복할 필요는 없다. [일괄 승인 근거](source-review.md#core-1-일괄-검토-결과)

나머지 호출 계약도 호환된다는 전제에서, 실제 함수의 성공 반환값을 목적지 호출 가능 타입의 성공 반환 타입으로 묵시적으로 확대할 수 있으면 함수값을 대입할 수 있다. 목적지 이름으로 호출하면 그 결과의 성공 타입은 목적지의 반환 타입이다. 실제 함수의 반환값을 더 좁은 제약 타입으로 바꿔야 하는 방향은 허용하지 않는다 (명세 검토 대화).

```text
let readPositive = (): PositiveInteger => 7;
let readInteger: Callable<Tuple<>, Integer> = readPositive;

let number = readInteger();  // number의 타입은 Integer

let readPositiveAgain: Callable<Tuple<>, PositiveInteger> = readInteger;
// 오류: readInteger의 반환 계약은 PositiveInteger를 보장하지 않음
```

## 가변 타입 매개변수

사용자 정의 함수는 개수가 가변인 타입 매개변수를 받을 수 있다. 가변 인수 각각의 타입과 순서를 보존하며, 서로 다른 타입을 하나의 공통 타입으로 확대하지 않는다. 예를 들어 `pack("hello", 3)`은 문자열과 숫자 리터럴을 그 순서로 담는 튜플을 반환할 수 있다 (명세 검토 대화).

남는 위치 인수를 받을 매개변수에는 `...args`처럼 이름 앞에 `...`를 붙인다. 아래 예에서 `<...Types>`로 타입 열을 선언하고 `Tuple<...Types>`로 펼치는 타입 표기는 후보다 (명세 검토 대화).

```text
let pack = function<...Types>(...items: Types): Tuple<...Types> {
    return items;
};

let packed = pack("hello", 3);  // Tuple<String, LiteralNumber>
```

위 후보에서 `items`는 인수를 순서대로 담은 튜플이다. 가변 타입 매개변수의 최종 구문과 고정 매개변수와의 조합 규칙은 미정이다.

먼저 가변 위치 매개변수 앞의 고정 매개변수를 위치 인수의 왼쪽부터 채운다. 그다음 남은 위치 인수의 오른쪽부터 가변 위치 매개변수 뒤의 고정 매개변수를 채운다. 양쪽 고정 매개변수에 배정하고 남은 위치 인수를 순서대로 `args`에 담는다. 이름 있는 인수로 이미 채운 매개변수는 제외하며, 위치 인수가 배정된 매개변수에는 기본값을 사용하지 않는다 (명세 검토 대화).

```text
let f = function<...Types>(...args: Types, foo: String = "default") {
    // ...
};

f("first");  // foo는 "first", args는 빈 튜플
```

```text
let f = function<...Types>(
    ...args: Types,
    foo: String = "default foo",
    bar: String = "default bar"
) {
    // ...
};

f("first");  // bar는 "first", foo는 "default foo", args는 빈 튜플
```

```text
let f = function<...Types>(
    head: String = "default head",
    ...args: Types,
    tail: String = "default tail"
) {
    // ...
};

f("first");  // head는 "first", tail은 "default tail", args는 빈 튜플
f(tail: "first");  // head는 "default head", tail은 "first", args는 빈 튜플
```

## 이름 있는 인수

호출할 때 이름 있는 인수는 `name: expression`으로 전달한다. 고정 매개변수는 `...args`의 앞뒤 어느 위치에 선언됐어도 이름으로 지정할 수 있다. 먼저 이름 있는 인수를 해당 매개변수에 대응시킨 뒤, 아직 채우지 않은 매개변수에 위치 인수를 배정한다. 단독 `*` 뒤의 매개변수에 이름을 의무화하는 규칙은 철회했다 (명세 검토 대화).

```text
let connect = function(host: String, timeout: Integer): Connection {
    // ...
};

connect("localhost", timeout: 30);
connect("localhost", 30);
```

이름 있는 인수는 선언된 매개변수에 대응한다. 선언에 없는 이름 있는 인수를 가변 인수로 모으는 `kwargs` 기능은 두지 않는다 (명세 검토 대화).

명시된 이름 있는 인수의 표현식은 호출의 인수 값을 구성할 때 호출에 적힌
순서대로 평가한다. 매개변수 선언 순서에 맞게 이름을 대응시키더라도
명시 인수 사이의 평가 순서는 바꾸지 않는다.
[확정 근거](source-review.md#이름-있는-인수의-평가-순서)

```text
let mark = function(n: Integer): Integer {
    print(n);
    return n;
};

let f = function(a: Integer ?= mark(1), b: Integer ?= mark(2)): Integer {
    return a + b;
};

f(b: mark(4), a: mark(8));  // 4, 8을 각각 출력하고 12를 반환
```

이 호출에서는 두 인수를 모두 명시했으므로 기본값 식은 평가하지 않는다.

## 매개변수 기본값

기본값을 선언하지 않은 고정 매개변수는 기본값을 선언한 고정 매개변수보다
앞에 둔다. 첫 `=` 또는 `?=` 기본값 매개변수 뒤에 기본값이 없는 고정
매개변수가 나오는 선언은 허용하지 않는다.
[확정 근거](source-review.md#기본값이-있는-매개변수의-선언-순서)

```text
let valid = function(a: Integer, b: Integer = 1, c: Integer ?= 2) {};
let invalid = function(a: Integer ?= 1, b: Integer) {};  // 컴파일 오류
```

매개변수는 `x: Integer = 0`처럼 기본값을 선언할 수 있다. 일반 기본값 표현식은 함수 선언이 실행될 때 한 번 평가한다. 이후 같은 함수에서 인수를 생략하면 그렇게 정해진 기본값을 사용한다. [타입 기본값](memory.md#타입-기본값)과는 별개의 규칙이다 (명세 검토 대화).

호출 시 평가하는 기본값은 `x: T ?= expression`으로 선언한다. 해당 인수가 생략된 호출마다 표현식을 평가한다. `null`을 비롯한 값을 명시적으로 전달한 호출에서는 기본값을 평가하지 않으며, 전달한 값은 일반 인수 타입 검사에 따른다 (명세 검토 대화).

```text
let fixed = function(id: Integer = nextId()) { print(id); };
fixed();
fixed();  // 위 호출과 같은 기본값을 사용

let dynamic = function(id: Integer ?= nextId()) { print(id); };
dynamic();
dynamic();  // 이 호출에서도 nextId()를 실행
dynamic(id: 100);  // nextId()를 실행하지 않음

let nullable = function(id: Integer | Null ?= nextId()) { print(id); };
nullable(id: null);  // null을 전달하며 nextId()를 실행하지 않음
```

매개변수 이름은 함수 본문의 스코프에 속한다. `?=` 기본값 표현식은
본문에 들어가기 전에 평가되고 그 매개변수 바인딩을 볼 수 없다. 따라서
같은 함수의 다른 매개변수는 선언 순서나 해당 호출에서 값을 명시했는지와
무관하게 참조할 수 없다.
평가할 기본값 표현식이 여러 개면 매개변수 선언 순서대로 왼쪽에서 오른쪽으로
평가한다. 이 순서는 `...args` 뒤의 매개변수에도 적용된다.
[확정 근거](source-review.md#동적-기본값에서-동료-매개변수-참조)

```text
let invalid = function(a: Integer ?= b, b: Integer ?= a): Integer {
    return a + b;
};  // 컴파일 오류

let alsoInvalid = function(a: Integer, b: Integer ?= a): Integer {
    return a + b;
};  // 컴파일 오류
```

기본값 표현식의 결점에도 일반 결점 추적과 처리 의무가 적용된다. 컴파일러가 결점의 처리 또는 선언된 전파를 검사하며, 실제 결점에 대한 핸들러는 표현식을 평가하다 해당 결점이 발생했을 때 실행된다. `=` 기본값의 미처리 결점을 어느 경계에서 전파할지는 미정이다. `?=`의 전파는 아래 규칙을 따른다.

#### 앞쪽 기본값과 뒤쪽 명시 인수의 평가

호출할 함수와 인수 배정을 먼저 정한다. 앞쪽 매개변수의 `?=` 기본값은
뒤쪽 매개변수의 명시 인수보다 먼저 평가한다.
[결정 근거](source-review.md#앞쪽-기본값과-뒤쪽-명시-인수의-평가)

```text
let mark = function(n: Integer): Integer {
    print(n);
    return n;
};

let f = function(a: Integer ?= mark(1), b: Integer ?= 0): Integer {
    return a + b;
};

f(b: mark(2));  // 1, 2를 각각 출력하고 3을 반환
```

명시 인수는 호출에 적힌 순서로 처리한다. 각 명시 인수를 평가하기
직전에 그보다 선언상 앞선 미평가 `?=` 기본값을 선언 순서로 평가한다.
모든 명시 인수 뒤에는 남은 `?=` 기본값을 선언 순서로 평가한다.
전파되는 결점이 생기면 이후 인수와 기본값의 평가를 중단하고 함수 본문에
들어가지 않는다.

예를 들어 `f`의 매개변수가 선언 순서대로 `a, b, c`이고 `b`의
기본값이 `?= mark(2)`일 때, `f(c: mark(3), a: mark(1))`은
`mark(2)`, `mark(3)`, `mark(1)` 순으로 평가한다. [일괄 승인 근거](source-review.md#core-1-일괄-검토-결과)

#### 호출 시 기본값의 결점 선언

매개변수에 선언한 결점은 함수 본문에서도 매개변수 타입의 일부다.
인수를 생략해 `?=` 기본값 식을 평가하는 중에 처리하지 않은 결점이
발생하면, 그 결점은 본문 실행에 앞서 호출의 결과로 전파된다.
정상값을 명시적으로 전달하면 기본값 식을 평가하지 않는다.

```text
let selectPort = function(
    port: Integer ! InvalidValueError ?= Integer.from(readLine())
): Integer ! InvalidValueError {
    return port;
};

let port: Integer ! InvalidValueError = selectPort();
```

본문에서 매개변수의 결점을 처리해 본문의 반환 타입을 `Integer`로
선언할 수도 있다.

```text
let selectPort = function(
    port: Integer ! InvalidValueError ?= Integer.from(readLine())
): Integer {
    return port handle (_: InvalidValueError) { yield 200; };
};

let explicit: Integer = selectPort(port: 8080);
let omitted: Integer ! InvalidValueError = selectPort();
```

`explicit`에는 `8080`이 들어간다. `omitted`를 초기화할 때 입력이
`oops`라면, 기본값 평가에서 발생한 결점이 본문 진입 전에 전파되므로
본문의 핸들러는 실행되지 않는다.
[결정 근거](source-review.md#호출-시-기본값의-결점-선언)

다음 예에서는 동적 기본값을 만드는 변환 식에 핸들러를 붙인다. `port`를 생략하면 변환 결과가 정수일 때만 함수 본문으로 진행한다. 변환 오류가 나면 해당 핸들러가 실행된다 (명세 검토 대화).

```text
let f = function(port: Integer ?= Integer.from(readLine()) handle quit) {
    print(port);
};
```

별도 기본값을 지정하지 않은 매개변수도 타입에 기본값이 있으면 인수를 생략할 수 있게 하는 방안이 제안됐다. `function(id: Integer)`에서 `Integer`에 기본값이 있으면 이를 사용하는 방향이다. `function(id: Integer @ 42)`처럼 매개변수 타입을 적는 자리에서 기본값을 덮어쓰는 방법과, 이 규칙이 필수 인수 및 가변 인수 배정에 미치는 영향은 검토 중이다. [타입 기본값](memory.md#타입-기본값)

## 미확정 제안과 미해결 문제

- 첫 Core의 필드 초기값을 쓰는 생성과 직접 메서드 호출 외에, 인수를 받는 생성자의 표기에는 `new`, `Person.new(...)`, `Person(...)`가 각각 등장한다. 다른 클래스 초기화 구문과 메서드 값에 수신자를 결합하는 세부 규칙은 미정이다 (§11–13, §39–43, §57, §89).
- 무제약 인터페이스를 인터페이스의 기본형으로 삼는 예가 있지만 기본값 정책 자체가 후속 논의에서 재검토됐다 (§58, §95–97).
- 인터페이스 상속과 클래스 상속에 쓰인 `@`의 정확한 문법, 부모 충돌을 해결하는 최종 호출 표기. 가변 객체가 인터페이스의 가변성 요건을 만족할 조건과 `Access` 타입의 역할도 남아 있다 (§57–61, §104).
- 제네릭 추론에서 반환 문맥과 인수 문맥이 충돌하는 일반적인 경우의 우선순위, 타입 이외의 불변 값으로 확장하는 범위. 가변 제네릭은 [가변 타입 매개변수](#가변-타입-매개변수)를 참조한다.
