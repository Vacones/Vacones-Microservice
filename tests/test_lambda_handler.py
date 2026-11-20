from threading import Lock
import pytest
from app import lambda_handler


def _event(path, method='GET', body=None, headers=None):
    return {
        'version': '2.0', 'routeKey': '$default', 'rawPath': path,
        'rawQueryString': '', 'headers': headers or {},
        'requestContext': {'http': {'method': method, 'path': path,
                                   'sourceIp': '127.0.0.1', 'userAgent': 'test'}},
        'isBase64Encoded': False, 'body': body,
    }


def test_lambda_reuses_loaded_runtime(monkeypatch):
    monkeypatch.setenv('BCS_SERVICE_TOKEN', 'test-token')
    class Reader:
        def read(self, _id, _key):
            raise FileNotFoundError()

    class Runtime:
        pass

    calls = []
    app = lambda_handler.app

    def initialize():
        calls.append(1)
        app.state.runtime = Runtime()
        app.state.photo_reader = Reader()
        app.state.inference_lock = Lock()

    monkeypatch.setattr(app.state, 'initialize_runtime', initialize)
    try:
        assert lambda_handler.handler(_event('/ready'), None)['statusCode'] == 200
        assert lambda_handler.handler(_event('/ready'), None)['statusCode'] == 200
        assert len(calls) == 1
    finally:
        del app.state.runtime
        del app.state.photo_reader
        del app.state.inference_lock


def test_lambda_requires_service_token(monkeypatch):
    monkeypatch.delenv('BCS_SERVICE_TOKEN', raising=False)
    with pytest.raises(RuntimeError, match='BCS_SERVICE_TOKEN'):
        lambda_handler.handler(_event('/health'), None)
