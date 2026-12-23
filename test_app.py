"""CI 里跑的测试：验证「接口契约」而不是「模型效果」。"""
from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def test_health_and_ready():
    assert client.get("/health").status_code == 200
    assert client.get("/ready").json()["status"] == "ready"


def test_p1_needs_approval():
    r = client.post("/ask", json={"question": "生产环境订单系统大面积中断"})
    assert r.status_code == 200
    body = r.json()
    assert body["priority"] == "P1"
    assert body["need_approval"] is True
    assert body["trace"]  # 轨迹留痕
    assert "request_id" in body


def test_p3_auto_reply():
    r = client.post("/ask", json={"question": "想咨询一下进度"})
    assert r.status_code == 200
    assert r.json()["priority"] == "P3"
    assert r.json()["need_approval"] is False


def test_input_validation():
    assert client.post("/ask", json={"question": ""}).status_code == 422
    assert client.post("/ask", json={"question": "x" * 600}).status_code == 422


def test_metrics_increment():
    before = client.get("/metrics").json()["requests"]
    client.post("/ask", json={"question": "登录报错"})
    assert client.get("/metrics").json()["requests"] == before + 1
