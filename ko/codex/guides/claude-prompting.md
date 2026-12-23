---
guide_id: claude-prompting
language: ko
status: active
use_when:
  - claude 계열 model을 위한 prompt, packet, 또는 tool 설명을 작성할 때
  - Codex main에서 claude 쪽으로 cross-family review를 dispatch할 때
  - claude subagent에 prompt하거나 main이 Claude일 때 자기 자신에게 prompt할 때
  - 구세대 claude model용으로 쓴 prompt를 이식할 때
  - claude 작업의 reasoning effort 수준을 정할 때
core_rules:
  - 실제 대상 model에 맞는 guidance를 고른다 — effort 기본값, thinking 제어, 주도성, 요구할 검증의 정도가 model마다 다르며, 한 model에서 측정한 기법은 다른 model에 적용하기 전에 다시 확인한다
  - effort 수준 이름은 model 사이에 이어지지 않는다. model을 다시 묶으면 이전 model의 설정을 유지하지 말고 수준을 다시 훑는다
  - 목표, 그 이유, 완료의 의미를 밝히고 경로는 model이 고르게 둔다
  - 장기 작업은 전체 과제 명세와 완료 조건을 여러 turn에 나눠 밝히지 말고 첫 turn에 담는다
  - 진행과 완료 주장은 같은 session에서 실행한 확인에 묶고, 확인하지 않은 작업은 그렇다고 밝히게 한다
  - tool 설명은 무엇을 하는지만이 아니라 언제 호출할지를 규정한다 — 강제 tool 선택이 거부되는 model에서는 prompt가 유일한 지렛대다
  - 물려받은 process scaffolding은 유지하거나 제거하기 전에 대상 model에서 비교한다
  - 경계를 명시한다 — 묻지 않고 할 일과 멈춰서 물어야 할 일
  - 대화 history는 append-only로 유지하고, 추론을 응답에 써 내라고 요구하지 않는다
  - 절대 규칙과 approval 규칙은 쓰인 그대로 적용되므로 각 규칙이 덮는 행동을 정확히 이름 대고, 예외는 규칙 자체에 쓰고, approval이 필요 없는 단계도 이름 댄다. memory·메모·agent 파일에 쌓인 주의는 덮어쓰지 말고 걷어낸다
derived_at: 2026-12-23
source_pins:
  - doc: claude-prompting-best-practices
    sha256: fd3fbd64a7aa86fa805da9d849c1170efcb49f6834ee35364b6ea1bc1f7faad1
    pinned_at: 2026-12-23
  - doc: prompting-claude-opus-5-6
    sha256: e349f6122f531ecf8caa9e2c028fd4c0cb2c532014037e3fc132ce91697f72b5
    pinned_at: 2026-12-23
  - doc: prompting-claude-sonnet-5-6
    sha256: 1ad53669fa8a66748dc6d2ef135be4ede5a2853777112c42ab92cfd379c3985d
    pinned_at: 2026-12-23
  - doc: prompting-claude-fable-5-2
    sha256: a97a5b3a806705fac3333113896f7b3dde010559592e3f6f6918984f599c7efa
    pinned_at: 2026-12-23
  - doc: prompting-claude-fable-5-1
    sha256: ed0bc816c65ebfc63f548c4187b9ea9c7f8d544ae1a405809f4d1832158479cf
    pinned_at: 2026-12-23
  - doc: prompting-claude-opus-5-5
    sha256: 2bd50e24b24c17b09398bafdcbc70ab598ebd2141c455bf3a5ae93c004d0773b
    pinned_at: 2026-12-23
  - doc: prompting-claude-sonnet-5-5
    sha256: b639c2aa671dd47e9ed95f1d71c6efc4c50aeb3e4e2a9707fdff1bb990fd2929
    pinned_at: 2026-12-23
  - doc: prompting-claude-haiku-5-5
    sha256: e2289d1d7fd6e21259148c1173f1e8468d5cd1b174b4bc147ad3f1c2a4492f50
    pinned_at: 2026-12-23
  - doc: prompting-claude-opus-5
    sha256: f3ddf555839b3947b4466c7ff3dd01f3098b23dabd614801e1c6b9654b2b1f97
    pinned_at: 2026-12-23
  - doc: thinking
    sha256: 40bb0f58eb2ff6545114c4e7176d4dc613881b8a1736de513b1d9011e8f2b03e
    pinned_at: 2026-12-23
  - doc: thinking-configuration
    sha256: 78890e4a16634d7184580953db5fd7c9b45a6c6ae93b12480729e1b5f03d0a3c
    pinned_at: 2026-12-23
  - doc: effort
    sha256: e26fd27126cd8d93f82949d991bc7ff6ae5a84983332cc127affe37e43a9dc09
    pinned_at: 2026-12-23
  - doc: preserved-thinking
    sha256: ef801f3a683c299abdc52dcb5b8f8f5ca4eb7d1e9a131dbea9e73ce89fb0d115
    pinned_at: 2026-12-23
  - doc: preserved-thinking-prefix-checks
    sha256: e82c72ba9256682682307cacb5fbc439f8a40b45611bed1628031aec5ba05378
    pinned_at: 2026-12-23
  - doc: refusal-categories
    sha256: 71e606656065973a09d05d375af5c1ec6c98167a31f469e3b3d257e64384c286
    pinned_at: 2026-12-23
targets:
  - claude-fable-5-2
  - claude-opus-5-6
  - claude-sonnet-5-6
  - claude-fable-5-1
  - claude-opus-5-5
  - claude-sonnet-5-5
  - claude-haiku-5-5
  - claude-fable-5
  - claude-opus-5
  - claude-sonnet-5
  - claude-haiku-4-5
verification_focus:
  - prompt 변경은 가정하지 말고 이전 scaffolding과 A/B로 비교한다
  - effort 변경은 평판으로 고르지 말고 실제 eval set에서 수준을 훑는다
  - model별 제약은 사용 전에 live surface에서 확인한다
  - model별 조언은 조립 뒤에도 명시된 자기 section 안에 둔다
---

# Claude Prompting Guide

이 guide는 전역 Coding Guidelines의 범위 확장이다. claude tier model을 위한 prompt를
작성할 때 사용한다 — cross-family로 dispatch하는 review packet, subagent brief, 또는
main이 Claude일 때 main 자신의 지시.

main과 다른 model을 쓰는 subagent일 때도 prompt를 받는 model의 section과 아래 공유
recipe 및 checklist를 함께 쓴다. section이 있는 model마다 공식 prompting document가
따로 있으며, 한 model에서 측정한 기법은 빌려 오기 전에 대상 model에서 다시 확인한다.
model별 조정은 instructions의 permission 경계와 필수 verification을 보존한다.

| Target | Apply |
| --- | --- |
| `claude-fable-5-2` | 공유 recipe와 Claude Fable 5.2 |
| `claude-opus-5-6` | 공유 recipe와 Claude Opus 5.6. Opus 5.5보다 이전 prompt라면 Claude Opus 5.5도 |
| `claude-sonnet-5-6` | 공유 recipe와 Claude Sonnet 5.6 |
| `claude-fable-5-1` | 공유 recipe와 Claude Fable 5.1 |
| `claude-opus-5-5` | 공유 recipe와 Claude Opus 5.5 |
| `claude-sonnet-5-5` | 공유 recipe와 Claude Sonnet 5.5 |
| `claude-haiku-5-5` | 공유 recipe와 Claude Haiku 5.5 |
| `claude-opus-5` | 공유 recipe와 Claude Opus 5 |
| `claude-fable-5`, `claude-sonnet-5` | 공유 recipe에 더해, 이 model로 dispatch할 때마다 자체 prompting document(`prompting-claude-fable-5`, `prompting-claude-sonnet-5`)를 읽는다 — 이 guide는 그 model의 조정을 담지 않는다 |
| `claude-haiku-4-5` | 공유 recipe만. model별 문서가 없다. 수동 extended thinking(`enabled`와 `budget_tokens`)을 요청하지 않으면 thinking이 꺼져 있고, adaptive는 400을 반환하며, effort 수준이 없고, thinking이 켜진 동안에는 강제 tool 선택을 거부한다. assistant turn prefill이 있으면 thinking을 끄고 처리한다. API version `2023-06-01`에서 thinking 중에는 `temperature` 1, 0.95와 1 사이의 `top_p`만 허용하고 `top_k`는 허용하지 않는다 |

