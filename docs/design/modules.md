# 모듈과 이름공간

발화 번호는 [원문 검토 기록](source-review.md)을 참조한다.

## 확정

- 파일 하나를 모듈로 본다. 모듈 최상위 선언의 기본 접근은 `internal`이다. 클래스에서의 `private` 기본값과 구별한다 (§38–39).
- `internal(%)`은 파일 자체로 제한하며 인자 없는 `internal`의 기본값이다. `internal(.)`은 현재 디렉터리를 나타내며 형제 파일에도 접근을 열어 준다. 그 외 범위는 상대적인 `..` 대신 이름을 직접 지정하는 방향으로 정했다 (§49–52).
- 이름공간 구분을 위한 `::` 계열과 멤버 호출은 구분한다. 단일 콜론은 자료형 주석 때문에 쓰지 않기로 했다. 선택적 가져오기와 별칭을 지원한다 (§42–45).

```text
// mathematics.sch
internal value internalConstant = 10;
public value add = function(a: Integer, b: Integer): Integer {
    return a + b;
};

// main.sch
import mathematics;
import mathematics::{ square as sq, sqrt };
```

두 번째 가져오기 예에서는 모듈이 `square`와 `sqrt`도 공개한다고 가정한다. `main.sch`에서 기본 `internal` 상수에 접근할 수 없다.

## 미확정 제안과 미해결 문제

- `number.mathematics::square` 및 `.::`의 정확한 구문, 정적 멤버에 `::`가 필수인지, 이름 충돌 규칙 (§42–45).
- 디렉터리 대표 파일과 초기화, 외부에 재노출되는 조건. §46–48에서 세 가지 방안과 ‘B’를 채택했으나 선택지 본문이 첨부본에 없어 매핑할 수 없다.
- 명시적으로 지정하는 `internal` 범위의 해석과 절대 이름의 문법. 모듈 로딩 및 초기화 순서.
