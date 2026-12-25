import os

# 소형 서버에서는 번역 스레드를 늘리면 CPU만 더 소모한다. CPU가 많으면 환경변수로 조정한다.
os.environ.setdefault("OMP_NUM_THREADS", "1")
# 탐색 폭을 줄여 속도를 우선한다(품질은 다소 낮아진다). 여유 있는 서버에서는 4로 올린다.
os.environ.setdefault("OPUS_BEAM_SIZE", "1")
# 가중치 사전 포장을 끄면 번역이 약 1.7배 느려지지만, 모델 로딩 순간 메모리가
# 모델 크기의 2배(약 450MB)로 뛰지 않아 512MB 서버에서도 올라간다.
os.environ.setdefault("CT2_PACKED_GEMM", "0")

bind = f"0.0.0.0:{os.environ.get('PORT', '10000')}"
workers = 1
threads = 4
timeout = 600
accesslog = "-"
errorlog = "-"
loglevel = "info"


def post_worker_init(_worker):
    from web_processor import preload_translator
    preload_translator()