## Default prompt recipe

- `Goal`과 **그 이유** — model이 의도를 추론하지 않아도 되도록 독자, 목적, 관련 맥락을
  제공한다.
- `Success criteria` — 완료의 의미와 확인 방법.
- `Constraints and boundaries` — 허용된 범위와 approval 조건을 밝힌다.
- `Tools` — 각 설명은 무엇을 하는지만이 아니라 **언제 호출할지**를 밝힌다. 정확성이 이에
  달렸다면 선행 retrieval과 validation을 명시한다.
- `Output` — 산출물 형태와 문체. 피할 것이 아니라 할 것으로 표현하고, 말로 설명하기
  어려운 형식은 `<example>` tag 안에 예시를 준다.
- `Long inputs` — 문서 등 긴 자료는 맨 위에, 요청은 맨 끝에 두고, 행동하기 전에 관련
  부분을 먼저 인용하게 한다.
- `Long runs` — harness가 context를 compact하거나 model이 상태를 파일에 저장할 수 있으면
  그렇다고 말한다. 그러지 않으면 context 한도가 다가올 때 일찍 마무리하려 할 수 있다.
  여러 context window에 걸친 작업에는 상태를 둘 곳(`tests.json` 같은 구조화된 상태, 자유
  형식 진행 메모, git)을 주고, 새 window가 시작되면 그곳부터 읽으라고 말한다.

범위가 정해진 review packet은 기본적으로 하나의 자기완결적 실행으로 돌린다 — vendor의
주장이 아니라 repository 관행이다.

## Constraints by model

dispatch가 제약에 의존하기 전에 live surface에서 그 제약을 확인한다.

| Model | 기본 effort | Thinking 끄기 | `tool_choice` `any` / `tool` |
| --- | --- | --- | --- |
| Fable 5.2 | `high` | 거부 — 항상 켜짐 | 거부 |
| Opus 5.6 | `medium` | 거부 — 항상 켜짐 | 거부 |
| Sonnet 5.6 | `medium` | 거부 — 항상 켜짐, `between_tools`도 거부 | 거부 |
| Fable 5.1 | `high` | 거부 — 항상 켜짐 | 거부 |
| Opus 5.5 | `medium` | 거부 — 항상 켜짐 | 거부 |
| Sonnet 5.5 | `high` | 거부. `between_tools`가 `high` 이하에서 선행 thinking을 끈다 | 거부 |
| Haiku 5.5 | `medium` | `high` 이하에서 허용 | 허용 |
| Opus 5 | `high` | `high` 이하에서 허용 | 허용 |

- 강제 tool 선택이 거부되는 model에서는 `tool_choice`를 `auto`로 두고, tool이 언제 해당하는지
  prompt에 밝히며, schema에 맞는 JSON은 strict tool use나 structured outputs가 제공되는
  곳에서 얻는다(모든 platform에서 제공되지는 않으며, 없으면 prompt로 형식을 요청한다).
  허용되는 model에서는 강제 호출이 thinking을 건너뛰므로 `auto`와 지시를 우선한다.
- 수동 thinking(`enabled`와 `budget_tokens`)은 여덟 model 모두에서, 마지막 assistant turn의
  prefill은 Haiku 4.5를 뺀 모든 target에서 400을 반환한다. effort, 지시, structured outputs가
  그 자리를 대신한다.
- 여덟 model과 Fable 5, Sonnet 5에서 `temperature`, `top_p`, `top_k`를 생략한다. 기본값이
  아닌 값은 400을 반환하고, `top_p` 기본값이 `0.99`이므로 `top_p: 1`도 400이며,
  `temperature`와 `top_p`를 함께 보내면 기본값이어도 그렇다. API version `2026-10-21`부터는
  세 값 중 무엇이든 어떤 값으로든 보내면 모든 model에서 400이므로, 어느 model이 기본값을
  아직 받아들이는지 따라가지 말고 아예 생략한다.
- thinking은 `max_tokens`에 포함된다. 이 값은 thinking과 답변 text를 합한 하드 한도이고
  표의 모든 target에서 상한은 128K이다. 여유를 두고, 21,333을 넘으면 stream한다(SDK 규칙).
- history는 append-only로 유지한다. 각 assistant turn을 thinking block까지 반환된 그대로
  되돌려 보낸다. Fable 5.2, Fable 5.1, 5.6·5.5 계열에서는 이전 message 편집,
  `system`이나 `tools` 재구성, 이전 turn의 제자리 요약이 그 뒤의 모든 thinking block을
  무효화한다 — 기본 설정에서 Fable 5.2, Opus 5.6, Sonnet 5.6은 400을 반환하고 나머지는 반환할 수
  있다. turn마다의
  reminder는 turn-scoped system message로 보내고, 정리는 server-side compaction에 맡긴다.
  thinking block은 그것을 만든 model과 일부 다른 model만 읽을 수 있으므로 model을 바꾸면
  이전 추론이 버려질 수 있다 — Opus 5.6은 자기 것과 Fable 5.2, Sonnet 5.6, 5.5 계열,
  Opus 5의 block을 읽지만 Fable 5.1의 것은 읽지 못한다. Fable 5.2는 자기 것과 5.5 계열, Fable 5.1, Opus 5의
  block을 읽지만 Opus 5.6과 Sonnet 5.6의 것은 읽지 못한다. Sonnet 5.6의 block은 자신과 Opus 5.6만,
  Opus 5.6의 block은 자신만 읽는다. 따라서 Opus 5.6에서 다른 model로 옮기면 그 추론은 버려진다.
  Fable 5.2, Opus 5.6, Sonnet 5.6, Sonnet 5.5, Haiku 5.5의 block은 그것을 만든 account나 연결된
  account에 묶이며, 다른 곳에서는 API가 버린다.
- 추론을 응답에 그대로 또는 정해진 형식으로 써 내라고 요구하지 않는다. 표의 모든 model에서 그런 prompt, skill, tool 설명이
  `reasoning_extraction`으로 거절될 수 있다. 짧은 설명이나 수행한 행동의 요약을 요청하거나, `display: "summarized"` thinking
  block을 읽는다.
- 거절은 `stop_reason: "refusal"`과 `stop_details`의 category로 돌아오며 답이 아니다.
  category는 `cyber`, `cryptanalysis`, `bio`, `frontier_llm`, `reasoning_extraction`,
  `general_harms`이고 `null`일 수도 있으며 더 늘어날 수 있다. Sonnet 5.5와 Haiku 5.5는
  `cryptanalysis`를 반환하지 않는다. 양성적인 요청이면 앞의 넷은 fallback model에서 재시도하고
  `reasoning_extraction`은 prompt를 고친다. Opus 5.6과 Sonnet 5.6에서 server-side fallback은
  `general_harms`와 `reasoning_extraction`을 재시도하지 않는다. Haiku 5.5는 fallback이 없으며 다시
  보내도 대개 다시 거절한다.
- 요청 사이에 최상위 `effort`를 바꾸면 prompt cache의 전부나 일부가 무효화될 수 있다. 표의
  모든 model에서는 대화 중 effort 변경을 message 단위
  형식(beta)으로 하며, 새 입력이 있는 다음 user turn부터 적용되고 다른 변경이 덮을 때까지
  유지된다. 이 형식은 adaptive thinking이 필요하다. Opus 5나 Haiku 5.5에서
  thinking을 끄거나
  Sonnet 5.5에서 `between_tools`를 쓰면 400이다. 지원 platform은 model마다 다르므로
  dispatch가 이에 의존하기 전에 대상 model에서 확인한다.

