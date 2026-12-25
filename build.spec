# -*- mode: python ; coding: utf-8 -*-
"""
build.spec — PyInstaller 빌드 설정
실행: pyinstaller build.spec
"""

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=[],
    datas=[
        # 리소스 파일 포함
        ('resources', 'resources'),
        ('ui/styles', 'ui/styles'),
    ],
    hiddenimports=[
        # PySide6
        'PySide6.QtCore',
        'PySide6.QtGui',
        'PySide6.QtWidgets',
        # PDF
        'pypdfium2',
        'pdfplumber',
        # OCR (PaddleOCR는 최초 실행 시 다운로드)
        'PIL',
        'PIL.Image',
        'numpy',
        # 번역
        'transformers',
        'transformers.models.marian',
        'sentencepiece',
        'ctranslate2',
        'sacremoses',
        # 문서 생성
        'docx',
        'docx.shared',
        'docx.oxml',
        # hwpx
        'hwpx',
        # 유틸
        'huggingface_hub',
        'tqdm',
        'requests',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # 불필요한 패키지 제거
        'tkinter',
        'matplotlib',
        'scipy',
        'sklearn',
        'jupyter',
        'IPython',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='PDF변환번역기',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,           # GUI 앱 — 콘솔창 숨김
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='resources/icons/app.ico',   # 아이콘 (생성 필요)
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='PDF변환번역기',
)
