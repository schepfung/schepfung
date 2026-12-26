# 가변성, 복사와 수명

발화 번호는 [원문 검토 기록](source-review.md)을 참조한다.

## 확정

- `*T`는 `Mutable<T>`를 나타낸다. 기본 대입과 값 인수 전달은 깊은 복사다. 후속 대입은 수명이 유지되는 변수의 저장 공간에 값을 바꿔 넣는다. 복사한 컬렉션에 이미 들어 있던 주소 값은 원래 대상을 가리킨다. §9의 가변 객체 복사 선택 논의보다 §11–13의 기본 복사 규칙이 우선한다.
- `&a`는 주소 값, `let &alias = &a`는 별칭이다. 별칭에 대입하면 대상에 값을 복사한다. 주소로 접근할 때 `*`로 역참조한다. 저장 공간이 없는 주소로 별칭을 만들 수 없다 (§89–94, §103).
- 지역 변수의 저장 공간은 선언한 스코프가 소유한다. 그 공간을 가리키는 주소가 하나도 없어도 변수의 수명은 선언 스코프가 끝날 때까지 유지된다. `&`로 얻은 주소를 다른 값에 저장하거나 복사해도 대상 변수의 수명은 연장되지 않는다 (명세 검토 대화).
- 섀도잉을 허용한다. 스코프의 저장 공간을 가리키는 참조가 해당 스코프를 탈출하는 경우를 컴파일러가 걸러낸다. 클로저의 포획은 변수 수명을 연장하지 않는다. 지역 변수에 의존하는 함수의 선언은 해당 스코프 안에서 유효하다. 함수를 내보내면서 그 함수가 의존하는 지역 변수의 수명이 끝나는 경우, 내보내는 지점에서 수명 오류가 발생한다 (§9, §14–16, 명세 검토 대화).
- 확정 대입을 컴파일 때 보수적으로 분석한다. 초기화된 변수를 미초기화 상태로 되돌릴 수 없다. 읽을 때까지 초기화를 미루는 기능 제안은 철회했다 (§96–100, §105–106).
- 대입은 변경된 값을 돌려준다. 여러 대입을 함께 검증하고 결과를 원자적으로 넣는 문법이 필요하다. 연쇄 대입의 개별 대입은 별도로 확정되므로 `a = b = c = 10`에서 `a`만 제약을 위반하면 `b`와 `c`는 바뀐 상태로 남는다 (§17–18).

```text
let a: *Integer = 10;
let copy = a;
let pointer = &a;
let &alias = &a;
alias = 11;
// a는 11, copy는 10. *pointer로 a의 값을 읽는다.
```

```text
let reference = scope {
    let number: *Integer = 10;
    yield &number;
};
// 종료된 scope의 number 주소가 탈출하므로 거부한다.
```

```text
let addTax = scope {
    let rate: Integer = 10;

    let localAddTax = function(price: Integer): Integer {
        return price + price * rate / 100;
    };

    print(localAddTax(200));  // rate가 살아 있으므로 유효
    yield localAddTax;       // 오류: scope 종료 이후에도 rate가 필요함
};
```

위 예에서 컴파일러가 오류를 보고하는 위치는 `yield localAddTax`다. 스코프 내부 호출은 수명 규칙상 유효하다.

### 함수가 바깥 지역 변수의 값을 읽는 경우