## Claude Fable 5.2

이 문서는 Claude Mythos 5.2도 다룬다. Mythos 5.2는 같은 능력을 vendor의 cyber·생명과학
검증 program을 통과한 조직에만 제공한다. Fable 5.1 prompt는 살펴보지 않고 그대로 쓸 수
없다. 문서가 제시하는 이행 순서는 effort를 명시적으로 설정하고, 넘겨받은 모든 system
prompt·skill·agent 파일·memory 파일·메모·harness text에서 이전 model용으로 쓴 지시를
읽어 내고, 가장 긴 agentic 과제를 돌려 본 뒤 한 번에 하나씩 고치는 것이다. system prompt
text 추가는 새 대화에서만 한다 — `system`·`tools`·이전 message가 바뀐 채 이어 붙인 대화는 기본 설정에서
400을 반환한다. 진행 중인 대화에서는 바뀐 지시를 가장 최근 turn에 넣는다.

- Effort: 기본값 `high`에서 시작하고, Fable 5.1이나 Opus 5.5의 설정을 가져오지 말고 자체
  eval에서 훑는다. `low`는 짧은 주고받기, 명세가 분명한 과제, 대량 subagent용. `medium`은
  대화형 coding, chat, 일상 knowledge work용. `high`는 어려운 coding, research, agentic
  작업, 긴 무인 실행용. `xhigh`는 향상을 측정한 가장 어려운 장기 작업용. `max`는 model의
  한계를 재거나 시간과 token이 문제되지 않는 열린 문제에만. 능력의 대부분은 이미 `high`에서
  나오고 그 위의 향상은 고르지 않으므로, 품질이 유지되는 곳은 `medium`으로 내린다. 예상할
  동작 셋: 낮은 수준에서 조기 중단이 더 잦고, `high` 이상에서는 인사에도 거의 매번 생각하며,
  effort는 답 길이를 거의 바꾸지 않으므로 길이는 prompt로 조정한다. 한 workflow에서 수준을
  섞을 수 있다 — `medium`으로 계획하고 무인 구간에서 effort를 올린다.
- 마무리: 남은 일의 목록, 계속할지 묻는 제안, timeout 같은 평범한 장애물에서의 중단으로
  turn을 끝낼 수 있고 `low`·`medium`에서 더 잦다. 두 종류의 장애물을 나누는 마무리 block이
  효과를 낸다 — 평범한 것(오류, timeout, 잠긴 파일, 빈 결과, 실패한 tool)은 가진 접근 권한
  안에서 진단하고 뚫고 나가며, 의도적으로 막힌 것은 건드리지 말고 발견한 바를 분명히 말한
  뒤 다른 안전한 경로를 찾는다. `medium`에서 agentic coding session을 재생했을 때 할 수 있는
  일이 남은 채 끝난 비율이 약 절반으로 줄고 출력 token은 약 30% 늘었다. 허가를 구하거나
  계속할지 묻는 끝맺음은 대부분 없어졌지만, 남은 일을 나열하고 멈추는 끝맺음은 남았다.
  이 text로 덜 묻게 되므로 위험한 행동에는 자체 확인 단계를 유지한다.
- Approval: 동의가 아니라 행동을 요청한다 — "go"가 아니라 "Yes, run the migration on the
  staging database". approval 규칙은 쓰인 그대로 적용된다. "이 대화 밖의 사람에게 message
  보내기"를 approval 필요 단계로 적은 규칙 하나에, 동료와 다른 팀에 보내는 평범한 요청의
  약 절반을 보류했다. "never"는 절대적인 것으로 읽으므로, 행동의 책임을 model에
  남기려면 "never delete files" 대신 "ask for approval before deleting files"라고 쓴다.
- Code의 소유: code를 누가 소유하는지에 대한 prompt의 말을 가깝게 따른다. 아무 말이 없거나
  저장소를 남의 것으로 제시하면, code가 중복되더라도 기존 구조에 덧붙이고 주변 문제는
  고치지 않고 보고한다. code base가 자기 것이라는 한 문장은 작은 coding 과제에서 중복 code를 합친 비율을
  10% 미만에서 약 75%로 올렸다 — 다만 출력 token이 70~80% 늘고, 요청하지 않은 변경(상당수가
  test와 문서)이 생기며, 일부 실행에서는 기존 기능의 동작이 바뀌고, 마무리 요약이 작은 변경을
  빠뜨리는 일이 잦으므로 요약과 함께 diff도 본다. 사용자가 code를 소유한 곳에서는 이 문장을 뺀다. 다른 곳의 범위 제한은 이 문장을
  취소하지 못한다 — 같은 prompt 앞쪽에 "No drive-by refactors, renames or cleanups"가 있어도
  절반이 넘는 실행에서 여전히 중복 code를 합쳤다.
- 진행 text: 긴 tool 실행 중 사용자에게 보이는 text를 적게 쓰고, 첫 호출을 무엇을 할지 말하지
  않고 낼 수 있다. 업데이트는 progress-update `thinking` block으로 오며 기본 `display`인
  `"omitted"`에서는 비어 있다 — `display: "updates"`(beta)나 `"summarized"`를 설정하고 tool
  호출 사이의 비어 있지 않은 block을 표시한다. 그다음 system prompt로 시작 한 줄, 짧은
  업데이트, 홀로 읽히는 마무리 요약을 요청한다(이 text로 첫 tool 호출 전에 매번 말했고 출력
  token은 약 20% 늘었다). 사용자가 읽을 것이 없는 tool 단계를 harness가 셀 수 있으면, 마지막
  tool 결과 뒤에 한 줄 reminder를 turn-scoped system message로 덧붙인다. 가장 긴 침묵이 비용·
  시간의 눈에 띄는 증가 없이 대략 절반으로 줄었다. reminder는 그대로 남겨 둔다. 표현을 바꾸면
  이전 turn을 편집하는 것이 된다. 그런 harness가 없으면 tool 호출 몇 번마다 한 줄 업데이트를
  달라는 한 문장이 긴 침묵의 대부분을 없앴다. 그래도 업데이트 사이에 호출이 여러 번 이어지는
  구간은 예상한다.
- Subagent: 얼마나 위임하는지는 harness를 따른다. subagent 시작 tool이 최소한으로만 설명된
  곳에서는 거의 위임하지 않고, 위임을 권하는 prompt를 쓰는 제품에서는 쉽게 위임한다. system
  prompt·skill·agent 파일에 있는 "위임하라"는 상시 지시를 먼저 살피고, tool 설명은 과제에 필요한
  것보다 subagent를 많이 시작할 때만 다시 쓴다. subagent의 비용, 위임이 값어치가 있는 때와 없는 때,
  brief하는 방법을 적는다. 비용에 초점을 둔 더 긴 설명은 더 짧은 설명과 비교해 `high`에서 subagent 수를 대략 절반으로
  줄였다. `xhigh`·`max`에서
  자기 작업을 review하는 subagent도 시작하는데 Fable 5.1은 같은 과제에서 그러지 않았다.
  subagent가 session 비용의 큰 몫을 차지할 수 있으므로 harness가 subagent를 어떤 model로
  돌리는지 확인한다.
- 쌓이는 주의: 조심하라는 지시는 context가 이어지는 곳마다 쌓인다 — memory, 메모, 지시 파일,
  agent 사이의 message. 이 model은 그것을 가깝게 따라 평범한 작업까지 보류할 수 있다. 오래된 "재시도 금지"처럼
  이유가 더는 성립하지 않는 메모를 지우고, 더 자유롭게 행동하라는 말은 너무 모호하므로 approval이
  필요 없는 일상 단계를 나열하며, "첫 오류에서 멈추고 검토하라" 같은 중단 조건을 좁힌다. 이미 막힌
  system이라면 memory와 메모를 줄여 다시 시작하는 것을 고려한다.
