# 기본 값의 인터페이스

[Core 1.0 타입 범위](types.md#core-10의-타입-범위)에 포함하는 기본 값의
연산을 일반 인터페이스로 표현하는 초안이다. 아래 선언은 사용자 제안의
표기를 정리한 것이며, 인터페이스 합성 및 연산자 멤버의 상세 문법은 검토 중이다.
[제안과 범위의 근거](source-review.md#core-10의-기본-타입과-인터페이스)

## 개별 연산 계약

```text
let Addable: Interface = interface<A, R> {
    let infix + = method(another: A): R;
};

let Multipliable: Interface = interface<A, R> {
    let infix * = method(another: A): R;
};

let Subtractable: Interface = interface<A, R> {
    let infix - = method(another: A): R;
};

let Divisible: Interface = interface<A, R> {
    let infix / = method(another: A): R;
};

let Modulable: Interface = interface<A, R> {
    let infix % = method(another: A): R;
};

let RightLogicalShiftable: Interface = interface<A, R> {
    let infix >>> = method(another: A): R;
};

let RightShiftable: Interface = interface<A, R> {
    let infix >> = method(another: A): R;
};

let LeftShiftable: Interface = interface<A, R> {
    let infix << = method(another: A): R;
};

let Intersectable: Interface = interface<A, R> {
    let infix & = method(another: A): R;
};

let Unionable: Interface = interface<A, R> {
    let infix | = method(another: A): R;
};

let Andable: Interface = interface<A, R> {
    let infix && = method(another: A): R;
};

let Orable: Interface = interface<A, R> {
    let infix || = method(another: A): R;
};

let Invertible: Interface = interface<R> {
    let prefix ! = method(): R;
};

let Equatable: Interface = interface<A, R> {
    let infix == = method(another: A): R;

    let infix !== = method(another: A): R {
        return !(this == another);
    };
};

let StrictEquatable: Interface = interface<A, R> {
    let infix === = method(another: A): R;

    let infix !=== = method(another: A): R {
        return !(this === another);
    };
};

let Comparable: Interface = interface<A, R> {
    let infix < = method(another: A): R;
    let infix > = method(another: A): R;
    let infix <= = method(another: A): R;
    let infix >= = method(another: A): R;

    let infix !< = method(another: A): R {
        return !(this < another);
    };
    let infix !> = method(another: A): R {
        return !(this > another);
    };
    let infix !<= = method(another: A): R {
        return !(this <= another);
    };
    let infix !>= = method(another: A): R {
        return !(this >= another);
    };
};

let Stringifiable: Interface = interface {
    let toString = method(): String;
};
```

부정 비교의 기본 구현은 양의 비교 결과를 뒤집는 [기존 부정형 규칙](syntax.md#연산자)을
사용한다. `R`은 제안에 나온 결과 매개변수다. 비교 결과의 부정이 항상 성립하도록
`R`을 `Boolean`으로 고정할지, 어떤 제약을 둘지는 결정해야 한다.

## 기본 타입의 계약 합성

아래 표는 사용자가 제시한 합성 방향이다. `Self`는 각 계약의 수신자다.

| 선언 | 합성하려는 계약 |
| --- | --- |
| `NullType: Interface` | `Stringifiable`, `StrictEquatable<Self, Boolean>` |
| `BooleanType: Interface` | `Andable<Self, Self>`, `Orable<Self, Self>`, `Invertible<Self>`, `Equatable<Self, Self>`, `StrictEquatable<Self, Self>`, `Stringifiable` |
| `IntegerType: Interface` | 다섯 산술 계약, 세 시프트 계약, `Intersectable`, `Unionable`, `Stringifiable` |
| `FloatType: Interface` | 다섯 산술 계약, `Stringifiable` |
| `NumeralType: Type` | `IntegerType \| FloatType` |

정수와 실수 계약의 타입 인수는 아직 모두 정해지지 않았다. 특히 혼합
산술에서 피연산자 타입과 결과 타입을 어떻게 고를지 먼저 정해야 한다.
`NumeralType`으로 제한한 타입 매개변수를 `IntegerType`의 합성에서 쓸 때의
선언 위치와 상호 참조 규칙도 미정이다. `NullType`·`BooleanType`과 값 타입
`Null`·`Boolean`의 관계, 인터페이스 합집합의 사용 범위를 함께 정해야 한다.

## 후속 결정

- 정수 진법과 부동소수점 리터럴의 정확한 표기, 부호의 위치, 타입 문맥과 범위 검사.
- 각 고정 폭 정수의 산술 경계, 시프트의 횟수와 범위, 나눗셈과 나머지의 결점 계약.
  기존 `Integer32`의 규칙은 [자료형과 값](types.md)에 있다.
- `Float32`·`Float64`의 반올림, 특수값, 비교 및 나머지 계약.
- `&&`·`||`의 기존 단락 평가와 인터페이스 메서드의 오른쪽 인수 평가를
  어떻게 통합할지, 시프트 및 비트 연산자의 우선순위, 연산자 기호가 값과
  타입 식에 모두 등장할 때의 해석.