함수 본문에서 바깥의 가변 지역 변수 `count`를 값으로 읽으면, 함수는 생성
시점의 값을 복사해 사용한다. 아래에서 `readCount()`는 `1`을 반환한다.
[확정 근거](source-review.md#함수가-바깥-지역-변수의-값을-읽는-경우)

```text
hold count = 1;
let readCount = function(): Integer32 {
    return count;
};
count = 2;
print(readCount());  // 1
```

함수 본문의 `*&count`로 원래 저장 공간의 값을 호출 시점에 읽는 표기는
후보다. 함수 생성 시 원래 저장 공간의 주소를 포획하는 표기로 해석할지
검토가 필요하다. 원래 저장 공간을 참조하는 함수에는 아래 수명 규칙을 적용한다.

### 반환값 내부의 참조

컴파일러는 값을 내보내는 지점에서 그 값으로부터 직접 또는 간접으로 사용할 수 있는 참조를 모두 검사한다. 함수가 사용하는 포획 변수뿐 아니라 그 변수를 통해 사용하는 주소의 대상, 튜플·컬렉션·객체에 포함된 주소에도 적용한다. 값을 내보낼 때 수명이 끝나는 저장 공간을 이후에 사용할 수 있는 경로가 있으면 그 지점에서 컴파일 오류가 발생한다 (명세 검토 대화).

```text
let readRate = scope {
    let rate: Integer = 10;
    let pointer = &rate;

    yield function(): Integer {
        return *pointer;
    };
};
```

반환하려는 함수는 `pointer`를 사용하고 그 주소를 통해 `rate`를 사용한다. 두 저장 공간 모두 스코프 종료와 함께 수명이 끝나므로 `yield`에서 오류가 발생한다.

```text
let result = scope {
    let rate: Integer = 10;
    yield (1, &rate);  // 오류: 튜플의 두 번째 원소로 rate에 접근할 수 있음
};
```

### 바깥 저장 공간에 남는 주소

내부 스코프가 끝난 뒤에도 바깥 저장 공간에 내부 지역 변수의 주소를 남길 수 없다. 반환값을 사용하지 않는 경우에도 적용된다 (명세 검토 대화).

```text
let initial: *Integer = 0;

scope {
    let outside: *&Integer = &initial;

    scope {
        let inside: Integer = 10;
        outside = &inside;
    };

    print(*outside);
}
```

안쪽 스코프가 끝나면 `inside`의 수명이 끝나지만 `outside`에 그 주소가 남으므로 이 예는 허용되지 않는다.

안쪽 변수의 주소를 더 오래 사는 변수에 일시적으로 저장할 수 있다. 컴파일러는 안쪽 변수의 수명이 끝나는 각 경로에서, 계속 살아 있는 변수나 값으로부터 해당 주소에 직접 또는 간접으로 접근할 수 있는지 검사한다. 모든 종료 경로에서 그런 참조가 사라졌다면 대입을 허용한다 (명세 검토 대화).

```text
let initial: *Integer = 0;
let outside: *&Integer = &initial;

scope {
    let inside: Integer = 10;
    outside = &inside;
    print(*outside);  // 10
    outside = &initial;
};

print(*outside);  // 0
```

이 예에서는 `inside`가 살아 있을 때만 그 주소를 사용한다. 스코프가 끝날 때 `outside`에는 `initial`의 주소가 저장돼 있고, 그 밖에 `inside`로 이어지는 참조도 없다.

아래에서는 안쪽 스코프가 끝나며 `pointer`가 소멸한다. `initial`을 가리키는 주소를 저장한 변수가 더 이상 없어도 `initial`은 바깥 스코프에서 계속 접근할 수 있다.

```text
let initial: *Integer = 0;

scope {
    let pointer = &initial;
    *pointer = 10;
};

print(initial);  // 10
```

## 가변 주소의 확대 제한

`positive: *PositiveInteger`의 주소를 `let p: &*Integer = &positive;`로 확대할 수 없다. 이렇게 하면 같은 저장 공간에 일반 `Integer` 값을 쓸 수 있게 되어 원래의 `PositiveInteger` 제약을 위반할 수 있다. 주소의 대상 타입은 실제 저장 공간의 타입과 맞아야 한다. 예를 들어 `b: Float64`의 주소를 `let c: &Float32 = &b;`에 담을 수 없다 (명세 검토 대화).

## 변수 선언과 초기화

`let`은 불변 변수, 일반 가변 변수, 가드가변 변수 선언에 모두 쓸 수 있다. `hold`는 일반 가변 변수와 가드가변 변수 선언에 쓸 수 있다. 타입 주석을 생략하면 `let`은 기본적으로 불변 변수를 선언하고, `hold`는 초기식에서 분석한 타입 `T`의 가변 타입 `*T`로 변수를 선언한다. 타입 주석을 지정하면 선언한 타입을 사용한다. 따라서 `hold`에 불변 타입을 명시하면 컴파일 오류가 발생한다. [사용자 결정](source-review.md#let과-hold의-선언-범위)

다음은 설계 규칙을 보여 주는 예제다. `a + 2`는 `Integer`로 분석된다.

```text
let a: Integer = 3;       // 불변 Integer, 초깃값 3
hold b = a + 2;           // *Integer, 초깃값 5
let c: *Integer = a + 2;  // *Integer, 초깃값 5
hold e: *Integer = 4;    // *Integer, 초깃값 4
```

```text
hold d: Integer = 3;     // 불변 타입을 지정했으므로 컴파일 오류
```

가드가변 변수는 `let`과 `hold` 모두로 선언할 수 있다. 가드가변을 기본으로 선언하는 전용 키워드는 두지 않는다. 가드가변을 쉽게 도입하지 않도록 의도한 설계다. [동적 제약](#동적-제약)

가변 변수는 초기화를 생략할 수 있다. 컴파일러는 모든 도달 가능한 경로에서 읽기 전에 대입이 완료됐는지 확인한다. 불변 변수는 초깃값을 반드시 지정해야 한다. [초기화 결정](source-review.md#gettype-타입-분기)

```text
hold n: *Integer;
n = 42;
print(n);  // 42
```

### 타입 기본값

기존 기본값이 있는 타입에도 `T @ foo` 형태로 다른 기본값을 지정할 수 있게 하는 방안이 제안됐다. 이 표기가 원본 타입과 어떤 관계의 타입을 만드는지, 덮어쓴 기본값을 언제 평가하는지는 미정이다 (명세 검토 대화).

## 동적 제약

- 타입 선언에서 사용하는 변수는 불변 변수 또는 `GuardedMutual`이어야 한다. 이 규칙은 제약식과 기본값 표현식에 모두 적용된다. 불변 주소 값이 가리키는 `GuardedMutual` 저장 공간을 참조하는 경우에도 그 대상에 종속된다 (§15–16, §21–25, 명세 검토 대화).
- `GuardedMutual`에 대입할 때 그 변수에 종속된 타입 선언을 후보 값으로 다시 평가한다. 기본값 표현식이 그 변수에 종속되면 함께 다시 평가한다. 후보 타입 조건에 대해 기본값이 있다면 먼저 검증하고, 기존의 해당 타입 값도 검증한다 (§16, §23, 명세 검토 대화).
- 검증 중에는 저장 공간에 기존 값이 유지된다. 종속 타입의 재평가에서는 대입할 후보 값을 사용한다. 검증에 성공하면 대입과 종속 타입 변경을 함께 확정한다. 실패하면 대입에서 예외가 발생하고 기존 저장값과 타입 정의가 유지된다 (명세 검토 대화).
- `GuardedMutual` 대입에서 발생할 수 있는 제약 위반은 반드시 다뤄야 하는 `Fault`다. 대입 결과를 버리거나 함수의 반환값으로 호출자에게 넘길 수 없다. 아래 예제는 검증 실패 지점만 보여 주며, `Fault`의 구체적인 타입 이름은 미정이다. [Fault 처리](execution.md#fault-처리)

```text
let maximum: GuardedMutual<Integer> = 100;

let newValue: Integer.where(function(x: Integer): Boolean { return x <= maximum; }) = 80;

maximum = 50;  // 여기서 오류 발생
```

마지막 대입을 검증하는 동안 `maximum`의 저장값은 100이다. 재평가에서는 후보 값 50을 사용해 `newValue`의 기존 값 80이 `x <= 50`을 만족하는지 검사한다. 검증에 실패하므로 `maximum`은 100, `newValue`는 80으로 유지된다. `maximum`을 일반 가변 타입 `*Integer`로 선언하면 이를 참조하는 타입 선언에서 컴파일 오류가 발생한다.

## 동시 대입의 제약 검사

`minimum, maximum = 20, 80`은 두 저장 공간을 함께 갱신하는 대입이다. 종속 제약과 그 제약을 받는 값을 하나의 후보 상태에서 검사한다. 제약을 받는 값의 저장 공간도 갱신 대상이면 그 공간의 후보 값을 검사하고, 갱신 대상에 포함되지 않으면 기존 저장값을 검사한다. 모든 검증이 성공하면 모든 대입을 함께 확정한다. 하나라도 실패하면 모든 저장값과 종속 타입 정의가 유지된다. `handle`은 동시 대입 전체의 결점을 처리한다 (명세 검토 대화).

오른쪽 식들은 소스에 적힌 순서대로 왼쪽부터 각각 한 번씩 평가한다. 오른쪽 식에서 처리되지 않은 결점이 나오면 이후 오른쪽 식은 평가하지 않으며, 후보 값은 확정되지 않는다. 후보 값이 모두 준비되면 동시 대입에 대한 제약 검사를 시작한다 (명세 검토 대화). [대입의 핸들러 범위](execution.md#대입의-핸들러-범위)

```text
let minimum: GuardedMutual<Integer> = 0;
let maximum: GuardedMutual<Integer> = 100;

let LimitedNumber = Integer.where(function(x: Integer): Boolean { return minimum <= x && x <= maximum; });
let number: LimitedNumber = 90;

minimum, maximum = (20, 80) handle quit;
```

후보 제약 `20 <= x && x <= 80`에서 기존 값 90이 범위를 벗어나므로 제약 위반 `Fault`가 발생한다. 핸들러가 실행될 때 두 경계의 저장값은 여전히 0과 100이다. `handle quit`은 해당 식의 모든 결점에서 제어 흐름을 종료한다. [핸들러의 스코프와 종료](execution.md#핸들러의-스코프와-종료)

동시 대입의 원자성은 대입 대상의 저장값과 그에 종속된 타입의 갱신에 적용된다. 오른쪽 식을 평가하며 이미 발생한 부작용은 대입 검증에 실패하더라도 되돌리지 않는다. 아래 예에서는 오른쪽 함수가 제안 값을 출력하고, 검증이 실패하면 핸들러가 메시지를 출력한다. 마지막으로 두 경계의 기존 값이 출력된다 (명세 검토 대화).

```text
let reportAndReturn = function(x: Integer): Integer {
    print("${x}을 제안합니다.");
    return x;
};

let minimum: GuardedMutual<Integer> = 0;
let maximum: GuardedMutual<Integer> = 100;

let LimitedNumber = Integer.where(function(x: Integer): Boolean { return minimum <= x && x <= maximum; });
let number: LimitedNumber = 90;

minimum, maximum = (20, reportAndReturn(80)) handle {
    print("이거 안됩니다~");
};

print("${minimum} ${maximum}");
```

```text
80을 제안합니다.
이거 안됩니다~
0 100
```

원문의 함수는 `Number`를 입출력 타입으로 썼지만, 이 예에서는 제약 검증에 초점을 맞추기 위해 대상에 맞는 `Integer`를 썼다. 블록 핸들러 표기는 원문 예시를 따른다.

두 오른쪽 식에서 모두 `reportAndReturn`을 호출하면, 같은 초기 상태에서 아래 순서로 출력된다.

```text
minimum, maximum = (reportAndReturn(20), reportAndReturn(80)) handle {
    print("이거 안됩니다~");
};
```

```text
20을 제안합니다.
80을 제안합니다.
이거 안됩니다~
```

다음 예에서는 `number`도 가변형으로 선언하여 같은 대입에서 갱신한다.

```text
let minimum: GuardedMutual<Integer> = 0;
let maximum: GuardedMutual<Integer> = 100;

let LimitedNumber = Integer.where(function(x: Integer): Boolean { return minimum <= x && x <= maximum; });
let number: *LimitedNumber = 90;

minimum, maximum, number = (20, 80, 75) handle quit;
```

후보 범위 `[20, 80]`에는 후보 값 75가 포함된다. 다른 위반이 없다면 세 저장값을 20, 80, 75로 함께 확정한다. 같은 초기 상태에서 후보 값으로 85를 사용하면 검증에 실패하고 세 저장값은 0, 100, 90으로 유지된다.

## 대상이 없는 주소

`nowhere`는 `LiteralPointer` 타입의 값이다. 주소 타입 주석 없이 선언하면 `LiteralPointer`로 추론된다. 주소 타입 `&T`는 대상 저장 공간이 없는 이 값을 포함한다. `nowhere`를 역참조하면 `InvalidAddressError`가 발생한다. 타입 차집합 `&Integer - nowhere`는 해당 값을 배제하므로, 그 타입의 주소를 역참조할 때는 대상 부재에 대한 오류 처리가 필요 없다. 대상 저장 공간에 대한 수명 검사는 여전히 적용된다. 대상이 없는 주소로는 별칭을 만들 수 없다 (§93–94, §103, 명세 검토 대화).

실제 저장 공간을 가리키는 타입 있는 주소를 `LiteralPointer`로 변환할 수 없다. `initial: *Integer`에 대해 `let raw: LiteralPointer = &initial;`과 `LiteralPointer.from(&initial)`은 모두 허용되지 않는다. 주소의 대상 타입과 수명 판정에 필요한 정보를 이 방식으로 지울 수 없다 (명세 검토 대화).

`null`과 `nowhere`는 별개 값이다. `Null`은 일반 값의 부재를 나타내며, `nowhere`는 주소 값으로서 가리키는 저장 공간이 없음을 나타낸다. `&Integer | Null`은 두 경우를 구별할 수 있다 (명세 검토 대화).

`LiteralPointer`의 주소 타입 문맥 적용은 변수에 바인딩된 뒤에도 가능하다. 목적지 주소 타입이 해당 값을 허용하면 변수에 담긴 값을 그대로 대입할 수 있다. 예를 들어 `absent`에 저장된 `nowhere`는 `&Integer`에 대입할 수 있다. `&Integer - nowhere`에는 이 값이 포함되지 않는다 (명세 검토 대화).

```text
let initial: *Integer = 0;

let absent = nowhere;  // getType(absent) == LiteralPointer
let pointer: &Integer = absent;
let safe: &Integer - nowhere = &initial;

let n = *pointer handle (_: InvalidAddressError) {
    yield 0;
};
print(*safe);  // 0
```

`*pointer`의 오류는 핸들러에서 처리돼 `n`에 0을 준다. 마지막 출력은 `safe`가 가리키는 `initial`의 값 0이다. 이 예제는 해당 역참조 규칙을 보여 주기 위해 `initial`의 초깃값을 명시한다.

## 미확정 제안과 미해결 문제

### 수명을 검사하는 주소 제안

`scope` 안의 지역 변수 `b`와 바깥 변수 `a` 중 어느 쪽 주소가
반환될지 실행 시점에 결정되면, 그 결과를 보통 주소로 스코프 밖에 남기는
것은 컴파일 오류다. 기존 [주소 수명 규칙](#바깥-저장-공간에-남는-주소)을
적용한다.

이 경우를 표현할 방법으로 `GuardedPointer`와 `guardedPointerTo`가
제안됐다. 역참조할 때마다 대상이 살아 있는지 검사하고, 수명이 끝났으면
`DanglingPointerError`를 처리할 수 있도록 하는 방향이다. `a`만
가리키는 일반 주소는 이 검사가 필요 없지만, 두 후보를 담는 하나의
결과를 모두 가드된 주소로 다루는 방안이 제시됐다. 사용자 예제는 스코프
안에서 이미 값을 읽어 정수를 반환하므로 탈출 후 역참조를 보여 주려면
가드된 주소를 먼저 반환해야 한다. 공개 타입과 생성·역참조 구문,
일반 주소와의 합류 방식과 Core 1 포함 여부는 미정이다.
[결정 근거](source-review.md#core-1-출력과-제어-흐름-및-연산자)

`&Integer32!`는 대화에서 결점 가능 주소를 설명하는 데 쓴 표기다.
Schepfung 구문에는 이 후행 `!` 표기를 도입하지 않는다. 이 예의
결점 가능 주소 타입은 기존 문법대로 `&Integer32 ! DanglingPointerError`로 쓴다.
[표기 정정](codex-turns.md#turn-pointer-notation-clarification)

사용자는
`let &result = scope { … };`로 주소가 가리키는 변수의 별칭을 만들고자
했다. 성공 경로의 별칭 대상은 선택한 저장 공간이다. 사용자는
`scope`가 끝나 `b`의 저장 공간이 해제되면 바깥의 참조나 별칭으로
그 저장 공간에 접근할 수 없어야 한다고 명시했다. 이 조건은 기존 일반
별칭의 수명 규칙과 일치한다. 후속 발화에서는 가드된 참조를 역참조할 때마다
`DanglingPointerError`가 발생할 수 있다는 방향을 선호했다. 이 방향에서는
별칭을 통해 대상을 읽거나 쓰는 것도 역참조에 해당한다. 대상이 살아
있으면 접근하고, 수명이 끝났으면 접근 전에 결점을 낸다. 결점 가능 주소를
만드는 식의 평가와 역참조 검사를 연결하는 타입 규칙은 미정이다. [역참조 검사 검토](source-review.md#가드된-참조의-역참조-검사)
[사용자 정정](codex-turns.md#turn-guarded-pointer-alias-correction) ·
[수명 조건](source-review.md#스코프-종료-뒤의-별칭-접근)

### 그 밖의 문제

- 동시 대입 핸들러에 오류 객체를 바인딩하고 `e.isCausedBy(&minimum)`처럼 대입 대상의 주소로 원인을 질의하는 API가 제안됐다. 여러 변경이 함께 실패를 일으킬 때의 귀속, 반환 조건과 정확한 API는 미정이다.
- `LiteralPointer`가 `nowhere` 외에 어떤 값을 갖는지와 그런 값의 구체적인 주소 타입 적용 규칙은 미정이다. `nowhere`의 물리적 표현도 미정이다.
- `LiteralPointer`는 대상 타입이나 크기를 정하지 않고 시작 위치를 나타내는 개념으로 구상됐다 (명세 검토 대화). 타입 있는 주소에서 변환하는 경로 없이, 실제 위치를 나타내는 값을 어떤 방식으로 생성할지와 역참조 요건은 미정이다.
- OS 등 저수준 용도로 원시 메모리 연산을 별도로 제공할지 미정이다. 앞서 제안한 특별한 메모리 접근에 필요한 권한, 주소를 얻는 경로, 읽기·쓰기 및 수명 규칙은 결정되지 않았다.
- 개별 내장 타입이 제공하는 기본값, 사용자 정의 기본값의 선언 구문과 최초 평가 시점, 클래스 생성 시 기본값을 덮어쓰는 범위는 확인이 필요하다 (§11·§13, §16, §18, §95–97).
- 가드가변의 공개 구문, 검사 순서 및 깊이 제한의 구성 방식. 약 1,000단계 한도를 선호했고 순환 자체를 금지할지는 확정되지 않았다 (§17–20). `GuardedMutableAccess`와 별도의 `Access` 제약은 후보 단계다 (§53–55, §104).
- 참조 개수 추적과 탐색 없는 회수를 선호했다. §34의 ‘2번’이 가리키는 방식은 첨부본에서 확인할 수 없다. 스코프 소유의 지역 변수 외에 별도 공유 소유권을 제공할지, 제공한다면 회수 시점과 순환을 어떻게 처리할지는 남아 있다 (§9, §28, §33–35).
- 얕은 복사를 별도로 제공할지, 중첩 가변성 및 참조의 세부 타입 규칙도 남아 있다.
- 함수가 바깥 변수를 [값으로 읽는 경우](#함수가-바깥-지역-변수의-값을-읽는-경우)와 원래 저장 공간을 주소로 읽는 경우를 구분하는 표기 및 혼용 규칙은 검토 중이다.