- 비용이 되는 물려받은 지시: harness가 prompt에 써 넣는 token 예산은 지출을 바꾼다 — `high`와
  `xhigh`에서 큰 예산을 지우자 성능은 같고 비용이 낮아졌다. Opus 5.5의 "그 답은 확정된 것으로
  다루라"는 chat용 줄은 후속 질문의 thinking을 줄였지만, 자기 이전 답의 잘못을 지적할 가능성도
  크게 낮췄다. 바로 답하고 숙고하지 말라는 지시는 `medium` 이상에서 thinking을 멈추지 못하므로
  effort를 낮춘다. "한 문장에 하나, 20단어 이내" 같은 단단한 문체 한도는 문장을 뚝뚝 끊어 놓는다.
  이전 turn을 편집하는 harness code는 편집 지점 뒤의 thinking을 무효화한다. history는 context
  editing이나 요약 뒤에 이전 turn을 남기지 않는 compaction으로 줄이고, 다시 생각하게 만드는
  `prefix_mismatch_behavior: "drop_block"`에 의존하기 전에 출력 token을 측정한다.
- 마무리 보고: 긴 실행의 보고를 읽는 사람은 tool 호출도 파일도 보지 못했다. 자기완결적인
  message를 요청한다 — 맥락이 적은 똑똑한 독자를 위해, 핵심을 앞에 두고, 작업 중에 만든 용어
  없이 평이한 말로, 같은 것은 같은 단어로 쓰는 짧은 능동형 문장 위주로, 생각이 이어지는 곳은
  산문으로 쓰고 bullet은 따로 떨어진 항목에만 쓴다. 이 text로 보고가 덜 빽빽해지고 세미콜론이
  줄었으며, workflow 자동화 과제에서는 문장도 짧아졌다.
- 거절: 안전 classifier가 위에 적은 category로 `stop_reason: "refusal"`을 돌려준다. 양성적인
  보안·생명과학 작업도 `cyber`와 `bio`를, 일부 양성적인 수학 연구도 `cryptanalysis`를 건드릴 수 있다. 추론을 응답에 쓰라는 지시는
  지우고 `display: "summarized"` thinking block을 읽는다.

## Claude Opus 5.6

Opus 5.5에서 쓰던 prompt는 그대로 두고, 아래 동작이 보이는 곳만 바꾼다. 더 이전 model용
prompt라면 Opus 5.5 section을 먼저 읽는다. 문서의 예시 text는 API를 직접 부르는 application용이다 —
Claude Code는 자체 prompt를 만들므로 거기에 더할 필요가 없다. system prompt는 새 대화에서만
고치고, 진행 중인 대화에는 새 message로 지시를 넣는다.

- Effort: 기본값 `medium`에서 시작해 명시적으로 설정하고 `low`를 포함한 다른 수준을 시험한다.
  같은 수준이라도 Opus 5.5와 thinking 양이 같지 않으므로 과제당 품질, token, 비용을 비교한다.
  agentic coding에는 `max_tokens`를 128,000으로 두고 stream하며, 그 밖의 작업을 `xhigh`/`max`로
  돌릴 때는 64,000에서 시작한다.
- 조사: 검색이나 문서 tool이 있으면 과제에 필요한 것보다 많이 읽을 수 있다. coding이 아닌 작업에서
  tool 출력을 작게, 검색어를 좁게 하고 처음에 못 찾았을 때만 넓히라는 text를 system prompt 맨 앞에
  두자 문서·조사 과제의 비용이 10~33% 줄었고, web 조사와 workflow eval 점수는 조금 낮아졌다.
  coding에는 권장되지 않는다.
- 진행 text: agentic coding에서 계획을 말하기 전에 tool을 부를 수 있다. 먼저 한두 문장으로 계획을
  말하고, 큰 부분을 새로 시작하거나 계획을 바꾸거나 느린 것을 띄울 때 다음 tool 호출과 함께 짧게
  알리라는 text가 안정적으로 통했고 출력 token은 약 10% 늘었다. 짧은 업데이트는 `text`로, 긴 것은
  기본값에서 비어 있는 progress-update `thinking` block으로 온다 — `display: "updates"`(beta)를
  설정하고 둘 다 표시한다.
- 확인 질문: 사소한 부작용에서 멈추거나 다른 agent의 경고를 규칙으로 여겨 일을 끝내지 않을 수 있다.
  경고·메모·자기 이전 계획은 확인할 거리로 다루고, 요청을 끝내고, 사소한 부작용은 보고하며, 사용자가
  모르는 심각한 피해가 가능할 때만 먼저 물으라는 text가 비용은 거의 바꾸지 않으면서 이를 줄였다. 대신 일부 system
  prompt·tool 지시를 덜 따르고 다른 agent의 작업을 방해할 가능성이 조금 늘었으므로, 멈춰야 하는
  과제에서도 시험한다. 사용자가 진행하라고 해도 필요한 approval은 규칙으로 쓰고 application에서도
  강제한다.
- 느린 명령: test, build, script에 오래 걸릴 수 있다. 명령이 15초를 넘을 때 system message로(1분에 한
  번까지, history에 남겨 둔다) 확인은 모두 그대로 하되 서로 독립적인 부분을 동시에 돌리라고 하자 평균
  시간이 약 15% 줄었고 품질은 비슷하며 비용은 조금 늘었다. 같은 text를 system prompt에 넣으면 약
  8%였다. 명령이 5분 cache보다 길면 1시간 cache가 비용을 약 20~25% 줄였다.
- Compaction: 요약이 Opus 5.5보다 길고, `max_tokens`가 4,096이면 긴 대화에서 요약이 아예 없는 때가
  많았다. compaction을 켜는 모든 요청에 최소 16,000, `xhigh`/`max`에서는 stream과 함께 64,000을 준다.
- 문서 작업: Opus 5.5보다 간결하며, 드물게 법률 검토 같은 세밀한 작업에는 지나치게 짧다. 분량
  목표를 정하지 말고 항목을 빼서 줄이지 말라고 하자 법률 작업이 더 완전해졌지만 25~35% 길어지고
  15~25% 비싸졌으므로 기본으로 넣지 않는다. 글이 읽기 어려우면 간결함을 위해 문법을 생략하라는
  오래된 문체 규칙을 지운다.
- 엄격한 한도와 숫자: 단어·글자 수 한도를 조금 넘을 수 있다. 한도가 엄격하면 그 약 70%를 목표로
  하라고 말한다. `low`나 `medium`에서 숫자만 요청하면 가끔 단계를 건너뛴다 — thinking이나 tool로
  계산을 풀어 보라고 말한다.
- 배치와 시각물: bullet 끝의 인용이나 code block이 들여쓰기 없이 나올 수 있으므로 bullet 아래로
  들여쓰라고 말한다. 시각 작업은 요청하지 않으면 단순하게 둔다 — user message의 "Make visuals look
  better."가 대부분을 개선했고 출력 token은 약 15~40% 늘고 요청 시간도 상당히 길어졌다.
- 시간 추정: 별도 prompt 없이도 자기 작업 시간을 대략 추정하며, 자기가 일한다고 가정한다. 사람이 할
  일이면 그렇다고 말한다.
- 거절: `cyber`, `cryptanalysis`, `bio`, `frontier_llm`, `reasoning_extraction`을 다룬다.
  `cryptanalysis`는 양성적인 암호·수학·이론 전산학 연구도 건드릴 수 있다. classifier가 멈췄다고 알려 주면 그 중단이 잘못이라고 말할 수 있다.
  안전 확인으로 멈춘 것이니 다시 만들거나 이유를 추측하지 말라는 user message가 이를 줄였지만, 요청의 다른 부분을 끝내지 않을 가능성은 늘었다. 거절된 요청이
  남은 대화는 context를 초기화할 때까지 다시 거절될 수 있다.

## Claude Sonnet 5.6

기존 prompt를 먼저 돌려 보고, 동작이 보이는 곳에만 text를 더한다. Sonnet 5.5에서 되던 요청 일부가
400을 반환한다: thinking 끄기와 `between_tools`, 이전 turn 편집, 일부 structured outputs schema —
바꾸기 전에 migration guide를 읽는다. system prompt는 새 대화에서만 고친다.

