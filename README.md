# PDF 변환·번역기 (translatepdf_v2)

영문 PDF(교범·학술논문 등)를 편집 가능한 **hwpx / docx** 또는 **pdf**로 변환하고  
한국어 번역본까지 자동 생성하는 **Windows 전용 데스크톱 앱**입니다.

### 한눈에 보기

| | |
|---|---|
| **무엇을** | 영문 PDF(교범·논문 등)를 편집 가능한 hwpx(한/글)·docx(Word)로 바꾸고, 한국어 번역본까지 만듭니다 |
| **특징** | OCR·번역이 모두 **로컬에서 동작 — 인터넷 불필요**. 문서가 외부로 나가지 않습니다 |
| **무엇까지** | 텍스트 PDF는 즉시 추출, 스캔 PDF는 PaddleOCR로 표·레이아웃 인식, 표 구조를 보존한 실제 표로 변환, 영한 맞쪽 병기 |
| **대상** | Windows 데스크톱. 번역 모델은 첫 실행 때 자동 내려받기 |

> ⚠️ 고품질 번역 모델(NLLB-200)은 **비상업용(CC-BY-NC-4.0)**입니다. 상업적으로 쓰려면 opus-mt(CC-BY-4.0) 엔진을 쓰세요. [라이선스](#라이선스) 참고.

---

## 화면

| 옵션 설정 | 결과 확인 |
|---|---|
| ![옵션 설정 화면](docs/images/options.png) | ![결과 확인 화면](docs/images/result.png) |

## 설치 (Windows)

[Releases](https://github.com/stevelee0119/translatepdf_v2/releases)에서 `translatepdf_v*_setup.exe`를 내려받아 실행합니다.
Python 설치가 필요 없습니다. 번역 모델은 첫 변환 때 한 번 내려받습니다(인터넷 필요).

## 주요 기능

| 기능 | 설명 |
|---|---|
| 텍스트 PDF 추출 | 텍스트 레이어가 있는 PDF는 즉시 추출 (OCR 생략) |
| 스캔 PDF OCR | PaddleOCR PP-StructureV3로 레이아웃·표·그림 인식 |
| 편집 가능한 표 | 표 구조(행·열·병합)를 보존한 실제 표로 변환 |
| 로컬 번역 | Helsinki-NLP opus-mt-tc-big-en-ko 또는 NLLB-200 (모델을 내려받은 뒤에는 인터넷 불필요) |
| 영한 병기 | 맞쪽 페이지: 왼쪽 영어, 오른쪽 한국어 |
| 전문 용어집 | 군사·학술 용어를 등록해 일관된 번역 확보 |
| 출력 형식 | hwpx (한/글), docx (Word), pdf (보기·인쇄용) 중 선택 |

---

## 시작하기

### 1. 가상환경 생성 및 패키지 설치

```powershell
# Python 3.11 이상 필요
# 가상환경 생성 (최초 1회)
python -m venv .venv
.venv\Scripts\Activate.ps1

# 패키지 설치 (버전은 requirements-desktop.txt에 고정)
pip install -r requirements-desktop.txt
```

### 2. 실행

```powershell
python main.py
```

> 번역 모델은 **첫 실행 시 자동 다운로드**됩니다. 빠른 번역(opus-mt)은 내려받은 뒤
> 저용량 형식(CTranslate2 int8, 약 210MB)으로 한 번 변환해 사용합니다.

### 3. 웹 서버 배포 (Render)

빌드 명령 끝에 모델 변환 단계가 있어야 합니다 (`render.yaml` 참고).

```
pip install torch --index-url https://download.pytorch.org/whl/cpu && pip install -r requirements.txt && python -m translate.opus_model
```

| 서버 메모리 | 빠른 번역 (opus-mt) | 정확한 번역 (NLLB-200) | 스캔 PDF (OCR) |
|---|---|---|---|
| 512MB | 가능 | 불가 (약 3.5GB 필요) | 미설치 |
| 4GB 이상 | 가능 | 가능 | 별도 설치 필요 |

---

## 프로젝트 구조

```
translatepdf_v2/
├── main.py              # 진입점
├── core/                # PDF 처리 + 파이프라인
├── ocr/                 # PaddleOCR 연동
├── translate/           # 번역 엔진 + 용어집
├── export/              # docx/hwpx/pdf 생성기
├── ui/                  # PySide6 GUI (4단계 플로우)
├── utils/               # 설정·모델 관리
├── build.spec           # PyInstaller 빌드
└── installer/setup.iss  # Inno Setup 설치파일
```

---

## 배포 (설치 파일 빌드)

GitHub Actions(`.github/workflows/release.yml`)가 Windows에서 설치 파일을 만들고,
빌드된 실행 파일로 실제 변환·번역을 점검한 뒤 릴리스에 첨부합니다. 다음 중 하나로 시작합니다.

- **Actions에서 수동 실행**: Actions → "Windows installer" → Run workflow → `version`에 `1.1.0` 입력
- **릴리스 발행**: Releases → Draft a new release → 태그 `v1.1.0` 생성 후 발행 (설치 파일이 자동으로 첨부됨)

직접 빌드하려면 (Windows, Python 3.11, [Inno Setup 6](https://jrsoftware.org/isinfo.php) 필요):

```powershell
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-desktop.txt pyinstaller

# 1) 실행 파일 폴더 생성: dist\PDF변환번역기\
pyinstaller build.spec --noconfirm

# 2) 빌드 결과 점검 (선택): 실제로 변환·번역해 selftest.json에 결과를 남긴다
dist\PDF변환번역기\PDF변환번역기.exe --selftest tests\fixtures\sample.pdf selftest-out --ocr

# 3) 설치 파일 생성: release\translatepdf_v1.1.0_setup.exe
iscc installer\setup.iss
```

---

## 기술 스택

- **GUI**: PySide6 (LGPL)
- **PDF**: pypdfium2 + pdfplumber
- **OCR**: PaddleOCR PP-StructureV3 (Apache 2.0)
- **번역**: Helsinki-NLP opus-mt-tc-big-en-ko (CTranslate2 실행) / NLLB-200 (transformers 실행)
- **docx**: python-docx (MIT)
- **hwpx**: python-hwpx (Apache 2.0)
- **pdf**: reportlab (BSD)

> **개인정보**: 모든 처리는 로컬에서 수행됩니다. 외부 전송 없음.

---

## 알려진 한계

| # | 항목 | 대응 |
|---|---|---|
| R1 | hwpx 이미지 삽입 지원 제한 | 이미지 많은 문서는 docx 권장 |
| R2 | 무료 번역 전문용어 정확도 | 용어집 기능으로 보완 |
| R3 | 복잡한 표 100% 복원 불가 | 검수 권장 항목으로 안내 |
| R4 | OCR/번역 모델 용량·속도 | 첫 실행 후 로컬 캐시, GPU 가속 옵션 |
| R5 | pdf는 원본 배치를 재현하지 않음 (글·표·그림을 순서대로 배치) | 편집이 필요하면 hwpx/docx 사용 |
| R6 | 한글 글꼴 파일이 없는 서버에서는 pdf에 글꼴이 내장되지 않음 | Windows는 맑은 고딕을 내장. 서버에는 나눔고딕 설치 |

---

## 라이선스

이 저장소의 코드는 [Apache License 2.0](LICENSE)으로 배포합니다.

번역·OCR 모델은 첫 실행 때 각자 내려받으며, 코드와 별개로 **각 모델의 라이선스**를 따릅니다.

| 구성 | 모델 | 라이선스 |
|---|---|---|
| 빠른 번역 | Helsinki-NLP/opus-mt-tc-big-en-ko | CC-BY-4.0 |
| 고품질 번역 | facebook/nllb-200-distilled-600M | **CC-BY-NC-4.0 (비상업용)** |
| OCR·레이아웃 | PaddleOCR PP-StructureV3 | Apache-2.0 |
| GUI | PySide6 | LGPL-3.0 |

> **주의:** NLLB-200은 비상업적 이용 조건(CC-BY-NC-4.0)입니다. 상업적 용도로 쓰려면 opus-mt(CC-BY-4.0) 엔진만 사용하거나 조건에 맞는 다른 모델로 교체해야 합니다. PySide6를 설치 파일로 배포할 때는 LGPL 고지·교체 가능성 요건을 지켜야 합니다.

---

## 관련 프로젝트

같은 분야(국방·법무 실무 자동화)의 공개 도구입니다.

- [ACASia_LAW](https://github.com/stevelee0119/ACASia_LAW) — AI가 지어낸 판례·법령 인용과 문서 내 모순을 검증하는 법률 서면 검증 도구
- [newsletter_v2](https://github.com/stevelee0119/newsletter_v2) — 국방·법무 뉴스를 매일 자동 수집·정리해 보내는 일간 브리핑
- [Collecting_resources](https://github.com/stevelee0119/Collecting_resources) — 공공·학술 공개자료를 매일 수집·요약하는 리서치 자동화
