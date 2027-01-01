# agent-bios

**Claude Code와 Codex에서 사용할 개인 지침 라이브러리와 실행 도구입니다.**

지침을 직접 읽고 고치며, CLI 세션과 Codex 앱 작업마다 무엇을 사용할지 선택합니다.
기존 전역 지침 파일은 보존합니다.

[0.21.9 변경 내역](../docs/releases/0.21.9.md)

## 목적

agent-bios는 작업자가 Instructions(작업 지침) 라이브러리 하나를 두고 Claude Code나
Codex 세션마다 무엇을 사용할지 골라, 작업이 작업자가 고른 기준과 맥락을 따르게 하는
것을 목표로 합니다. Instructions는 LLM 에이전트가 따를 규칙·가이드·절차입니다.

목표는 효율적인 작업과 작업의 연속성입니다. Instructions는 작업자가 저장소와 개인
작업 방식에 맞게 고쳐 쓰는 재사용 가능한 기본값이며, 모두가 같은 방식으로 일하도록
강제하는 수단이 아닙니다.

작업자는 각 지침이 무엇을 말하는지 읽고 고칠 수 있어야 하고, 다른 사람이 패키지로
공개한 지침을 받아 쓸 수 있어야 하며, 모델·세션·호스트(Claude Code나 Codex 같은 실행
도구)가 바뀌어도 하던 작업을 이어갈 수 있어야 합니다. 받아 쓴 지침이라고 해서 같은
결과를 내야 하는 것은 아니며, 개인과 조직의 경계를 없애지도 않습니다.