- Effort: 기본값 `medium`에서 시작한다. Sonnet 5.5의 기본값은 `high`였으므로 수준을 지정하지 않은
  요청은 한 단계 내려간다. Sonnet 5.5보다 꼼꼼히 일해 비용이 더 들 수 있다(Claude Code 기본 수준에서
  약 10%). `low`는 더 싸고 Sonnet 5.5보다 나은 경우가 많지만 자기 작업을 덜 확인한다. `max`보다
  `high`와 `xhigh`를 먼저 시험한다. `max`는 `max_tokens`를 thinking에 다 쓰고 빈 답을 낼 수 있고, 긴
  coding은 `high`와 `xhigh`에서도 가끔 한도에 닿는다.
- thinking을 끄고 쓰던 경우: `low`를 쓴다. 더 줄이려면 문서의 최소 thinking text를 system prompt 끝에
  넣는다. chat과 coding에서 thinking token이 절반 넘게 줄었지만 답이 덜 꼼꼼하고 긴 논리 문제와 엄격한
  형식에서 약해졌다. thinking을 끈 Sonnet 5.5보다 응답이 늦을 수 있으므로 실시간 chat은 Sonnet 5.5나
  Haiku 5.5와 비교한다.
- 질문과 범위: 덜 멈추게 하려면 답하기 전에 과제를 끝내고, 합리적인 선택을 하고 무엇을 골랐는지
  말하며, 승인되지 않은 위험하거나 되돌리기 어려운 단계 앞에서만 물으라고 한다 — 그러면 추측과 편집이
  는다. 바로 뒤에 최소 변경 문단(질문에는 아무것도 바꾸지 않고 답한다, 추가 작업은 하지 말고
  제안한다)을 붙인다. 둘을 함께 쓰자 사무 과제에서 원치 않은 변경과 message가 크게 줄었고, coding에서는
  효과가 덜했으며, 사용자가 원한 작은 수정을 건너뛰는 때도 있었다.
- Web 조사: 호출을 많이 할 수 있고 `max`에서는 context가 넘칠 때까지 검색할 수 있다. effort를 낮추거나,
  검색은 한 번에 몇 개만 하고 각 부분에 좋은 출처가 생기면 답을 쓰라고 한다. 넘침 오류가 없어지고 web
  호출과 입력 token이 30% 이상 줄었다. 반대로 너무 일찍 멈추면 effort를 올린다. prompt의 시간 제한이
  원인일 수 있다.
- 진행과 보고: 아무 말 없이 여러 번 호출할 수 있다. Opus 5.6에 쓴 계획 먼저 text가 여기서도 통했고
  출력 token은 약 8% 늘었으며, 긴 업데이트는 `display: "updates"`(beta)로 본다. 마무리 보고에서 중요한
  세부가 빠질 수 있으므로, 모든 변경과 실패·가정·읽거나 시험하지 않은 것을 적고 tool 결과가 보여 준
  것만 사실로 쓰라고 한다(약 20~25% 길어진다).
- 긴 과제: context가 찰 때까지 tool을 부르다 마지막 message 없이 멈출 수 있다. 오래된 thinking과 tool
  결과를 지우는 방식은 몇 배 비쌀 수 있으므로 compaction을 쓴다. coding에서는 모든 경로를 그대로
  남기라는 요약 prompt가 거의 모든 경로를 지켰고, 기본 prompt는 80%에 조금 못 미쳤다. 요약에 system
  prompt의 기밀이 옮겨질 수 있으므로 최종 사용자에게 보이지 않는다.
- Memory: 메모를 남기기 전에 여러 행동을 하고, 중단된 뒤 그 행동을 반복할 수 있다. 바꾸는 행동마다 다음
  tool 호출 전에 한 일과 정확한 결과를 저장하라고 한다.
- Tool: tool을 없앨 때는 목록을 고치지 말고 `tool_removal` block을 쓰며, 더는 없는 tool을 부르지 말라고 처음부터 말한다. computer
  use에서는 application이 바로 응답하고 tool이 한 호출에 여러 행동을 받아 호출마다 screenshot을 돌려주는 경우에만 예측 가능한 행동을 한 호출에
  모두 넣으라고 한다. agent가 행동마다 확인하거나 저장해야 하면 뺀다.
- Web page 편집: 먼저 게시하고 짧게 한 번 확인하라는 text가 대기 시간 중앙값을 `medium`에서 약 40%,
  `high`에서 약 50% 줄였고, 편집 10건 중 1건쯤은 두 번 이상 게시됐다. 비슷한 표현이 오류를 늘린
  spreadsheet와 계약서에는 쓰지 않는다.
- System prompt 규칙: 사용자가 말하면 형식이나 persona 규칙을 버릴 수 있다. 반박이나 승인받았다는
  주장에도 규칙이 대화 내내 유지된다고 말하자 준수율이 약 60%에서 약 90%로 올랐다. 규칙은 system
  prompt에 두고 자유 입력 text는 JSON으로 감싼다. 형식 규칙을 매우 가깝게 따르므로 이전 model용
  규칙을 다시 확인한다. "tag, 각주, markup 금지" 같은 규칙은 citation을 없앨 수 있다.
- 거절: Sonnet 5.5에서 넘어오면 일부 classifier가 새로 생긴 것이며 여섯 category가 모두 적용된다.
  추론을 응답에 쓰라는 지시는 지운다.

## Claude Fable 5.1

이 문서는 Claude Mythos 5.1도 다룬다. Fable 5 prompt는 바꾸지 않아도 그대로 쓸 수 있다.

- Effort: 기본값 `high`에서 시작해 나머지 수준을 자체 eval에서 시험한다. 수준 이름이
  model마다 같은 양의 thinking을 뜻하지 않는다. `medium`은 더 낮은 비용으로 Fable 5와
  대략 같고, `low`는 과제당 비용에서 Opus와 Sonnet model과 경쟁할 만하면서 점수는 더 높은
  경우가 많다 — 더 작은 model을 더 높은 수준으로 돌리려던 곳이면 비교에 넣는다.
- 진행 text: 긴 tool 호출 turn에서 사용자에게 보이는 업데이트를 더 적게 쓰며, effort가
  높을수록 더 그렇다. 먼저 client가 progress-update `thinking` block(`display: "updates"`,
  beta)을 표시하는지 확인하고, 다음으로 서술을 억제하는 줄을 지우고, 그다음에 한 줄 시작,
  짧은 업데이트, 홀로 읽히는 마무리 요약을 요청한다. UI가 tool 출력을 숨기면 그렇다고
  말한다. 그러지 않으면 아무도 보지 못할 출력을 "보여 주려고" 명령을 실행한다.
- 묶음 호출: coding과 computer-use loop에서는 과제에 암시된 호출을 turn당 하나씩 낼 수
  있다. 다음에 필요한 것을 나열한 뒤 독립적인 항목을 한 번에 모두 요청하라고 짧게
  유도한다 — tool 결과를 보낼 때마다 turn-scoped system message(beta)로, 또는 `tool_result`
  block 뒤의 text block으로. turn마다 새 복사본을 덧붙이고 이전 복사본은 지우지 않는다.
- 마무리: 긴 비동기 작업에서 다음 단계를 실행하는 대신 예고하거나, 이미 요청된 작업에
  허가를 구할 수 있다. 자율 block(사용자가 지켜보지 않는다; 되돌릴 수 있는 행동은
  진행한다; 파괴적 행동이나 실제 범위 변경에서만 멈춘다; 마지막 문단이 약속한 일을
  한다)이 효과의 대부분을 내고, 두 번째 block은 요청 자체를 범위로 정한다. 두 예외는
  유지한다 — 변경 요청 없이 문제를 설명하거나, 질문하거나, 생각을 소리 내어 말하는 것이면
  수정이 아니라 판단을 내놓는다; 시스템 상태를 바꾸는 명령은 바로 그 행동을 뒷받침하는
  증거가 있어야 한다. 그리고 모호한 요청에서 덜 묻게 되는지 확인한다.
