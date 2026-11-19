from fastapi.testclient import TestClient

from app.main import app


def test_health_and_not_ready():
    with TestClient(app) as client:
        assert client.get('/health').json() == {'status': 'alive'}
        assert client.get('/ready').status_code == 503