[빠른 시작](#빠른-시작) · [Instructions Studio](#내-지침-라이브러리) · [작동 방식](#세션은-어떻게-작동하나) · [Understand!](#규칙의-이유-이해하기) · [문서](#문서) · [English](../README.md)

![가이드 연결과 미적용 켜기·끄기 선택을 보여주는 Studio](../docs/assets/instructions-studio.svg)

*Textual을 켜고 기본 지침만 사용한 격리된 테스트 환경에서 캡처한 0.18.0의 실제
화면입니다. 당시 이름인 Corpus Studio가 표시되어 있으며, 현재 이름은 Instructions Studio입니다.*

영문이 배포 정본이며, 이 한글 문서는 참고용입니다. 설치되거나 모델에게 로드되지 않습니다.

## 내 작업에 맞는 지침 만들기

agent-bios는 일하는 기준과 방법을 담은 규칙·가이드·절차, **Instructions(작업 지침)**을 제공합니다.
어떤 내용을 자신의 업무환경에 사용할지는 사용자가 정합니다.
현재 CLI에서는 `instructions` 명령을 사용하며, 라이브러리 UI의 이름은 **Instructions Studio**입니다.

이 명칭은 현재 소스 버전의 기준입니다. 설치된 버전에서 `agent-bios instructions`를
인식하지 못하면 `agent-bios corpus`를 사용하세요. 현재 소스 버전도 이 이전 명령을 지원합니다.
[호환성 안내](../docs/instructions-compatibility.md)를 참고하세요.

| 하고 싶은 일 | 제공하는 기능 |
| --- | --- |
| 지침의 내용 확인 | 문서 탐색·검색과 규칙에서 가이드로 이동하는 링크 |
| 작업 방식에 맞게 수정 | 기본 항목 편집, 개인 항목 생성, 소비방식 선택 |
| 사용할 항목 선택 | 내용을 삭제하지 않는 개별 켜기·끄기 |
| 기본 상태로 복원 | 기본 내용 복원, 개인 항목 복구, 전체 초기화 미리보기 |

호스트 CLI를 대체하거나 모델을 학습시키는 도구는 아닙니다.
모델이 모든 지침을 따른다고 보장하지도 않습니다.

## 빠른 시작

터미널 설치 화면이나 Codex 앱 대화로 설정할 수 있습니다. 두 경로 모두 언어,
의존성, 지침, 선택적인 앱 연결과 지침 가져오기를 지원합니다.
[설정과 준비 사항](../docs/setup.md)을 참고하세요.

### 터미널에서

운영체제마다 한 줄이며, 모두 프로젝트 설치 페이지에서 내려받습니다.

**Windows** — PowerShell에서 실행합니다. 현재 릴리즈는 서명되지 않은 미리보기이며,
설치하기 전에 스크립트가 그 사실을 알립니다.

```text
irm https://kangminlee-maker.github.io/agent-bios/install.ps1 | iex
```

명령 프롬프트나 실행 창에서는 다음을 실행합니다.

```text
powershell -c "irm https://kangminlee-maker.github.io/agent-bios/install.ps1 | iex"
```

npm 저장소 최신 릴리즈의 Windows 빌드를 설치합니다. 승인된 CPython 3.14 x64가 있으면
그것을 쓰고, 없으면 고정된 Python을 전용 폴더에 받습니다. 회사 보안 프로그램이 이렇게
내려받은 스크립트의 실행을 막으면, 릴리즈 페이지의 버전별 명령을 쓰세요. 이 명령은
스크립트를 파일로 저장하고 SHA-256을 먼저 확인합니다([Windows 설치](../docs/windows.md)).

**macOS 또는 Linux**

```text
curl -fsSL https://kangminlee-maker.github.io/agent-bios/install.sh | bash
```

npm, Node.js, 미리 설치된 Python이 필요 없습니다. npm 저장소의 최신 릴리즈를 받아
저장소의 SHA-512 값과 맞는지 확인하고, Python 3.12 이상이 있으면 그것을 쓰고 없으면
고정된 CPython 3.14를 전용 폴더에 받습니다. `~/.local/bin`이 PATH에 없으면 새 터미널에서
찾을 수 있도록 셸 시작 파일에 추가하고(`AGENT_BIOS_NO_MODIFY_PATH=1`을 주면 추가할 줄만
보여 줍니다) 설정 화면을 엽니다. 업데이트는 같은 명령을 다시 실행하면 되고,
`agent-bios update`가 그 명령을 알려 줍니다. npm으로 설치한 agent-bios가 함께 있으면
터미널에서 어느 쪽이 실행되는지 알려 주니, `npm uninstall -g agent-bios` 등으로 하나만
남기세요. 옵션, 이전 릴리즈 설치, 제거 방법은 [macOS·Linux 설치](../docs/macos-linux.md)를
보세요.

설정 화면이 열리지 않았다면(npm으로 설치된 릴리즈이거나 터미널 없이 실행한 경우)
다음 명령으로 작업 환경을 배치합니다.

```bash
agent-bios install
```

English·한국어·日本語를 지원하는 설치 화면이 열립니다. 검증된 Textual 런타임이
내장되어 있어 UI를 따로 설치할 필요가 없습니다. 사용할 의존성과 지침을 고르세요.
[전체 설정 안내 →](../docs/setup.md)

CLI 세션을 실행하려면 해당 호스트 CLI를 설치·인증한 뒤, 작업할 프로젝트에서 실행합니다.

```bash
"$HOME/.local/bin/agent-launch" claude
```

Codex CLI 세션은 마지막 인자를 `codex`로 바꾸면 됩니다.

전체 경로는 어느 터미널에서나 동작합니다. `agent-bios install`은 런처를
`~/.local/bin`에 설치합니다. macOS·Linux 설치 명령은 이후에 여는 터미널을 위해 이
디렉터리를 `PATH`에 추가하지만, 설치를 실행한 그 터미널과 npm·소스 설치에서는 셸이 찾지
않을 수 있습니다. `PATH`에 들어 있으면 `agent-launch`를 그대로 입력할 수 있습니다.
zsh와 PowerShell에서는 설치가 셸도 연결합니다. 그러면 `claude`나 `codex`만 입력해도
런처가 열립니다(`agent-bios shell remove`로 끄고, `agent-bios shell restore`로 다시
켭니다). 설치는 이 디렉터리가 `PATH`에 있는지와 셸 연결을 어떻게 했는지 알려줍니다.

1. Builder 프리셋이나 **Custom**을 선택합니다.
2. 모델·리뷰·권한을 확인합니다. **일부 프리셋은 권한 우회를 요청**하므로 프로젝트에 맞게 선택하세요.
3. 세션을 시작합니다. 호스트 기본 설정으로 시작하려면 **Software Engineer / Vanilla**를 선택합니다.

런처의 **Instructions Studio**나 `agent-bios instructions`로 라이브러리를 살펴볼 수 있습니다.
`agent-bios status`는 설치된 private 릴리즈와 위치를 보여줍니다.

<details>
<summary>소스에서 설치하기</summary>

이 저장소의 **Code** 메뉴에서 복제 명령을 복사하거나 소스를 내려받으세요.
받은 저장소 폴더에서 실행합니다.

```bash
bash install.sh install
```

Bash와 Python 3.12 이상이 필요하며, 소스를 받는 데 Node/npm은 필요하지 않습니다.
관리 명령도 해당 소스 폴더에서 `bash install.sh <command>`로 실행하세요.
전역 `agent-bios`는 다른 npm 버전일 수 있습니다.

</details>

인자를 붙이거나 스크립트에서 부른 `claude`·`codex`, 그리고
[셸 연결](../docs/advanced-launch.md#shell-connection)이 없는 셸의 `claude`·`codex`는
CLI를 그대로 실행하며, [앱 기본값](docs/advanced-launch.md#앱-기본값)을 켜지 않았다면
지침이 추가되지 않습니다. 설치가 셸을 연결한 곳(zsh,
PowerShell)에서는 `claude`나 `codex`만 입력하면 런처가 열립니다. 기존 전역 설치가 있다면
[마이그레이션 안내](../docs/recovery.md#ownership-and-legacy-migration)를 먼저 확인하세요.

### Codex 앱에서

설치할 컴퓨터의 로컬 작업을 열고 다음 한 줄을 보내세요.

```text
https://github.com/kangminlee-maker/agent-bios 설치해줘
```

에이전트가 [INSTALL.md](../INSTALL.md)에 따라 소스의 특정 리비전을 준비하고,
English·한국어·日本語 중 사용할 언어를 묻습니다. 설치할 의존성, 지침 사용 안 함
또는 특정 지침, 앱 연결, 기존 지침 파일 캡처를 선택하고 적용할 내용을 확인합니다.
로컬 경로를 직접 적거나 Codex CLI를 따로 설치할 필요는 없습니다.

등록한 명령이 앱에 나타나면 `$agent-bios`로 설정과 라이브러리를 관리할 수 있습니다.
현재 작업에 지침을 넣으려면 사용할 지침을 명시해서 요청하세요.
설치하거나 Studio를 여는 것만으로는 작업에 지침이 추가되지 않습니다.
[앱에서 사용·끄기·개인 지침 가져오기 →](../docs/setup.md#use-instructions-in-a-codex-app-task)

### Claude Desktop에서

Claude Desktop은 런처 없이 대화를 열기 때문에, agent-bios는 한 번 설치하는 로컬 확장으로
Desktop에 닿습니다. 같은 Mac에 agent-bios를 설치한 뒤 다음을 실행하세요.

```bash
agent-bios app desktop
```

알려 주는 `.mcpb` 파일을 Claude Desktop으로 열고 설치를 확인합니다. 대화에서 agent-bios
지침을 요청하면, 확장이 저장된 선택을 그 대화에만 맥락으로 돌려줍니다. 요청하기 전에는
아무것도 추가되지 않고, 이미 진행 중인 대화에 저절로 들어가지도 않습니다.
[Desktop 사용·확인·한계 →](../docs/setup.md#use-instructions-in-claude-desktop)

### 런처 없이 여는 세션

Claude 데스크톱 앱의 Code 탭, Codex 데스크톱 앱, CLI가 그대로 실행되는 `claude`나 `codex`도
저장된 지침 선택과 preset 하나의 child tier로 시작할 수 있습니다. 직접 켜기 전에는 꺼져
있습니다.

```bash
agent-bios app defaults use
agent-bios app defaults status
agent-bios app defaults off
```

`use`는 Claude와 Codex의 사용자 설정에 쓰므로 그 컴퓨터에서 해당 host의 모든 세션이 읽습니다.
`off`는 쓴 것을 지웁니다.
[앱 기본값이 쓰는 것·거부하는 경우·남기는 것 →](docs/advanced-launch.md#앱-기본값)

## 내 지침 라이브러리

런처의 **Instructions Studio**를 선택하거나 `agent-bios instructions`를 실행합니다.
앱의 `$agent-bios`도 대화로 같은 라이브러리를 관리합니다.

- **커서 이동 즉시 읽기:** 목록에서 항목을 옮기면 Enter 없이 오른쪽 문서가 바뀝니다.
  방향키로 검색창·버튼·목록·문서 사이도 이동할 수 있습니다.
- **가이드 연결 확인:** 명시적인 가이드 참조에는 **→ GUIDE**가 표시됩니다.
  연결 문서와 현재 소비방식·상태를 확인할 수 있습니다.
- **개별 켜기·끄기:** 목록에서 **Space**를 누릅니다.
  `[x]`는 켜짐, `[ ]`는 꺼짐, `*`는 아직 적용하지 않은 선택입니다.
- **미리 보고 적용:** 여러 항목을 바꾼 뒤 **Preview on/off → Apply**로 함께 적용합니다.
  일반 편집도 원본 변경 여부를 확인하는 미리보기·적용 절차를 거칩니다.

**사용 여부**와 **소비방식**은 별개입니다. 선택한 핵심 규칙은 `always`,
가이드는 `relevant`, 요청형 절차는 `requested`일 수 있습니다.
훅·에이전트의 native 실행에는 별도 동의와 어댑터가 필요합니다.

개별 켜기·끄기는 기본 도메인·core 선택보다 우선합니다.
꺼도 내용과 개인 수정은 남고 학습할 수도 있습니다.
업데이트 후에도 선택은 유지되며, 전체 초기화는 설치 기본 선택으로 돌아갑니다.

[상세 조작·키보드 이동·소비방식·기본 가이드 →](../docs/instructions.md)

## 세션은 어떻게 작동하나

**라이브러리 → 선택과 개인 수정 → 고정본 → 설정된 세션**

설치는 agent-bios 소유 경로에 릴리즈와 기준 상태를 보관합니다.
설정된 런처가 선택한 내용을 호스트에 맞게 구성합니다.
나중에 수정한 내용은 이후 고정본에 반영되고, 관리되는 CLI 세션 재개는 기록된 고정본을 찾습니다.
앱 작업은 별도로 선택한 고정본을 도구의 응답으로 받습니다. 앱에서 사용을 꺼도
이미 대화에 들어간 내용이 지워지지는 않습니다.

활성 세션에서도 **사용자의 기존 전역 지침은 기본적으로 함께 로드**됩니다.
전역 파일을 덮어쓰지 않는 것과 로드하지 않는 것은 다릅니다.
지원되는 Claude 버전에는 전역 문서 제외 옵션이 있지만, 현재 Codex 어댑터에는 없습니다.
프로젝트 지침과 이전 대화 내용은 별도입니다.

[저장 경로·세션 고정·검증 범위 →](../docs/session-model.md)

## 규칙의 이유 이해하기

런처의 **Understand!**에서 학습할 묶음을 선택합니다.
파일을 하나씩 외우는 대신 규칙의 목적·배경·장단점·한계를 문답으로 이해합니다.

학습할 핵심 내용을 몇 가지 고릅니다. 질문은 추가 질문까지 합쳐 규칙 한 항목당
열 개를 넘기지 않습니다. 필요한 내용을 다루면 설명과 요약으로 마무리하며 매번
다음 질문을 붙이지 않습니다. 문서에 적힌 근거와 추론을 구분하고, 일시정지·종료
요청을 따릅니다.

예를 들어 모호함을 다루는 규칙이라면 이렇게 물을 수 있습니다.

*“이 모호함이 해소되면 다음 행동에서 무엇이 달라지나요?”*

규칙이 언제 도움이 되고 어디까지 유효한지 이해하는 것이 목적입니다.
모델을 훈련하는 기능이 아니며, 개인 발견의 저장에는 사용자 확인이 필요합니다.

[학습 세션과 개인 발견 →](../docs/understand.md)

## 통제할 수 있는 범위

- 기본 설치는 전역 지침·호스트 탐색 디렉터리·훅 설정을 덮어쓰지 않습니다.
  기존 전역 설치의 정리는 별도 마이그레이션이며,
  [앱 기본값](docs/advanced-launch.md#앱-기본값)은 직접 켠 뒤에만 host의 사용자 설정에 씁니다.
- 체크박스를 켜도 native 실행 동의·신뢰·권한을 우회하지 않습니다.
- `agent-bios verify`는 저장된 내용과 관리 파일을 검사합니다.
  `activation: unverified`는 모델이 읽었다는 증명이 아니라는 뜻입니다.
  인증된 세션 재개와 일부 native 연동은 [미검증 범위](../docs/session-model.md#verification-and-limits)가 남아 있습니다.
- 실행기를 열면 하루 한 번까지 agent-bios의 최신 버전을 묻고, 새 버전이 있으면 현재 버전 옆에
  보여 줍니다. npm에 묻고, Windows이거나 npm이 없으면 이 프로젝트의 설치 페이지에 묻습니다.
  사용자에 관한 정보는 보내지 않으며 `AGENT_BIOS_UPDATE_CHECK=0`으로 끕니다.
- 마이그레이션·초기화는 미리보기를 확인한 뒤 적용합니다.
  소유권 충돌이 난 파일을 설치를 위해 임의로 삭제하지 마세요.

## 문서

| 필요한 내용 | 문서 |
| --- | --- |
| 설치·앱 연결·기존 지침 가져오기 | [설정](../docs/setup.md) |
| npm 없이 macOS·Linux에 설치: 옵션·업데이트·제거 | [macOS·Linux](../docs/macos-linux.md) |
| Windows 설치와 고정 주소가 설치하는 릴리즈 | [Windows](../docs/windows.md) |
| 지침 편집·선택·복원 | [Instructions](../docs/instructions.md) |
| 고정본·저장·검증 범위 | [세션 모델](../docs/session-model.md) |
| 설치 충돌·마이그레이션·초기화 | [복구](../docs/recovery.md) |
| 프리셋·셸 연결·전역 지침·앱 기본값·native 기능·리뷰 | [실행 설정](docs/advanced-launch.md) |
| 학습과 발견 저장 | [Understand!](../docs/understand.md) |
| 도구와 버전 | [의존성](../DEPENDENCIES.md) |
| 저장소 개발 | [기여 안내](CONTRIBUTING.md) — checkout 필요 |

상세 운영 문서는 영문이 기준입니다. 명령은 `agent-bios help`와
`agent-bios instructions --help`에서 확인할 수 있습니다.
소스 참고: [전달 표면](../SURFACES.md), [네트워크 계약](../ENDPOINTS.md), [용어](../LEXICON.md).

## 다른 환경에서 사용하기

`(private)` 표시와 환경별 의존성을 검토하세요. 개인 수정은 Studio에 보관할 수 있고,
배포 기본값 자체를 바꿀 때는 [소스 수정 절차](CONTRIBUTING.md)를 따릅니다.

## 포함 범위

패키지는 지침과 실행 도구를 포함합니다. 개인 지침 상태·학습 기록·세션 고정 정보·
자격증명·호스트 설정은 포함하지 않습니다.

## 라이선스

[MIT](../LICENSE).

## Windows 네이티브 시험판

Windows 워크플로에서 Python을 포함한 x64 설치 파일을 만듭니다. npm이나 WSL 없이
`agent-bios.exe`와 `agent-launch.exe`를 실행합니다.
같은 워크플로에서 자체 EXE 없이 승인된 CPython 3.14 또는 자동 준비한 런타임으로
설치하는 스크립트 배포 경로도 검증합니다. 서명된 PowerShell 설치 스크립트가 설치하고,
설치된 명령은 그 Python을 바로 실행하는 cmd 파일이라 실행 정책의 영향을 받지 않습니다.
Windows 스크립트 릴리즈 페이지마다 해당 릴리즈의 PowerShell 한 줄 설치 명령이 있습니다.
위의 고정 주소는 npm 저장소의 최신 릴리즈를 따라갑니다. 새 릴리즈의 Windows 빌드가 검사를
통과하면 그 릴리즈를, 그 전까지는 이전 릴리즈를 설치합니다. 동봉된 의존성이 한 Python 판에
맞춰 만들어지므로, 다른 판의 승인된 CPython은 쓰지 않습니다.
[설치 방법과 검증 범위](../docs/windows.md)를 확인하세요.
