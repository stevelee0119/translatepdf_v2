"""
PyInstaller 런타임 훅.
paddle은 site.getsitepackages() 아래에서 자신의 라이브러리 폴더(paddle/libs)를 찾는데,
실행 파일 안에서는 그 목록에 번들 폴더가 없어 OCR 실행 시 라이브러리를 찾지 못한다.
"""
import site
import sys

_original = site.getsitepackages


def _with_bundle_dir(prefixes=None):
    return [sys._MEIPASS] + _original(prefixes)  # pylint: disable=protected-access


site.getsitepackages = _with_bundle_dir
