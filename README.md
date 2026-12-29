# CoWrite

**MIDI를 열고, 말로 고치는 작곡 도우미.** "하이햇 좀 약하게 하고 살짝 스윙 넣어줘"라고 하면 LLM 에이전트가 편집 도구를 골라 실행하고, 적용하기 전에 **바뀐 소리와 원래 소리를 번갈아 들려** 준다. FL Studio · Logic · Cubase · Ableton에서 내보낸 `.mid`를 그대로 쓰고, 고친 결과는 다시 `.mid`나 음원으로 내보낸다.

![데모: MIDI 열기 → 말로 편집 → 비교해서 듣기 → 적용 → 피아노롤에서 직접 고치기](docs/demo.gif)

> **v0.3** 말로 만들기까지 완료. 드럼 · 베이스 · 화음 반주 · 새 멜로디를 말로 만들고, 한 번에 편곡하고, 프리코러스와 후렴을 이어 붙인다. 다음은 2절 · 브리지 · 아웃트로까지 한 곡으로 완성하기(v0.4)다. 앱 화면에는 아직 처음 이름인 Compose Agent로 나온다. 계획은 [docs/roadmap.md](docs/roadmap.md), 배포는 v1.0에서 한 번에.

## 한 번의 편집 흐름

1. **말하기** — "9마디부터 패드 약하게 하고 베이스 2키 올려줘", 또는 피아노롤에서 부분을 끌어 고르고 "여기 한 옥타브 올려줘"
2. **에이전트** — 도구를 골라 실행한다(실행 단계가 채팅에 실시간으로 보임). 도구가 오류를 돌려주면 읽고 인자를 고쳐 다시 부른다
3. **미리보기** — 곡은 아직 그대로. 바뀔 음은 라임색, 원래 위치는 점선. **B** 키로 바뀐 소리 ↔ 원래 소리, 구간 반복으로 같은 마디를 계속
4. **적용 · 고치기 · 취소** — 적용하면 히스토리에 남고 언제든 되돌린다. "아니 스윙은 빼줘"처럼 말하면 미리보기를 버리고 다시 한다

## 할 수 있는 것