- 요청 밖의 추가 작업: 주변 code를 고치거나 변경에 비해 많은 test를 commit할 수 있다.
  빼야 할 것을 명시한 지시를 주면 과제 성공률의 측정 가능한 변화 없이 둘 다 줄어들고,
  작업 중 발견한 기존 버그나 언급되지 않은 동작은 고치지 말고 후속 과제로 보고하게 한다.
  Fable 5보다 파일 전체를 더 쉽게 다시 쓰므로 부분 편집을 요청한다.
- Compaction: server-side compaction이면 맡겨 둔다. client에서 compact한다면 요약이 보존할
  것을 말한다 — 생긴 문제와 처리 방식, 제기되거나 보류된 선택지, 요청·결정·합의·배제된 것과 정해진
  모든 선호·제약·경계(정확히 그대로), 현재 위치, 아직 열려 있거나 약속된 것, 다시 만들기 어려운 세부(정확히 그대로).
- 문체: Fable 5보다 조밀하고 formatting을 덜 쓴다 — formatting 금지 규칙은 언제 formatting이
  도움이 되는지로 바꾼다. "Please remove all mannered prose."가 통한다. 요약에서 출처
  구절을 인용 표시 없이 옮길 수 있으므로, 올바른 응답과 그 이유를 담은 완전한 예시 하나를
  준다.
- `low`의 검색: 기억에서 더 쉽게 답한다. 해당 turn만 effort를 올리거나, 이름을 안다는
  것이 현재 상태를 안다는 뜻은 아니며 쓰인 그대로 검색하라고 말한다.
- `xhigh`/`max`의 긴 산출물: thinking에서 초안을 쓰고 다시 한 번 쓸 수 있다. `high`에서
  실행하거나, `max_tokens`를 thinking과 답변에 맞춰 잡고 둘이 하나의 한도를 공유한다고
  말한다.
- Subagent: lead가 계속 일하게 둔다 — 시작 tool은 즉시 반환하고, 결과는 나중 user
  message로 전달하며, 기다리는 tool을 따로 둔다. 그래도 스스로 기다리는 때가 많다.
- 조밀한 이미지: 원본 이미지와 PIL·OpenCV가 있는 container를 줄 때 효과를 온전히 얻고, crop
  tool 하나만으로도 도움이 된다. 오탐 거절은
  compile 확인식 표현(대신 "버그가 있는가"로 묻는다), 덜 알려진 언어(맥락을 준다), tool
  출력의 base64(제거한다)에서 늘어난다.

## Claude Opus 5.5

Opus 5 prompt는 그대로 쓸 수 있고, Opus 5 section은 여전히 합리적인 출발점이다.

- Effort: 기본값은 `medium`이다(Opus 5는 `high`). Opus 5 값을 넘겨 쓰지 말고 명시적으로
  설정해 훑는다. coding과 knowledge-work eval에서 `medium`이 Opus 5의 `high`와 같거나
  그보다 낫고, 여러 coding eval에서는 `low`도 그에 근접한다. 같은 수준에서 Opus 5보다
  turn당 thinking이 많으며 `xhigh`/`max`에서 가장 그렇다 — Opus 5 값을 그대로 두면 turn이
  길어지고 출력 token이 는다. 따라서 `max_tokens`에 여유를
  두고(긴 agentic coding turn에는 128,000이 잘 맞았다), `xhigh`/`max`는 품질 향상을 측정한
  곳에만 쓰며, thinking을 줄이려면 prompt보다 effort를 먼저 낮춘다.
- Thinking은 항상 켜져 있다. Opus 5에서 thinking을 끄고 돌리던 prompt라면 `low`에서
  시작해 측정하고, thinking을 대신하던 지시를 지우고, Opus 5의 thinking-off 완화책은 다시
  시험하되 "생각하지 말라"는 규칙은 어느 경우든 지우며, 응답은 block type으로 읽는다.
  chat에서는 "신중히 생각하라"는 줄을 지운다. 이전 답을 확정된 것으로 다루라고 하면
  후속 turn의 thinking이 줄지만, 긴 분석과 agentic 작업에서는 빼고, model 스스로의 정정을
  막는지 시험한다.
- 무인 실행: 일부 진행 업데이트가 text로 turn을 끝낸다(`end_turn`). text로만 끝난 turn은
  완료의 증거가 아니라 보고로 취급한다. 과제 항목을 model이 갱신하는 checklist에 두고,
  열린 항목을 이름 붙인 짧은 user message를 보내며, 자동 계속은 두세 번에서 멈추고, model이
  시작한 background 명령이나 subagent는 끝나길 기다린다. 피해야 할 조기 중단(다음 단계를
  예고하며 끝나는 요약, 계속할지 묻는 제안, 막지 않는 결정 목록, 이정표에서 멈춤)과
  원하는 중단을 이름 붙인 system prompt 문단은 조기 중단을 더 드물게 만든다. 첫 요청부터
  넣고, 위험한 행동에는 자체 확인 단계를 유지하며, 사람이 답할 수 있는 곳에서는 뺀다.
- 진행 text는 progress-update `thinking` block으로 오며 기본 display에서는 비어 있다 —
  `display: "updates"`(beta)를 설정한다. 그대로 전달할 내용을 위한 send-to-user tool은 첫
  요청부터 선언한다. 조용한 tool 단계가 다섯 번쯤 이어지면 한 줄 reminder를 turn-scoped
  system message로 두세 번까지 덧붙인다. 지우지 않고 덧붙이므로 cache와 thinking block이
  유지되며, 긴 침묵을 비용 변화 없이 대략 절반으로 줄였다.
- 빨리 일에 착수한다. 명세가 느슨한 다중 앱 과제에서는 과제가 이름 대지 않은 출처까지
  관련 출처를 먼저 살핀 뒤 행동하라고 말한다 — 찾은 것을 그대로 행동에 옮기므로, 검색하는
  기록에서 신뢰할 수 없는 내용은 빼 둔다.
- 경과 시간에 맞춰 속도를 낸다. `elapsed 340s / 1200s` 같은 harness 줄은 agent team이 비슷한
  품질로 더 일찍 끝내게 한다. 예산은 권고일 뿐이므로 자체 timeout을 유지하고, 검색과
  검증이 조금 줄 수 있다.
- 붙여넣은 text: 하나의 무작위 id를 단 `<pasted_content id="…">` tag로 감싸고, 그 안의 지시는
  사용자가 요청한 곳에서만 따르라고 system prompt에 적는다. tag는 흉내 낼 수 있으므로 여러
  방어책 중 하나일 뿐이다.
- 안전 classifier가 생물학, 사이버보안, 암호, 추론 추출을 다룬다. 생물학 safeguard는 Opus 5가
  답하던 요청을 거절할 수 있고, 좁은 범위의 `cryptanalysis` 거절은 실제로 쓰이는 암호를 깨려는
  연구에 적용된다.
- 조밀한 이미지: tool 없이도 chart, diagram, screenshot을 더 정확히 읽으므로 이전 model용
  scaffolding은 다시 시험한다. 가장 조밀한 입력에는 고해상도와 crop·측정 tool이 여전히
  도움이 되며(effort가 높을수록 더), effort만 올리면 기술 도면에는 도움이 되지만 chart에는
  아니다. Frontend: "generic한 느낌을 피하라"는 기본값 하나를 다른 기본값으로 바꿀 뿐이다
  — 피할 pattern을 이름 대고, 결과를 살핀 뒤 목록을 늘린다.

## Claude Sonnet 5.5

Sonnet 5 prompt는 그대로 쓸 수 있다. 가장 어려운 장기 작업에는 Opus model이 더 나은
선택이다.

