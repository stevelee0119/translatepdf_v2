"""웹 다운로드 경로 회귀 테스트."""
import pytest

import app as webapp


@pytest.fixture
def client(tmp_path, monkeypatch):
    output_dir = tmp_path / "output"
    (output_dir / "job1").mkdir(parents=True)
    monkeypatch.setattr(webapp, "OUTPUT_DIR", output_dir)
    (tmp_path / "secret.txt").write_text("secret")
    return webapp.app.test_client()


@pytest.mark.parametrize("name", ["manual_원문.docx", "manual_번역.docx", "교범 1_영한병기.hwpx"])
def test_download_serves_korean_filename(client, name):
    (webapp.OUTPUT_DIR / "job1" / name).write_bytes(b"content")

    response = client.get(f"/download/job1/{name}")

    assert response.status_code == 200
    assert response.data == b"content"
    assert "attachment" in response.headers["Content-Disposition"]


def test_download_missing_file_returns_json_404(client):
    response = client.get("/download/job1/없음.docx")

    assert response.status_code == 404
    assert response.get_json() == {"error": "파일을 찾을 수 없습니다."}


@pytest.mark.parametrize("file_id, filename", [("..", "secret.txt"), ("job1", "..")])
def test_download_rejects_path_outside_output_dir(client, file_id, filename):
    with webapp.app.test_request_context():
        response = webapp.app.make_response(webapp.download_file(file_id, filename))

    assert response.status_code == 404