| 분야 | 기능 |
| --- | --- |
| **말로 편집** | 조옮김 · 옥타브 · 퀀타이즈 · 세기 · 스윙 · 템포 · 음 지우기 · 음 길이(스타카토 · 레가토) · 마디 복사 · 반복 · 사람이 친 느낌(휴머나이즈) · 점점 세게/여리게 · 트랙 볼륨 · 팬 · 악기 · 드럼 킷 · 드럼 소리 하나씩 바꾸기 · 트랙 복제 · 코드에서 탑노트 · 베이스 라인 뽑기 |
| **오디오 → MIDI** | WAV · FLAC · OGG · MP3 · AIFF를 열면 음을 읽어 MIDI 트랙으로 바꿔 연다 ([Basic Pitch](https://github.com/spotify/basic-pitch) 구조에 샘플팩 스타일 합성 루프로 직접 이어서 학습한 모델, 1분짜리가 약 2초). 템포는 파일 이름("98 BPM")에서, 없으면 열 때 묻고 모르면 소리로 짐작한다(샘플팩 루프 90곡 중 77곡). 음이 대부분 박에 붙어 있으면 16분 격자에 맞춘다. 여러 악기가 섞인 루프도 조성 · 코드는 미디로 읽은 것만큼 맞힌다(조성 88곡 중 69곡 · 미디로는 66곡, 박마다 코드 근음 중간 75%). 설계와 한계는 [docs/audio-to-midi.md](docs/audio-to-midi.md) |
| **화성** | 조성 · 코드 분석(코드 띠: 코드 이름 · 로마숫자 · 화성 기능 색), "무슨 키야? · 9~12마디 코드 뭐야? · 여기 코드 뭐야?" · 리하모니 제안 3가지(가볍게 · 재지하게 · 색다르게, 멜로디와 세게 부딪히는 코드는 뺌) · 제안 카드를 눌러 코드 띠에서 비교 · "이걸로 바꾸기"로 건반 · 패드 · 베이스를 새 코드로(미리보기) |
| **만들기** | "재즈바 같은 코드로" — 멜로디에 맞는 코드를 다섯 가지 색(기본 · 어둡게 · 밝게 · 세련되게 · 애틋하게)으로 계산해 LLM이 분위기에 맞는 것을 고르고 까닭을 말한다 · "이 코드에 베이스라인 만들어줘" — 드럼의 킥과 반주 리듬에 맞춰 코드 근음부터 이어 주는 음까지 깐다 · "패드 하나 깔아줘" — 곡의 코드를 읽어 새 트랙에 패드를 깐다 (곡 편성에 맞는 소리, 베이스와 멜로디 사이 음역, 코드끼리 덜 움직이게 이음) · "펑키한 드럼 깔아줘" — 실제 드러머 연주(Groove MIDI)에서 곡 템포에 맞는 루프를 찾아 멜로디 박자에 맞춰 깐다 (세기 · 같은 연주의 필인은 그대로) · "트랩 느낌 멜로디 하나 지어줘" — 실제 곡의 멜로디 통계(Lakh MIDI)로 8마디씩 묻고 답하는 새 멜로디를 짓는다 (Lakh 멜로디와 똑같은 8음 조각이 나오면 다시 만듦) · "드럼이랑 베이스, 패드 깔아줘 · 재즈풍으로 반주 전부" — 여러 파트를 계획표대로 한 번에 깔고 트랙끼리 점검해 계획 카드로 보여 준다 (멜로디만 있는 `samples/lofi_melody.mid`로 해 볼 수 있다) |
| **내 샘플** | 원샷 WAV 폴더를 넣으면 종류(베이스 · 패드 · 건반 · 플럭 · 리드 · 벨)와 녹음된 음, 드럼이면 역할(킥 · 스네어 · 햇 …)을 알아내 트랙 · 드럼 레인마다 어울리는 샘플을 추천한다. 같은 패드 · 벨이라도 어두운지, 천천히 커지는지, 일렁이는지, 넓은지를 재서 곡에 바라는 성격에 가까운 소리를 고른다. 트랙 악기 메뉴 · 드럼 레인 메뉴에서 고르거나 "패드를 더 어두운 내 샘플로", "킥만 내 샘플로"라고 말한다. 루프는 리듬을 하이햇 MIDI로 옮기거나 오디오 트랙으로 그대로 깐다. 파일은 브라우저에만 저장(서버에 안 올림) |
| **화면에서 직접** | 피아노롤 편집(더블클릭 추가 · 끌어 옮기기 · 길이 · 지우기 · 여러 개 고르기 · 격자에 붙이기 · 정박에 맞추기 Q) · 가로 · 세로 확대 · 축소(Ctrl+휠) · 벨로시티 편집 · 드럼 소리별 크기 · 악기 128종 · 드럼 킷 9가지 · 레인별 드럼 소리 40가지 · 볼륨 · 팬 |
| **듣기** | 실제 악기 샘플 재생(오르간 · 패드 · 스트링은 길게 눌러도 끊기지 않게 녹음 가운데를 이어 붙임) · 바뀐 소리/원래 소리 비교 · 구간 반복 · 음소거 · 솔로 · 단축키 19개(? 키로 목록) |
| **기록** | 히스토리(무엇을 · 언제) · 되돌리기 · 새로고침 · 서버 재시작 뒤에도 그대로(SQLite) |
| **내보내기** | MIDI(전체 곡 · 트랙 하나 · 트랙별 .zip) · 음원(WAV · MP3 · FLAC · OGG · M4A · MP4) — 들리는 그대로 |
| **DAW 파일 읽기** | 10번 채널 · 트랙 이름(FPC · Drum Rack …) · 음 패턴으로 드럼을 찾아 Logic Drummer 트랙도 드럼으로 인식 |

LLM이 음을 직접 **지어내지** 않는다. 새 멜로디 · 반주 · 드럼은 생성기(코드)가 만들고, 아직 못 하는 요청(대선율 …)에는 흉내 내지 않고 못 한다고 말한 뒤 할 수 있는 것을 제안한다.

## 에이전트 설계

- **계산은 검증된 코드가, LLM은 고르기와 설명만.** 음을 직접 쓰게 하지 않고 도구(Project → 새 Project 순수 함수, 인자는 JSON Schema로 검증)만 부르게 해서 결과를 테스트하고 숫자로 평가할 수 있다.
- **미리보기로만 바꾼다.** 에이전트 편집은 적용 전까지 미리보기에 쌓이고, 사용자가 듣고 정한다. 미리보기를 고치라는 말("아니", "말고")에는 `start_over`로 미리보기를 버리고 처음부터 한다.
- **화면과 대화가 이어진다.** 피아노롤에서 고른 부분이 메시지와 함께 가서 "여기 · 이 부분"이 그 범위를 가리킨다. 화면에서 바꾼 악기 · 볼륨도 히스토리와 대화에 같은 문장으로 남는다.
- **화성은 엔진이 계산한다.** 조성 · 코드 · 대리코드는 직접 만든 분석 엔진(music21 없이)이 규칙으로 계산하고, LLM은 결과를 고르고 설명만 한다. LLM에게 음 목록만 주고 조성을 맞히게 하면 샘플팩 37곡 중 15~19곡, 엔진은 25곡이었다(아래 평가, 엔진은 지금 28곡).
- **여러 파트는 계획 → 실행 → 점검.** "로파이로 반주 전부 깔아줘, 9마디부터 더 꽉 차게"처럼 파트가 얽힌 요청은 LLM이 계획표(파트 · 마디 · 장르 · 진행 · 더 꽉 차게 할 구간)만 쓰고(`arrange`), 순서(드럼 → 킥에 맞춘 베이스 → 화음)와 실행은 코드가 한다. 깐 뒤에는 트랙끼리 점검(반음 부딪힘 · 같은 높이 겹침 · 그 구간이 실제로 꽉 찼는지)해 결과와 화면 계획 카드에 적는다. 예전처럼 LLM이 생성 도구를 이어 부르게 했을 때는 베이스를 드럼보다 먼저 만들어 킥에 못 맞추거나, "더 꽉 차게"가 안 됐는데도 됐다고 답했다. 점검에 가장 많이 걸리던 반음 부딪힘(멜로디가 C를 끄는데 패드가 B)은 화음 · 베이스 생성기가 음을 고를 때부터 피한다 — 3음이 부딪히면 sus4로 (긴 요청 9개에서 부딪힘 평균 4.2 → 0.7박). 화음 트랙 없이 멜로디만 있는 곡은 분석으로 읽지 않고 조성의 음계 화음 중에서 멜로디에 맞는 코드를 붙인다(민요 512곡에서 정답과 근음이 같은 비율 43 → 58%). 반주는 4마디마다 멜로디를 비켜 가는 높이(멜로디 아래, 멜로디가 낮으면 위)에 장르 리듬(소울은 당겨 치기 · 7 · 9음)으로 친다. 멜로디가 쉬어 코드를 못 읽는 마디는 같은 8마디 묶음의 다른 4마디 진행을 되풀이해 채운다(코드가 확실한 147곡에서 4마디를 지워 보면 근음 72%, 앞 코드를 이어 끌 때는 42%).
- **꼭 지켜야 하는 건 코드로.** "C major"를 "C 장조"로 바꿔 말하기, 영어 질문에 한국어로 답하기처럼 프롬프트로 일러도 가끔 어기는 것은 후처리 · 메시지 덧붙이기로 보장한다.
- **LLM은 바꿔 끼운다.** 기본은 Claude(Anthropic), OpenAI 형식(OpenAI · Ollama · Gemini)도 같은 코드로. 명령마다 같은 도구 설명 · 규칙에 프롬프트 캐시를 걸어 입력의 94~99%를 캐시로 읽는다.

## 평가

정답 있는 명령 153개 + 여러 턴 대화 18개를 실제 모델로 돌려 **도구와 인자가 정답과 맞는지** 채점한다 (`backend/eval/`). 같은 명령을 여러 번 돌려 불안정한 것을 찾는다. 화성 질문 · 리하모니 · 반주 만들기 · 편곡 · 내 샘플 · 영어 질문(답에 한글이 없어야 정답)도 들어 있다.

| 모델 | 정답 | 응답 시간 (중앙값) |
| --- | --- | --- |
| **Claude Haiku 5.5** (기본, v0.3, 2026-12-21) | **171/171** | 3.2초 |
| Claude Haiku 5.5 (v0.3 진행 중, 2026-12-15) | 167/169 | 2.6초 |
| Claude Haiku 5.5 (v0.3 진행 중, 2026-12-14) | 163/163 | 2.8초 |
| Claude Haiku 5.5 (v0.3 진행 중, 2026-12-01) | 159/159 | 기록 없음 |
| Claude Haiku 5.5 (v0.3 진행 중, 2026-11-29) | 158/158 | 3.2초 |
| Claude Haiku 5.5 (v0.2) | 95/95 | 3.1초 |
| Claude Haiku 5.5 (v0.1, 79개) | 79/79 (4회 모두) | 2.6초 |
| Claude Sonnet 5.5 (v0.1, 79개) | 79/79 (2회 모두) | 3.3초 |
| OpenAI gpt-6-luna (v0.1, 79개 · 이전 기본) | 78/79 | 2.9초 |

문항은 기능을 더할 때마다 늘렸다.

**화성 분석 엔진**은 정답을 아는 코드 진행을 코드로 576곡 만들어 개발에 쓰고(진행 8개 × 12개 조 × 보이싱 6가지), 실제 샘플팩 루프 37곡은 시험용으로 따로 둔다 (`python -m eval.harmony`, LLM 없음).

| | 결과 |
| --- | --- |
| 생성 곡 코드 (7화음까지 · 박마다) | 98% |
| 생성 곡 조성 | 576/576 |
| 샘플팩 37곡 조성 — 엔진 / LLM 단독 / LLM + 엔진 (3회, 엔진이 25곡일 때 잰 비교) | 25 → 지금 28 / 15~19 / 21~23 |
| 제안대로 바꾼 곡을 엔진이 다시 읽으면 제안과 같은 코드 — 샘플 곡 / 샘플팩(구성음) | 98% / 93% |

평가로 찾아 고친 실수들 — 없는 트랙을 비슷한 트랙으로 짐작하기, "4옥타브"를 되는 값(3)으로 바꿔 버리기, 마디 범위가 다른 편집에 번지기, 새 규칙 한 줄("거절하지 말고")이 다른 분야 행동을 바꾼 회귀, 모든 트랙을 빈 목록으로 보내 아무것도 안 바꾸고 "만들었어요"라고 답하기 — 은 [docs/eval.md](docs/eval.md)에 회차별로 남겼다. 개발 과정의 문제 · 시도 · 결과는 [docs/devlog.md](docs/devlog.md).

## 구조

```
cowrite/
├── backend/                FastAPI · Python
│   ├── app/
│   │   ├── models/         Project · Track · Note (시간 단위 = 박) · 트랙이 내는 소리와 역할 읽기
│   │   ├── midi_io/        MIDI ↔ Project 변환 (DAW별 드럼 인식, 한글 트랙 이름) · 오디오 → 음표
│   │   ├── tools/          도구 39개 — 편집 · 만들기 · 분석 · 제안 (순수 함수 + 인자 검증 · JSON Schema)
│   │   ├── harmony/        조성 · 코드 분석 · 대리코드 제안 · 제안대로 보이싱 바꾸기
│   │   ├── generate/       드럼 · 베이스 · 화음 · 멜로디 만들기 · 만든 음 검사 · 실제 드러머 연주 루프
│   │   ├── arrange/        곡 읽기(역할 · 음역 · 구간) · 편곡 점검 · 악기 추천
│   │   ├── agent/          에이전트 루프 · 시스템 프롬프트 · LLM 연결(Claude · OpenAI 형식)
│   │   ├── store/          버전 · 미리보기 · 대화 저장 (메모리 + SQLite)
│   │   └── api/            REST · SSE(에이전트 진행 상황) · 음원 변환(ffmpeg)
│   ├── eval/               평가 (명령 · 대화 · 채점 · 결과 기록)
│   ├── train/              오디오 → 음표 모델 학습 코드
│   └── tests/              pytest 837개
├── frontend/               React · TypeScript · Vite · zustand
│   └── src/
│       ├── audio/          catalog(악기 · 드럼 목록) · engine(늦게 불러오기) · player · instruments(Tone.js) · render(음원)
│       ├── components/     TopBar · TrackList · PianoRoll · ChordStrip(코드 띠) · Overview · ChatPanel · VersionPanel(히스토리) …
│       ├── store/          project · chat · player · harmony · reharm(제안 비교)
│       └── shortcuts.ts    단축키
├── samples/                시연 · 테스트용 MIDI (코드로 생성)
├── scripts/                샘플 생성 · 드럼 소리 받기
└── docs/                   로드맵 · 평가 · 개발 기록
```

## 실행 방법 (Windows)

필요한 것: Python 3.11 이상, Node.js 20 이상. 선택: [ffmpeg](https://ffmpeg.org/download.html) — PATH에 있으면 음원을 MP3 · FLAC · OGG · M4A · MP4로도 내보낸다(없으면 WAV만).

**1. 백엔드** (터미널 1)

```powershell
cd backend
python -m venv compose_venv
compose_venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env    # 그다음 .env에 ANTHROPIC_API_KEY 넣기
python ..\scripts\get_sounds.py    # 기본 드럼 · 원샷 소리 받기 (처음 한 번)
uvicorn app.main:app --reload --port 8100
```

에이전트는 기본으로 Claude를 쓴다: `backend/.env`에 `ANTHROPIC_API_KEY`, 모델은 `ANTHROPIC_MODEL`(기본 `claude-haiku-5-5`). OpenAI 형식 서버는 `LLM_PROVIDER=openai`와 `OPENAI_API_KEY` · `OPENAI_MODEL` · `OPENAI_BASE_URL`. 키가 없어도 나머지 기능은 동작하고 채팅만 503 `llm_unavailable`을 돌려준다. `.env`를 바꾸면 백엔드를 다시 켠다. API 문서: `http://localhost:8100/docs`

**2. 프론트엔드** (터미널 2)

```powershell
cd frontend
npm install
npm run dev
```

`http://localhost:5174`를 열고 **MIDI 열기**(오디오도 된다)나 처음 화면의 샘플을 누른다. 프로젝트는 `backend/data/compose.db`에 저장된다(공개 저장소에 올라가지 않음).

**한 번에 켜기** (Windows, 1 · 2를 한 번 해 둔 뒤): `powershell -ExecutionPolicy Bypass -File scripts\dev.ps1` — 8100 · 5174를 잡고 있던 옛 서버를 끄고 백엔드 · 프론트엔드를 각각 새 창으로 연다. 끌 때는 창을 닫는다. 백엔드는 코드가 바뀌면 watchfiles가 다시 켠다 (Windows에서는 `--reload`가 다시 켜는 중에 멈춰 옛 코드로 계속 도는 일이 있었다).

**테스트 · 평가**

```powershell
cd backend
pytest                                            # 837개
compose_venv\Scripts\python -m eval.run           # 실제 LLM으로 169개 (API 비용 발생, 요금 제한에 걸리면 --workers 1)
compose_venv\Scripts\python -m eval.run --models claude-haiku-5-5,claude-sonnet-5-5 --repeat 3
compose_venv\Scripts\python -m eval.harmony       # 화성 분석 엔진 (LLM 없음 · 무료)
compose_venv\Scripts\python -m eval.harmony_llm   # LLM 단독 vs LLM + 엔진 (API 비용 발생)
compose_venv\Scripts\python -m eval.harmony_agent # 실제 에이전트에게 샘플팩 조성 묻기 (API 비용 발생)
compose_venv\Scripts\python -m eval.transcribe    # 오디오 → MIDI, 샘플팩의 wav · mid 짝 (LLM 없음 · samples/private 필요, 뒤에 모델.onnx를 주면 그 모델로)
```

## 샘플 MIDI

`samples/`의 파일은 전부 코드로 만든 것이라 저작권 걱정 없이 시연 · 테스트에 쓸 수 있다 (`backend\compose_venv\Scripts\python scripts\make_samples.py`로 다시 만듦).

| 파일 | 내용 |
| --- | --- |
| `lofi_groove.mid` | 84 BPM · 16마디 · 드럼 · 베이스 · Rhodes · 패드 · 멜로디. 메인 데모 |
| `fl_style_loose.mid` | FL Studio식 — 드럼 이름 `FPC`(10번 채널 아님), 악기 번호 전부 0, 박자 · 세기가 흔들림 |
| `waltz_3_4.mid` | 3/4 박자 |
| `tempo_change.mid` | 5마디부터 100 → 130 BPM (첫 템포만 쓰고 안내) |

## DAW에서 MIDI 내보내기

| DAW | 내보내기 |
| --- | --- |
| FL Studio | **File → Export → MIDI file…** |
| Logic Pro | 리전을 고르고 **File → Export → Selection as MIDI File…** |
| Cubase | **File → Export → MIDI File…** |
| Ableton Live | MIDI 클립 우클릭 → **Export MIDI Clip…** (클립마다 하나씩) |

트랙 이름을 붙여 두면 앱에서도 그 이름으로 보인다. 앱에서 내보낸 `.mid`에는 악기 번호 · 볼륨(CC7) · 팬(CC10) · 드럼 킷 번호가 들어간다. 레인별로 고른 드럼 소리는 MIDI 표준에 담을 곳이 없어 이 앱에만 남는다(음원에는 담긴다).

v0.1의 제한: 템포 · 박자 변화가 있으면 첫 값만 쓴다 (화면에 안내가 뜬다).

## API

| 메서드 | 경로 | 설명 |
| --- | --- | --- |
| POST | `/api/v1/projects` | MIDI 업로드 → Project. 오디오(.wav · .flac · .ogg · .mp3 · .aiff, 100MB · 10분까지)는 음표로 바꿔서 (`bpm` 폼 값을 주면 그 템포로) |
| GET | `/api/v1/projects` · `/{id}` · `/{id}/session` | 최근 프로젝트 · 현재 버전 · 다시 열기(미리보기 · 대화 포함) |
| POST | `/api/v1/projects/{id}/chat/stream` | 말로 편집 → 미리보기. 진행 상황을 SSE로 (`/chat`은 한 번에). 화면에서 고른 부분을 `selection`으로 |
| POST | `/api/v1/projects/{id}/preview/apply` · `/cancel` | 미리보기 적용 · 버리기 |
| GET | `/api/v1/projects/{id}/harmony` (`?preview=true`) | 조성 · 구간별 코드 · 로마숫자 · 화성 기능 (코드 띠) |
| GET · POST | `/api/v1/projects/{id}/versions` · `/versions/{n}/restore` · `/undo` | 히스토리 · 되돌리기 (지우지 않고 새로 남김) |
| POST | `/api/v1/projects/{id}/tracks/{tid}/notes` · `/velocities` · `/instrument` · `/mix` · `/drum-sound` · `/lane` | 화면에서 직접 편집 (화면이 본 버전과 다르면 409) |
| GET | `/api/v1/projects/{id}/export` (`?track=`) · `/export/tracks` | `.mid` · 트랙 하나 · 트랙별 `.zip` |
| POST | `/api/v1/audio/convert?format=mp3` | 브라우저가 만든 WAV → 음원 형식 (ffmpeg) |

오류는 `{"error": {"code": "...", "message": "..."}}` 형식으로 돌려준다.

## 소리 출처

| 쓰는 곳 | 샘플 | 라이선스 |
| --- | --- | --- |
| 멜로디 악기 · 기본 "고음질" 세트의 피아노 | [Salamander Grand Piano](https://archive.org/details/SalamanderGrandPianoV3) by Alexander Holm, 재생할 때 tonejs.github.io에서 불러옴 | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| 멜로디 악기 · 기본 "고음질" 세트의 기타 · 베이스 · 현악 · 관악 · 하프 · 오르간 등 24개 | [tonejs-instruments](https://github.com/nbrosowsky/tonejs-instruments) by Nicholaus Brosowsky (원래 녹음: [VSCO 2 CE](https://github.com/sgossner/VSCO-2-CE) · [Karoryfer](https://www.karoryfer.com/karoryfer-samples) · freesound.org · 아이오와 대학), 재생할 때 jsDelivr에서 불러옴 (`scripts/hq_soundset.py`가 악기 목록 · 크기 보정표를 만든다) | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| 신스 패드 3개 (뉴에이지 · 콰이어 · 스윕) | FreePats [new-age](https://github.com/freepats/new-age) · [synth-pad-choir](https://github.com/freepats/synth-pad-choir) · [sweep-pad](https://github.com/freepats/sweep-pad), 재생할 때 jsDelivr에서 불러옴 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| 멜로디 악기 (General MIDI 128개 — 고음질 세트에 없는 악기도) | [FluidR3 GM](https://github.com/gleitz/midi-js-soundfonts) by Frank Wen, 재생할 때 gleitz.github.io에서 불러옴 | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| 멜로디 악기 · 고를 수 있는 세트 | [Musyng Kite](http://www.synthfont.com/SoundFonts/Musyng.sfpack) · [FatBoy](https://fatboy.site) ([midi-js-soundfonts](https://github.com/gleitz/midi-js-soundfonts)에서 mp3로 바꾼 것), 화면 위 "소리"에서 고르면 재생할 때 gleitz.github.io에서 불러옴 | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) — 이 소리로 만든 음원을 배포하면 같은 조건이 붙을 수 있어 음원 내보내기 메뉴에 알린다 |
| 내 샘플 | 사용자가 넣은 파일. 그 브라우저(IndexedDB)에만 저장되고 서버 · 저장소에는 올라가지 않는다. 곡에는 샘플 이름만 남고, 샘플이 없는 곳에서는 트랙 악기로 들린다 | 사용자 샘플의 라이선스를 따름 |
| 일렉 기타 (깨끗한 소리 · 뮤트 · 오버드라이브 · 디스토션) | FreePats Electric Guitar FSBS [clean](https://github.com/freepats/electric-guitar-FSBS-clean) · [dist2](https://github.com/freepats/electric-guitar-FSBS-dist2), `scripts/get_sounds.py`로 받아 줄임 (저장소에는 소리 파일이 없음) | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| 통기타 · 나일론 기타 | Meta Open Sound [Meta Steel Guitar](https://github.com/facebookincubator/Meta-open-sound/tree/main/systems/instruments/meta-steel-guitar) · [Meta Nylon Guitar](https://github.com/facebookincubator/Meta-open-sound/tree/main/systems/instruments/meta-nylon-guitar), `scripts/get_sounds.py`로 받아 줄임 (저장소에는 소리 파일이 없음) | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| 드럼 (킷 9가지 · 소리 40가지, 클랩 둘은 직접 합성) | [Sonic Pi](https://github.com/sonic-pi-net/sonic-pi/tree/dev/etc/samples) 샘플 (원본 freesound.org), `scripts/get_sounds.py`로 받음 (저장소에는 소리 파일이 없음) | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| 기본 원샷 (샘플팩이 없을 때의 808 · 플럭 · 보컬 찹 · 넘기는 소리) | 808 · 플럭은 `scripts/get_sounds.py`가 직접 합성. 보컬은 [Beautiful Soul Woman Vocal Shots](https://freesound.org/people/CVLTIV8R/sounds/817609/) (노래 Kait Rayn, 올린이 CVLTIV8R)를 자른 것, [XSXB-Band-Samples](https://github.com/sparklecatta-lang/XSXB-Band-Samples)에서 받음 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |

샘플을 못 불러오면(오프라인 등) 그 트랙만 Tone.js 신스 소리로 재생하고 화면에 알려 준다.

## 데이터 출처

| 쓰는 곳 | 데이터 | 라이선스 |
| --- | --- | --- |
| 멜로디 만들기의 통계 · 겹침 검사 | [Lakh MIDI Dataset](https://colinraffel.com/projects/lmd/) (Colin Raffel). 26,110곡의 멜로디 트랙에서 박마다 코드음 비율 · 음 움직임 · 마디 리듬만 세어 `backend/app/generate/melody_stats.json`에, 8음 조각의 지문(32비트 숫자, 되돌려 음을 알 수 없음)을 `melody_avoid.bin`에 담았다. 곡의 음은 담지 않는다. Raffel, "Learning-Based Methods for Comparing Sequences, with Applications to Audio-to-MIDI Alignment and Matching", PhD Thesis, 2016 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| 분위기 · 장르에 맞는 코드 진행 | [MidiCaps](https://huggingface.co/datasets/amaai-lab/MidiCaps) (AMAAI Lab)와 [WaivOps NRG-CP](https://zenodo.org/records/15304989). 되풀이되는 네 마디 진행 122개의 이름과 장르별 횟수 · 분위기 점수만 `scripts/build_progressions.py`로 세어 `backend/app/harmony/progressions.json`에 담았다. 곡의 음은 담지 않는다. Melechovsky et al., "MidiCaps: A Large-scale MIDI Dataset with Text Captions", ISMIR 2024 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). 만든 표는 CC BY-SA 4.0 |
| 메인 루프의 짧은 모양 · 리듬 | Lakh MIDI Dataset의 전자음악 · 팝 반주 루프에서 세 곡 넘게 같이 쓰는 한 마디 음 모양과 여덟 곡 넘게 쓰는 리듬만, 둘을 떼어 `backend/app/generate/riffs.json`에 담았다 (`scripts/build_riffs.py`). 한 곡에만 있는 멜로디는 담지 않는다. 조는 MidiCaps의 것을 썼다 | Lakh [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · MidiCaps [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| 발라드 · 어쿠스틱 팝 · 신스팝 밴드의 리듬 | 위의 Lakh MIDI Dataset과 MidiCaps(장르 이름표), [POP909](https://github.com/music-x-lab/POP909-Dataset) (Ziyu Wang 외, MIT). 치는 자리의 비율만 재서 참고했고, 연주표는 직접 썼다 |
| 분위기에 맞는 악기 · 메인 루프 모양 | 위의 MidiCaps(분위기 · 악기 이름표)와 Lakh MIDI Dataset(음). `scripts/build_moods.py`로 분위기마다의 차이만 재서 `backend/app/generate/moods.py`에 숫자로 적었다. 곡의 음은 담지 않는다 | MidiCaps [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) · Lakh [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). 잰 표(`LIFT` · `LINE`)는 CC BY-SA 4.0 |
| 오디오 → MIDI | [Basic Pitch](https://github.com/spotify/basic-pitch) (Spotify) 0.4.0의 모델 파일 `nmp.onnx`를 `backend/app/midi_io/basic_pitch/`에 담고(LICENSE · NOTICE 함께), 창 나누기 · 음표 묶기 코드를 `transcribe.py`로 옮겼다. 앱이 쓰는 `nmp_cowrite.onnx`는 그 뒤쪽 층을 합성 루프로 이어서 학습해 바꾼 것이다(CHANGES.md, 학습 코드 `backend/train/transcriber` — 합성에 FluidR3 GM 녹음 사용). Bittner et al., "A Lightweight Instrument-Agnostic Model for Polyphonic Note Transcription and Multipitch Estimation", ICASSP 2022 | [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0) |
| 드럼 만들기의 실제 연주 (록 · 붐뱁 · 로파이 · 팝 · 펑크 · 소울 · 재즈 · 라틴) | [Groove MIDI Dataset](https://magenta.tensorflow.org/datasets/groove) (Google LLC, Magenta) — 실제 드러머 연주 MIDI. `scripts/build_grooves.py`로 2 · 4마디 루프를 잘라 고르고 드럼 번호를 General MIDI로 바꿔 `backend/app/generate/grooves.json`에 담았다. Gillick et al., "Learning to Groove with Inverse Sequence Transformations", ICML 2019 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

## 라이선스

Copyright 2026 Overlay1010. [Apache License 2.0](LICENSE)

쓰고 고치고 배포할 수 있다. 배포할 때는 `LICENSE`와 [`NOTICE`](NOTICE)에 적힌 출처를 함께 싣고, 고친 파일에는 고쳤다고 적어야 한다. 위 [소리 출처](#소리-출처) · [데이터 출처](#데이터-출처)에 적은 다른 사람의 자료는 각자의 라이선스를 따른다.