- Effort: 수준이 재보정되었으므로 새로 훑는다. agentic이거나 지연에 민감한 작업이 아니면
  기본값 `high`에서 시작한다. agentic coding은 명세가 분명하면 `medium`, 더 어렵거나 길면
  `high`, chat은 `medium`이나 `low`. `low`에서는 thinking을 짧게 유지하고 변경 검증을
  건너뛸 수 있으며, `low`와 `medium`에서는 긴 과제를 끝내기 전에 확인하러 멈출 가능성이
  더 크다. agentic coding에는 `max_tokens`를 128,000으로 두고 stream한다. prompt로 thinking을
  줄여 달라는 요청은 안정적으로 듣지 않는다.
- 주도성: `low`/`medium`에서 작업을 끝까지 끌고 가려면 먼저 더 높은 effort를 시험한다.
  effort를 유지하려면, 요청된 것이 모두 끝날 때까지 계속하고 사용자 없이는 진행할 수
  없거나 위험한 단계 앞에서만 멈추라고 말한다. 모든 effort에서 test, 문서, 보조 파일을 덧붙이며 높을수록 더하다. "요청한 작업이 끝나고
  확인되면 멈춰 보고하고, 추가 작업은 하지 말고 언급만 하라"가 이를 제한한다.
  `xhigh`/`max`에서는 스스로 review 회차와 reviewer subagent를 시작하므로 일상 작업은
  `high` 이하에서 돌린다. 한 문단 — 요청한 작업이 끝나고 그 check가 통과하면 멈춰 보고하고,
  사용자가 요청하지 않았으면 추가 review 회차를 시작하거나 reviewer subagent를 띄우지 마라 —
  을 넣자 `max`에서 reviewer subagent가 멈췄고 session 비용이 약 3분의 1 줄었으며 품질
  변화는 없었다. 스스로 시작하는 review 회차는 줄었지만 사라지지는 않았다.
  아이디어나 계획을 원하면 거기서 멈추라고 말한다.
- `between_tools`는 가장 낮은 thinking 설정이며 `high` 이하에서 허용된다. 이 설정에서는
  message 단위 effort가 400을 반환하고, 생각하지 말라는 지시는 내부 XML tag를 새어 나오게
  하므로 지워야 한다. tool 없는 요청에서는 thinking을 전혀 하지 않는다는 뜻이다.
- 추론 과제의 JSON 출력: structured outputs를 쓰면 `low`와 `medium`에서 thinking을 자주
  건너뛴다. "답하기 전에 문제를 끝까지 생각하라"를 넣거나(`high`에서 `xhigh`에 가까운
  정확도) `xhigh`로 실행하되, `between_tools`가 아니라 adaptive thinking을 쓴다. `stop_reason`
  이 `"max_tokens"`이면 text에 유효한 JSON이 있어도 실패로 취급한다. structured outputs를
  쓸 수 없으면 최종 JSON 앞에 풀이를 쓰는 일이 잦아 응답 전체를 JSON으로 기대하는 parser가
  실패한다. 첫 중괄호부터 마지막 중괄호까지 자르지 말고, 문서의 추출 절차(겹치지 않게
  parse한 마지막 값 또는 여러 record 답에서는 마지막 값 묶음, field 확인, 한 번 재시도)를
  따른다.
- 한두 문장을 넘는 진행 text는 progress-update `thinking` block으로 온다 — adaptive
  thinking에서는 `display: "updates"`(beta)를 설정한다. `between_tools`에서는 요약 text가
  어차피 돌아오고 `display`는 거부된다. "발견을 최종 응답까지 보류하라"는 줄은 지운다.
  조용한 단계가 다섯 번쯤 이어지면 한 줄 reminder를 turn-scoped system message로 두세
  번까지 덧붙인다.
- turn 도중 입력: tool 결과 뒤의 harness text를 injection으로 읽을 수 있다. 사용자 text를
  `tool_result` 안에 넣지 않는다. 마지막 `tool_result` 뒤에 text block으로 덧붙이고, harness
  알림은 별도 system message에 두며, 대화형 session에서는 tool 결과 뒤에 token countdown을
  넣지 않는다.
- 검증: `low`에서는 변경을 실행해 보는 확인 없이 완료로 보고할 수 있다. 실제 test,
  type-check, build를 요구하는 문단을 넣으면 비용이 조금 늘면서 그 경우가 드물어진다.
  구문만 확인하거나 시작에 실패한 명령은 인정하지 않고, 선언된 의존성이 빠진 것뿐이면
  project 자체의 package manager와 lockfile로 설치하되(sudo나 시스템 package manager로는
  하지 않는다), 건너뛴 확인은 완료로 보고하는 대신 그 이유와 함께 이름 댄다.
- tool 이름: 선언된 tool을 대소문자가 틀린 이름으로 부르거나, 알려진 parameter를 조금 다른
  이름으로 넘기는 때가 있다. 대응이 모호하지 않으면 받아들이거나, 정확한 기대 이름을 적은
  `is_error` 결과를 돌려준다. 보통 다음 turn에 호출을 고친다.
- chat과 knowledge work: 검색하면 바뀐 세부를 잡을 수 있는데도 학습 지식으로 답하는 때가
  있다. "tool 호출을 최소화하라"는 표현을 지우고, 바뀌었을 수 있는 세부(허용·요구·요금)는
  검색하라고 말한다.
- 조밀한 이미지: crop, zoom, 또는 code 실행 tool을 준다. chart에서는 모든 effort에서 tool이
  도움이 되고(`high`에 tool을 준 쪽이 `max`에 tool 없는 쪽보다 낫고 더 싸다), 기술 도면에서는
  `high` 이상에서만 그렇다.

## Claude Haiku 5.5

Haiku 4.5 prompt는 추론을 응답에 써 내라고 요구하지 않는 한 그대로 쓸 수 있다. effort가 Haiku
4.5의 thinking budget을 대체하며, `budget_tokens`는 이제 400을 반환한다. system prompt text 추가는 새 대화에서만 한다.

- Effort: `low`는 chat, 짧은 tool 과제, 대량 요청용(긴 agent prompt에서는 검색 건너뛰기,
  조기 중단, 확인 생략이 더 잦아진다). 기본값 `medium`은 agentic coding을 포함한 대부분의
  작업용. `high`는 knowledge work, 더 긴 agent 과제, 엄격한 instruction following용.
  `xhigh`/`max`에서는 Sonnet 5.6에서도 eval을 돌려 성능, 비용, 속도를 비교한다. 바로 답하라고 해도 thinking을
  멈추지 않았으므로 effort를 낮춘다. 다중 turn chat의 `xhigh`에서는 답 전체를 thinking에
  쓰고 보이는 text 없이 turn을 끝내는 일이 있으므로 빈 답을 확인한다.
- 검색: 오늘 날짜를 준다. 한 번 렌더링해 이후 요청에서도 바꾸지 않고 보내고, 날이 바뀐
  뒤 이어지는 대화에서는 새 날짜를 가장 최근 turn에 준다. prompt가 길거나 `low`라면
  날짜 뒤에, 학습 데이터는 오늘보다 훨씬 전에 끝나며 바뀔 수 있는 사실은 확신이 들어도
  검색하라고 덧붙인다. "사실 질문은 무엇이든 검색하라"는 일괄 규칙은 검색이 필요 없는
  prompt의 절반에서 검색했고 정답은 늘지 않았다.
- 자체 tool과 JSON: thinking을 끄면 필요한 tool 호출을 건너뛸 수 있다. adaptive thinking을
  쓰거나, tool이 반드시 실행돼야 하는 요청에서 `output_config.format`을 빼거나,
  `tool_choice`로 호출을 강제한다. thinking을 꺼야만 한다면 JSON 형식은 최종 답에만
  해당하며 tool은 앞에 text 없이 먼저 호출하라고 말한다.
