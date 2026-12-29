# 실행 설정

[← 소개](../README.md) · [영문 상세 기준](../../docs/advanced-launch.md)

이 문서는 한글 참고용이다. 정확한 어댑터·복구·검증 한계는 영문 상세 문서와
[의존성 문서](../../DEPENDENCIES.md)를 함께 확인한다.

## Preflight와 Custom

명시적인 `agent-launch claude` 또는 `agent-launch codex`가 런처를 연다.
전역 PATH에 없다면 `"$HOME/.local/bin/agent-launch"`를 사용한다.
셸 연결이 있는 셸(zsh, PowerShell)에서는 `claude`나 `codex`만 입력해도 런처가 열린다.

화살표 키 TUI의 모든 선택 화면은 현재 설정을 상단에 보여준다.
**Custom**은 모델·리뷰·권한·전역 지침·티어를 수정하는 지속형 설정 허브다.
**Start with these settings**로 최종 설정을 확인하고 시작하며,
**Exit without launching**은 실행 없이 취소한다.
설치된 진입점은 내장 UI 묶음을 검증해 임시로 풀어 사용하므로 Textual 사전 설치가
필요 없다. 묶음이 없거나 손상되면 오류를 알린다. `--no-tui`로 번호 입력 흐름을
선택한 경우 `b`가 뒤로가기 명령이다.

일부 Builder 프리셋과 내부 wrapper는 권한 우회를 기본으로 요청한다.
실행 전에 설정을 확인한다. Software Engineer / Vanilla는 agent-bios 고정본,
실행 계약, 티어 바인딩, 권한 플래그를 추가하지 않는다.
호스트 자체의 전역·프로젝트 지침과 설정은 그대로 적용된다.

## 전역 지침

활성 세션도 사용자 전역 지침을 기본적으로 포함한다.
**Custom → My global instruction files**에서 지원되는 호스트의 제외 여부를 선택한다.
이 선택은 파일 삭제나 접근 금지가 아니다. 프로젝트 메모리·이전 대화에도 내용이 남을 수 있다.

