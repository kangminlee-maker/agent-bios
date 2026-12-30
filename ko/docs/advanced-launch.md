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
[앱 기본값](#앱-기본값)이 켜져 있으면 Vanilla와 일반 CLI 실행은 그 host에 쓴 것도 함께
로드한다. Claude를 런처로 실행할 때는 그 본문을 뺀다.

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
`codex`가 npm이 설치하는 형식인 `.cmd`나 `.bat` 파일이면 `codex`만 입력한 줄도 입력한
그대로 실행한다. 런처의 Codex 실행은 그 형식에서 명령줄 길이 때문에 거절되기 때문이다.
블록이 하는 일과 연결이 적용되지 않는 곳은 [Windows 안내](../../docs/windows.md#shell-connection-in-powershell)에 있다.

연결이 쓴 것은 모두 `runtime/shell-connection.json`에 기록하고, 사용자 파일은 바꾸기
전에 `runtime/shell-backups/`에 백업한다. 제거는 시작 파일의 다른 내용을 그대로 둔다.
사용자가 수정한 관리 파일이나 블록은 덮어쓰지 않고 충돌을 알린다.

## 앱 기본값

런처가 시작하지 않은 세션 — Claude 데스크톱 앱의 Code 탭, Codex 데스크톱 앱, CLI가 그대로
실행되는 `claude`나 `codex` — 은 런처에서 preset도 지침 선택도 받지 않는다. 앱 기본값
(app defaults)은 이런 세션에 preset 하나의 child tier와 저장된 지침 선택을 준다. 런처의
대화형 선택은 관여하지 않는다.

```sh
agent-bios app defaults use [PRESET] [--host claude|codex] [--dry-run]
agent-bios app defaults status
agent-bios app defaults off [--host claude|codex] [--dry-run]
```

`use`를 실행하기 전까지 꺼져 있고, 설치와 업데이트는 켜지 않는다. `--host`가 없으면 `use`와
`off`는 두 host를 각각 처리하며, 고른 host가 거부되면 명령은 2로 끝난다. 없는 Codex home은
absent로 보고하고 만들지 않는다. `--host codex`로 지정하면 거부한다.

`PRESET`은 launch profile의 런처 preset이고, 생략하면 Builder 모드의 기본 preset(배포값은
`balanced`)이다. delegation이 꺼진 preset(`solo`, `vanilla`)은 거부하고, 빈 지침 선택도
거부한다. host마다 켤 때 쓴 preset을 유지한다. 지침 선택은 프로젝트를 밝히지 않는 앱이 받는
저장된 선택이므로, 특정 프로젝트에 묶인 항목은 빠진다. main 모델, effort 수준, 권한 모드는
전달하지 않으며 앱 자체의 설정이 정한다.

### 쓰는 것

Claude에는 Claude 설정 폴더(`CLAUDE_CONFIG_DIR`, 없으면 home의 `.claude`)에 제품의 파일 네
개를 쓴다.

| 파일 | 담는 것 |
| --- | --- |
| `rules/agent-bios.md` | 지침 선택 본문과 agent type 이름을 알리는 한 문장 |
| `agents/frontier.md`, `agents/workhorse.md`, `agents/sweep.md` | child tier 하나씩, preset의 모델·effort·tools |

이 이름의 파일이 있는데 앱 기본값이 쓴 것이 아닐 때, 제품이 쓴 파일이 수정되었을 때,
심볼릭 링크일 때 `use`는 그 파일을 지목해 거부한다.

Codex에는 제품의 role 파일을 state 폴더의 `runtime/app-defaults/codex/` 아래에 두고, Codex
home(`CODEX_HOME`, 없으면 home의 `.codex`)에 있는 사용자의 파일 두 개 끝에 줄을 더한다. 없는
파일은 본인만 읽을 수 있게 만든다.

| 파일 | 더하는 것 |
| --- | --- |
| `config.toml` | tier마다 주석 한 줄, `[agents.<tier>]`, `description`, 그 tier의 role 파일을 가리키는 `config_file` |
| `AGENTS.md` | 여는 주석 줄과 닫는 주석 줄 사이의 블록 하나: 지침 선택 본문과 role 이름을 알리는 한 문장 |

앱 기본값은 기록한 줄만 소유한다. 두 파일의 나머지 내용은 그대로이며, `AGENTS.md`에 직접
쓰는 글은 블록 밖에 둔다. 지침 가져오기를 위해 지침 파일을 capture할 때는 `AGENTS.md`를
블록 없이 읽는다. `config.toml`에는 인증 정보가 있을 수 있으므로 사본을 남기지 않고,
그 값을 출력하거나 저장하지 않는다.

Codex host는 통째로 켜진다. 어느 한 파일이 거부되면 두 파일 모두 그대로 둔다.

- 같은 이름의 role이나 블록의 줄이 앱 기본값의 기록 없이 있거나, 기록한 role이나 블록이
  수정된 경우
- `config.toml`이 심볼릭 링크이거나 TOML로 읽히지 않는 경우, 또는 `agents` 설정의 작성 형태
  때문에 role을 더하면 다른 설정이 바뀌는 경우
- `AGENTS.md`가 심볼릭 링크이거나 UTF-8 텍스트가 아닌 경우
- Codex home에 `AGENTS.override.md`가 있는 경우. Codex는 이 파일을 읽고 `AGENTS.md`는 읽지
  않는다.
- 다른 프로그램이 파일을 계속 바꾸는 경우. 파일을 바꿔 넣기 직전 마지막 단계에서 한 번 더
  읽고, 그때 다른 저장이 보이면 쓰지 않는다.

### 상태, 끄기, 최신 유지

`status`는 host마다 `off`, `on`, `changed`(무엇이 다른지 함께), `behind`(다시 쓰면 바뀌는 것이
있음)를 알린다. Codex에서는 뒤처진 것을 `changed` 아래에 늘어놓고, 각 줄에 그것을 맞추는
`use` 명령을 붙인다. launch profile의 preset을 바꾼 경우도 `use`를 다시 실행할 때까지 이렇게
보인다.

`off`는 `use`가 쓴 것을 지우고, 다른 것이 파일을 바꾸지 않았다면 바이트까지 원래대로
돌려준다. 사용자가 바꾼 것은 그 자리에 두고 이름을 알리며 2로 끝난다. Codex role 파일은 모두
지운다. 사용자가 수정한 role 항목은 없는 파일을 가리키게 되고, Codex는 그런 role을 뺀다.
이름을 바꿨지만 여전히 role 파일을 가리키는 role과 `AGENTS.md`의 두 번째 블록도 그 자리에
두고 같은 방식으로 이름을 알린다. `off`는 파일을 지울 폴더(기록의 폴더 포함)가 모두 변경을
받는지 먼저 확인하고, 그렇지 않은 폴더가 있으면 아무것도 지우기 전에 거부한다. 중간에 실패한
지우기는 지운 파일을 되돌린다. 접근 권한이 아예 없는 폴더, 읽을 수 없는 role 파일, 되돌리는
중에 난 두 번째 실패는 host의 일부를 남길 수 있고, 그때는 `status`와 `use`가 남은 것의
이름을 알린다.

설치, 업데이트, 저장된 선택의 변경, 학습 capture 뒤에는 기록한 preset으로, 기록에 적힌 폴더에
앱 기본값을 다시 쓴다. `CLAUDE_CONFIG_DIR`나 `CODEX_HOME`을 옮긴 뒤에는 `use`를 다시 실행한다.
손으로 지운 앱 기본값의 줄이나 파일은 다음 쓰기 때 다시 생기므로, 없애려면 `off`를 쓴다. 다시
쓰기가 거부되어도 그 작업은 성공으로 끝난다. 설치 요약, 학습 collector, Studio가 그 host만
맞추는 `use` 명령과 함께 한 줄로 알려 준다. 한 줄 설치 명령으로 한 업데이트는 요약을 보이지
않으므로 `status`로 확인한다. 그런 다시 쓰기가 진행되는 동안 `off`로 끈 host는 꺼진 채로
남는다.
`agent-bios uninstall`과 `reset`은 `off`처럼 앱 기본값을 지운다. 지우기가 거부되면 아무것도
지우기 전에 그 단계를 멈춘다.

### 누가 읽는가

그 컴퓨터에서 해당 host의 모든 세션이 런처를 거치든 아니든 읽으며, host의 사용자 설정을 읽는
다른 도구도 읽는다. Claude Desktop의 chat 대화는
[Desktop 확장](../../docs/setup.md#use-instructions-in-claude-desktop)으로 지침 선택을 받는다.

**런처가 시작하는 Claude 세션**은 Vanilla와 재개 세션을 포함한 모든 실행에서 런처의 전달만 한
번 받는다. 런처는 호출별 `claudeMdExcludes`로 앱 기본값 본문을 빼고 agent type `frontier`,
`workhorse`, `sweep`을 거부한다. 리뷰 entry가 시작하는 reviewer도 본문을 뺀다. 본문을 뺄 수
없는 경우에는 실행을 계속하고, 세션은 그 본문도 읽으며, stderr 한 줄이 이를 알린다: native
Windows, 파일을 가리키는 `--settings`를 전달한 경우, `--settings`가 둘 이상인 경우, Claude가
패턴으로 읽을 설정 경로, 읽을 수 없는 기록.

**런처가 시작하는 Codex 세션**은 바뀌지 않는다. 런처의 전달을 그대로 받고 Codex home의
`AGENTS.md`도 읽으므로 지침 선택이 두 번 들어간다. 그 세션이 띄우는 child도 role 파일과
`AGENTS.md`에서 한 번씩, 두 번 받는다. 리뷰 entry가 Codex에서 시작하는 reviewer는 전에는
읽지 않던 블록을 읽는다. Codex에는 프로세스 하나에서만 home 파일을 빼는 설정이 없다. 배포된
지침 선택을 한 번 읽는 데 입력 토큰 약 6,300개가 든다. 같은 이름의 role은 런처의 것이
`config.toml`의 것을 대신한다. Solo나 Vanilla Codex 실행도 앱 기본값이 켜져 있으면 세 role이
목록에 있고 블록을 읽는다.

home과 프로젝트의 지침 파일 합계가 32,768바이트를 넘으면 Codex는 세션을 시작할 때 경고 한
줄을 보인다. 내용은 모두 전달된다.
이 경로의 측정값과 다루지 않는 것은 `FINDINGS.md` F-80에 있다.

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