- 조기 중단: 긴 coding-agent prompt에서 `low`일 때 과제를 사용자에게 되돌릴 수 있다. 끝날
  때까지 계속하고 막혔거나 위험한 단계 앞에서만 멈추라고 말한다. `low`에서 `medium`으로
  올리면 조기 중단이 대략 절반으로 줄고 출력 token은 두 배 넘게 는다. `low`/`medium`에서는
  확인 없이 변경을 완료로 보고할 수도 있다. Sonnet 5.5와 같은 실제 확인 문단을 넣자 더
  자주 확인했고, token이 늘면서 결과도 좋아졌다.
- 거절: 안전 classifier가 `stop_reason: "refusal"`로 거절한다. Haiku 4.5에서 넘어오면 이런
  거절은 새로 생긴 것이며, server-side fallback이 없으므로 client가 처리한다.
- turn 도중 입력과 chatbot: 사용자 text를 `tool_result` 안에 넣지 않는다. 마지막
  `tool_result` 뒤에 덧붙이고 알림은 별도 system message에 둔다. chatbot이라면 system
  prompt의 규칙이 반박, 동정을 구하는 이유, 반복 요청에도 대화 내내 유지된다고 말하고,
  준수가 가장 중요할 때는 `high`를 쓴다. 답에 추론 같은 text가 보이면 adaptive thinking과
  `medium`으로 바꾼다.

## Claude Opus 5

지금 `claude-opus-5`를 묶는 tier는 없다. 이 section은 아직 그 model로 보내는 prompt를
위해 남긴다.

- Effort: 기본값 `high`에서 시작해 다시 훑는다. `low`와 `medium`은 token의 일부만으로
  강한 품질을 유지하고, `xhigh`는 까다로운 coding과 agentic 작업용이다. 전체 명세를 먼저
  주고 맡겨 두었을 때 가장 잘한다.
- Review: 실제 버그를 높은 비율로 찾고 오탐이 적으며, 정확도는 낮은 effort에서도 유지된다.
  "high-severity만 보고"는 문자 그대로 따라 보고를 줄이므로, 모두 보고하게 하고 별도
  단계에서 filtering한다.
- 검증: 시키지 않아도 자기 작업을 검증한다. 검증하라고만 말하는 scaffolding — 모든 과제의 자기 점검 단계, verifier subagent, "다시 확인"
  규칙 — 은 지운다. 지워도 품질 손실 없이 token이 줄어든다. repository의 필수 check와 사용자의 명시적 요청은 그런 scaffolding이
  아니다(vendor가 아니라 이 guide의 규칙). 이는 일반적인 자기 점검 조언과 반대이므로, 그 조언을 모든 model에 적용하는 prompt library에서는
  이 model을 예외로 둔다. 스스로 판단해 과제를 넓힐 수 있으므로 좁은 과제는 범위를 명시해 제한한다.
- 위임: 쉽게 위임하며, 작은 과제에서는 비용과 시간이 곱절로 는다. 어떤 작업이 subagent에
  적합하고 어떤 작업이 아닌지 말하고, 결정적인 cap을 선호한다 —
  `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`, `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS`, SDK의
  `max_budget_usd`. 이전 Claude Code와 pin한 SDK에는 없으므로 둘 다 올린다. Claude Code는 `claude_code` preset을 쓸 때만
  자체 위임 지시를 추가한다.
- 길이: 응답과 파일이 이전 Opus model보다 길고, effort를 낮춰도 보이는 응답이 안정적으로
  짧아지지 않는다. 간결함을 명시적으로 요청하고, 작성 문서의 길이는 대화의 길이와 따로
  조정한다.
- 긴 context: instruction following, tool 호출, 추론이 1M token window 전체에서 일관되므로
  일반적인 규칙은 끝부분에 다시 말할 필요가 없다. 문서화된 예외는 간결함 지시 하나다. 긴
  system prompt에서는 그 지시에 끝부분의 짧은 reminder를 짝지어 둔다.
- 서술: 하려는 일을 예고한다. 원하는 cadence를 설명한다(첫 호출 전 한 줄, 발견이나 방향
  전환 때 업데이트, 마지막에는 결과부터). 긍정적인 예시가 하지 말 것의 목록보다 낫다.
  정정 서술은 독자의 code나 결정을 바꿀 오류로 한정한다.
- 조밀한 이미지: chart, 문서, diagram 이해와 UI 재현에 강하다. 이전 model용으로 맞춘 prompt
  쪽 workaround는 더는 필요 없을 수 있으므로 다시 검증한다. crop하고 시각적으로 확인하는 tool이
  thinking만 하는 것보다 비용 대비 효과가 크다.
- Thinking 끄기는 `high` 이하에서 허용되지만 보통 잘못된 지렛대다. 비슷한 비용에서는
  `low`에 thinking을 켠 편이 낫다. 끄면 tool 호출을 text로 쓸 수 있고 — 그 호출은 실행되지
  않으며 text가 history에 남아 이후 turn에도 영향을 주고, 검색처럼 tool을 많이 쓰는 작업에서
  가장 잦다 — 내부 XML tag를 새어 나오게 할 수도 있다. 한 지시가 둘 다 완화하고(tool 호출 전에 짧은 문장을 말해도 된다;
  맞는 tool이 없으면 그렇게 말한다; 내부 XML tag는 넣지 않는다), 일반형이 tag 이름을
  대는 것보다 낫고, "생각하지 말라"는 규칙은 지워야 한다.

## Prompt assembly checklist

1. 목표, 그 이유, 성공 기준을 쓴다.
2. 경계를 명시한다 — 자유롭게 할 일과 멈춰 물을 일.
3. 각 tool에 언제 호출할지가 담긴 설명을 주고, dispatch가 의존하는 tool과 출력 설정을
   대상 model이 받아들이는지 확인한다.
4. 마지막 message에 무엇이 담겨야 하는지, 진행과 완료 주장을 무엇에 근거시키는지, 산출물이
   어떻게 읽혀야 하는지 말하고, 작업이 남은 채 text로 끝난 turn을 harness가 어떻게 다룰지
   정한다.
5. 대상 model의 section을 적용하고 모순을 확인한다. 같은 과제에서 변경을 비교하고, 대상
   model이 이득을 볼 때만 물려받은 scaffolding을 제거하며, 필수 repository check와
   permission 경계는 그대로 둔다.

## Sources

공유 recipe와 append-only·추론 규칙은 `claude-prompting-best-practices`에서, 제약은 `thinking`,
`thinking-configuration`, `effort`, `preserved-thinking`, `preserved-thinking-prefix-checks`,
`refusal-categories`, model 문서에서, 각 model section은 자체 문서(`prompting-claude-opus-5-6`,
`prompting-claude-sonnet-5-6`, `prompting-claude-fable-5-2`, `prompting-claude-fable-5-1`,
`prompting-claude-opus-5-5`, `prompting-claude-sonnet-5-5`, `prompting-claude-haiku-5-5`,
`prompting-claude-opus-5`)에서 파생했다. 첫 turn 명세와 확인된 주장에 관한 핵심 규칙은 Opus 5, Opus 5.5, Sonnet 5.5,
Haiku 5.5 문서가 각자 자기 model에 대해 하는 말을 일반화한 것이고, 절대 규칙과 approval 규칙에 관한 핵심 규칙은 Fable 5.2 문서를 일반화한
것이다. `source_pins`는 이 도출에 쓴 정확한 byte를 기록하며, `targets`의 model 이름이 다른 model의 주장을 그 model로 확장하지는
않는다. vendor의 문서들이 effort 기본값과 기대할 주도성의 정도에서 서로 다르기 때문이다.

`targets` model이 바뀌거나, 여기 section이 없는 대상이 자체 prompting 문서를 갖게 되면, 그
문서에서 조언을 다시 도출하고 공유 recipe와의 모순을 확인한다. `launch/check-prompting-targets.sh`는 launch config가 이 guide에
없는 model을 bind하면 실패한다. 이 check는 **naming**에 관한 것이며 `targets:`에 model을
추가하면 영구히 만족한다. guidance가 실제로 다시 도출되었는지는 결정할 수 없고
어디에서도 gate하지 않는다.
