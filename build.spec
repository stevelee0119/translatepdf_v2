# -*- mode: python ; coding: utf-8 -*-
"""
build.spec — PyInstaller 빌드 설정
실행: pyinstaller build.spec --noconfirm
"""
from importlib.metadata import distributions

from PyInstaller.utils.hooks import collect_all, copy_metadata

datas, binaries, hiddenimports = [], [], []

# 실행 중에 데이터 파일·하위 모듈을 동적으로 찾는 패키지는 통째로 담는다.
for package in (
    "paddlex", "paddleocr", "paddle",
    "transformers", "tokenizers", "kernels", "ctranslate2", "sentencepiece", "sacremoses",
    "hwpx", "docx", "pdfplumber", "pdfminer", "pypdfium2", "pypdfium2_raw",
):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(package)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

# paddlex·transformers는 설치된 패키지의 버전 정보를 실행 중에 조회한다.
for dist in distributions():
    try:
        datas += copy_metadata(dist.metadata["Name"])
    except Exception:
        pass

a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports + ['selftest'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=['installer/rthook_site_packages.py'],
    excludes=['tkinter', 'jupyter', 'IPython'],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='PDF변환번역기',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,           # GUI 앱 — 콘솔창 숨김
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='PDF변환번역기',
)
