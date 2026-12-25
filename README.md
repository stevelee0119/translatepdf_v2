# PDF 변환·번역기 (translatepdf_v2)

영문 PDF(교범·학술논문 등)를 편집 가능한 **hwpx / docx**로 변환하고  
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

## 주요 기능

| 기능 | 설명 |
|---|---|
| 텍스트 PDF 추출 | 텍스트 레이어가 있는 PDF는 즉시 추출 (OCR 생략) |
| 스캔 PDF OCR | PaddleOCR PP-StructureV3로 레이아웃·표·그림 인식 |
| 편집 가능한 표 | 표 구조(행·열·병합)를 보존한 실제 표로 변환 |
| 로컬 번역 | Helsinki-NLP opus-mt-tc-big-en-ko 또는 NLLB-200 (인터넷 불필요) |
| 영한 병기 | 맞쪽 페이지: 왼쪽 영어, 오른쪽 한국어 |
| 전문 용어집 | 군사·학술 용어를 등록해 일관된 번역 확보 |
| 출력 형식 | hwpx (한/글) + docx (Word) 동시 생성 |

---

## 시작하기

### 1. 가상환경 생성 및 패키지 설치

```powershell
# 가상환경 생성 (최초 1회)
python -m venv .venv
.venv\Scripts\Activate.ps1

# 핵심 패키지 설치
pip install PySide6 pypdfium2 pdfplumber python-docx python-hwpx
pip install paddlepaddle paddleocr[doc-parser]
pip install transformers torch sentencepiece huggingface-hub
```

### 2. 실행

```powershell
python main.py
```

> 번역 모델(~320MB~1.2GB)은 **첫 실행 시 자동 다운로드**됩니다.

---

## 프로젝트 구조

```
translatepdf_v2/
├── main.py              # 진입점
├── core/                # PDF 처리 + 파이프라인
├── ocr/                 # PaddleOCR 연동
├── translate/           # 번역 엔진 + 용어집
├── export/              # docx/hwpx 생성기
├── ui/                  # PySide6 GUI (4단계 플로우)
├── utils/               # 설정·모델 관리
├── build.spec           # PyInstaller 빌드
└── installer/setup.iss  # Inno Setup 설치파일
```

---

## 배포 (설치 파일 빌드)

```powershell
# PyInstaller 설치
pip install pyinstaller

# 빌드 (dist/PDF변환번역기/ 생성)
pyinstaller build.spec

# Inno Setup으로 설치파일(.exe) 생성
# Inno Setup 6 설치 후:
iscc installer\setup.iss
```

---

## 기술 스택

- **GUI**: PySide6 (LGPL)
- **PDF**: pypdfium2 + pdfplumber
- **OCR**: PaddleOCR PP-StructureV3 (Apache 2.0)
- **번역**: Helsinki-NLP opus-mt-tc-big-en-ko / NLLB-200 (오픈소스)
- **docx**: python-docx (MIT)
- **hwpx**: python-hwpx (Apache 2.0)

> **개인정보**: 모든 처리는 로컬에서 수행됩니다. 외부 전송 없음.

---

## 알려진 한계

| # | 항목 | 대응 |
|---|---|---|
| R1 | hwpx 이미지 삽입 지원 제한 | 이미지 많은 문서는 docx 권장 |
| R2 | 무료 번역 전문용어 정확도 | 용어집 기능으로 보완 |
| R3 | 복잡한 표 100% 복원 불가 | 검수 권장 항목으로 안내 |
| R4 | OCR/번역 모델 용량·속도 | 첫 실행 후 로컬 캐시, GPU 가속 옵션 |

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