Claude는 지원 버전에서 `claudeMdExcludes`를 사용한다. 현재 Codex 어댑터는 선택적인
전역 문서 제외를 지원하지 않는다. 설정 충돌·심볼릭 링크 등 경계와 버전 조건은
[영문 전역 지침 안내](../../docs/advanced-launch.md#global-instruction-files)에 있다.

## Native 훅과 에이전트

`agent-launch --instructions-native`는 선택한 지침 훅을 해당 Claude 또는 Codex
세션에만 전달한다. 기본값은 꺼짐이다. 두 호스트가 같은 Python 본문과
`event`/`matcher`를 사용하며, 지원하지 않는 이벤트는 실행 불가로 표시한다.
Claude는 항목별 플러그인, Codex는 세션별 `-c hooks.<Event>=...` 설정을 사용한다.
기존 사용자·프로젝트 훅을 유지하며 전역 훅 설정을 추가하지 않는다.

Codex의 활성화·신뢰 검토는 별도로 적용된다. 새 정의나 바뀐 정의는 해당 세션의
`/hooks`에서 검토해야 한다. 설정 발견과 실제 실행은 다르다.
체크박스의 켜짐도 native 동의를 대신하지 않는다.
현재 지침 agent의 native 전달은 Claude 플러그인 경로를 사용한다.

## 셸 연결

셸 연결이 있으면 대화형 터미널에서 `claude`나 `codex`만 입력했을 때 런처가 열린다.
인자가 있거나 입력·출력이 파이프나 리디렉션인 호출은 CLI를 그대로 실행하며 이 경로에
권한 플래그를 추가하지 않는다. 런처를 찾지 못하거나 `AGENT_LAUNCH_TUI=0`이면 인자 없는
호출도 CLI를 그대로 실행한다.

`agent-bios install`은 첫 설치와 업데이트 모두에서, 기록된 선택이 없고 사용 중인 셸에
연결이 있으면 셸을 연결한다. macOS·Linux에서는 `$SHELL`이 zsh일 때, Windows에서는
PowerShell이다. `agent-bios shell remove`는 연결을 빼고 껐다는 사실을 기록한다. 그
뒤로는 `agent-bios shell restore`를 실행하기 전까지 설치와 업데이트가 다시 쓰지 않는다.
`agent-bios shell`은 상태를 보여주고 `--dry-run`으로 미리 볼 수 있다. 루트 메뉴의
**Shell connection**에서도 **Restore connection**과 **Remove connection**을 고를 수 있다.
reset과 uninstall은 연결과 기록을 모두 지운다.

설치 완료 요약은 무엇을 했는지 알려준다: 블록을 쓴 시작 파일과 끄는 방법, 사용자가
꺼 두었다는 사실과 다시 켜는 방법, 사용 중인 셸에 연결이 없다는 사실과 입력할 명령
`agent-launch claude`(bash, fish, cmd.exe, Git Bash), 또는 연결하지 못한 이유.
시작 파일이 심볼릭 링크이거나 관리 블록이 수정된 경우처럼 연결하지 못해도 설치는
성공으로 끝나고 이유와 `agent-bios shell restore`를 알려준다.

zsh에서는 `${ZDOTDIR:-$HOME}/.zshrc`의 관리 블록 하나와 관리 스크립트 `shell.zsh`가
연결이다. 새 터미널을 열거나 `.zshrc`를 다시 읽으면 적용된다. 연결된 zsh에서는
`claude`와 `codex`라는 이름을 연결이 차지한다. 같은 이름으로 만들어 둔 별칭은 꺼지고
함수는 명령마다 연결의 것으로 바뀌므로, 별칭에 넣어 둔 옵션과 함수가 CLI 앞뒤에서 하던
일은 적용되지 않는다. `agent-bios shell remove`로 연결을 빼고 새 터미널을 열면 별칭과
함수가 다시 쓰인다.

PowerShell에서는 Windows PowerShell 5.1과, `pwsh.exe`가 PATH에 있을 때 PowerShell 7의
프로필(`$PROFILE`)에 넣는 관리 블록 하나가 연결이며 두 에디션을 따로 처리한다. 블록은
명령을 정의하지 않고 키도 묶지 않으며, 입력한 줄을 읽는 함수(줄 편집기 PSReadLine이
정의하는 `PSConsoleHostReadLine`)를 감싼다. 블록은
새 세션의 실행 정책이 로컬 스크립트를 실행하는 경우(`RemoteSigned`, `Unrestricted`,
`Bypass`)에만 쓴다. 설치는 실행 정책을 바꾸지 않는다. 정책이 스크립트를 막으면 그
에디션에는 아무것도 쓰지 않고 그 사실을 알리며, 사용자가 직접 로컬 스크립트를 허용한
뒤 `agent-bios shell restore`를 실행하면 연결된다. 서명이 있는 프로필은 그대로 두고
알린다. 기존 프로필은 블록 밖의 바이트, 인코딩, 줄바꿈을 그대로 유지한다. 쓴 뒤에는
그 에디션의 새 세션을 한 번 시작해 그 세션이 연결을 거쳐 줄을 읽는지 확인하고,
아니면 프로필을 원래대로 되돌린다. 새 PowerShell 창을 열면 적용된다.
블록이 하는 일과 연결이 적용되지 않는 곳은 [Windows 안내](../../docs/windows.md#shell-connection-in-powershell)에 있다.

연결이 쓴 것은 모두 `runtime/shell-connection.json`에 기록하고, 사용자 파일은 바꾸기
전에 `runtime/shell-backups/`에 백업한다. 제거는 시작 파일의 다른 내용을 그대로 둔다.
사용자가 수정한 관리 파일이나 블록은 덮어쓰지 않고 충돌을 알린다.

## 리뷰와 스크립트 실행

리뷰는 기본적으로 반대 모델 계열을 요청한다. 이용할 수 없는 경로의 fallback과
PROPOSED 판정은 독립 리뷰가 완료됐다는 뜻이 아니다. 내장 slash-review는 호스트
자신의 코드 리뷰(Claude는 `/code-review`, Codex는 `codex review` 명령)이며, 다른 계열의
native subagent로 바뀌는 것이 아니다. `fast-batch`는 이 리뷰를 같은 계열로 쓰고,
`deep-review`와 `session-distill`은 반대 계열의 deep review를 쓴다. `balanced`는 둘을
모두 담은 `by-target` 설정을 쓰며, 세션이 변경마다 어느 리뷰를 돌릴지 묻는다.

Deep review는 두 host에서 같은 절차로 실행한다. 세션이 reviewer마다 packet 하나를
`NAME.md`로 새 폴더에 쓰고 `agent-launch --review FOLDER`를 한 번 실행한다. 이 명령이
모든 reviewer를 함께 시작한다. 각 reviewer는 launcher의 실행기
(`agent-launch --run-reviewer`)가 만든 빈 폴더에서 자기 packet만 받고 돌며, Codex 자리는
`codex exec`, Claude 자리는 `claude -p` process다. 사용자가 조합한 preset의 review 행은
reviewer 하나에 같은 실행기를 직접 쓴다. 보고서는 packet 옆에
`NAME.report.md`로 남고, 명령은 어떤 설정을 썼는지, reviewer가 어디서 돌았는지, 각자
어떻게 끝났는지, 다음에 할 일을 출력한다. 같은 계열이든 반대 계열이든 방식은 같다.
Reviewer가 보고서 없이 끝나면 명령이 CLI가 밝힌 원인에 따라 다음 할 일을 알려 준다.
로그인처럼 사용자가 풀 수 있는 원인은 사용자에게 요청한 뒤 같은 명령을 다시 실행하고,
사용량 한도처럼 남는 원인은 `--backup NAME`을 붙여 다시 실행해 그 reviewer를 세션 자신의
계열로 옮기며, 원인이 불분명한 실패는 한 번 더 실행한다. 다시 실행하면 보고서가 없는
reviewer만 시작한다. 한 폴더에는 한 번에 한 실행만 돌고, reviewer 하나가 10분 넘게 걸리는
일이 흔하므로 세션은 이 명령을 백그라운드로 실행하거나 제한 시간을 한 시간으로 두고
실행한다. 같은 절차를 `deep-review` skill을 가진 세션에서 요청하면 그 skill로
쓸 수 있고, skill은 그 절차를 `agent-launch --review-choice TARGET --asked deep`에서
읽는다. 세션이 skill을 갖는 경우는 launcher가 `builder-base` domain을 선택해 활성화했을
때다.

어떤 변경이 deep review를 받는지는 `agent-launch --review-choice TARGET`이 정한다.
`by-target` 리뷰 설정의 세션(기본 제공 `balanced` preset, Custom 메뉴의 **By target**)은
review gate가 걸릴 때와 사용자가 리뷰를 요청할 때 이 명령을 실행한다. 그 세션의 contract가
이 설치의 경로가 담긴 명령과 host의 내장 리뷰 실행 방법(Claude는 `/code-review`, Codex는
`codex review`)을 싣고, deep review 절차는 명령의 출력에서 받는다. `codex review`는 git
저장소 안의 변경을 받으므로, Codex 세션은 `files`로 지정한 변경을 직접 읽어 리뷰한다. 기본값인
`review_family = "cross"`에서 deep reviewer는 반대 계열 CLI가 있으면 그 계열에서, 없으면
세션 자신의 계열에서 돌고 그 이유가 launch summary와 설정 메뉴에 나온다. 내장 리뷰는 어느
경우든 세션 자신의 CLI에서 돈다. launch가 반대 계열의 frontier model을 정해 둔 세션에서는
리뷰 entry가 리뷰를 실행할 때 그 CLI를 다시 확인한다. 반대 host가 설정되지 않은 채 시작한
세션은 reviewer를 자신의 계열에 둔다. 각 리뷰의 reviewer가 어디서 시작하는지는 entry의
Reviewers 줄에 나온다.
변경 자체에서 답하는 질문 네 개(K1~K4)와 세션이 답하는 질문 네 개(L1~L4) 중 하나라도
예이면 deep review, 모두 아니오이면 host의 내장 코드 리뷰이고, 사용자가 직접 정한
경우(`--asked deep`, `--asked built-in`)가 모든 답에 우선한다. K 질문은 함께 일하는
변경의 리뷰 깊이를 고르는 텍스트 대조이며, 질문을 피하도록 쓴 변경은 아니오로 답하므로
세션의 답과 사용자의 말이 함께 판정한다. 질문 목록, 각 K 질문이 대조하는 내용, 저장소 선언
파일 `.agent-launch.toml`, target마다 읽는 범위, 실행 명령이 설정을 읽는 순서는
[영문 리뷰 안내](../../docs/advanced-launch.md#which-review-a-change-gets)에 있다.
가용성·receipt·내부 wrapper 권한은
[영문 리뷰 안내](../../docs/advanced-launch.md#review-routing)에 있다.

스크립트의 configured launch는 검토한 프리셋을 명시한다. 전달 인자가 선택된 모델·계약·
권한을 덮어쓰면 거부될 수 있다. Summary는 stderr, backend 출력은 stdout을 사용한다.
런처 프리셋과 Codex 자체의 named profile은 서로 다르며, 현재 private activation
어댑터의 named profile 제약은 [세션 검증 범위](../../docs/session-model.md#verification-and-limits)를 확인한다.
