from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import create_app


class FakeRuntime:
    def detect_and_crop(self, image):
        return image

    def predict_crops(self, crops):
        assert len(crops) == 2
        return {
            'bcs': 2.75, 'bcs_continuo': 2.812, 'rango': [2.5, 3.0],
            'alerta_flaca': True, 'pred_por_foto_sin_calibrar': [2.8, 2.9],
        }


class FakePhotos:
    def read(self, _analysis_id, key):
        if key.endswith('/3.jpg'):
            raise FileNotFoundError('/secret/path/3.jpg')
        return object()


def client():
    return TestClient(create_app(runtime_loader=FakeRuntime, photo_reader_loader=FakePhotos))


def test_health_and_ready():
    with client() as api:
        assert api.get('/health').json() == {'status': 'alive'}
        assert api.get('/ready').json() == {'status': 'ready'}


def test_prediction_contract_with_three_photos_and_one_rejected():
    analysis_id = uuid4()
    keys = [f'analyses/{analysis_id}/{n}.jpg' for n in (1, 2, 3)]
    with client() as api:
        result = api.post('/v1/predict', json={'analysis_id': str(analysis_id), 'photo_keys': keys})
    assert result.status_code == 200
    body = result.json()
    assert body['analysis_id'] == str(analysis_id)
    assert body['n_fotos_usadas'] == 2
    assert body['fotos_usadas'] == keys[:2]
    assert body['fotos_rechazadas'] == [{'foto': keys[2], 'motivo': 'foto no encontrada'}]
    assert '/secret/path' not in str(body)
    assert body['bcs'] == 2.75
    assert body['bcs_continuo'] == 2.812
    assert body['rango'] == [2.5, 3.0]


def test_rejects_invalid_payload_and_duplicate_photos():
    analysis_id = str(uuid4())
    key = f'analyses/{analysis_id}/1.jpg'
    with client() as api:
        assert api.post('/v1/predict', json={'analysis_id': 'incorrecto', 'photo_keys': [key]}).status_code == 422
        assert api.post('/v1/predict', json={'analysis_id': analysis_id, 'photo_keys': []}).status_code == 400
        assert api.post('/v1/predict', json={'analysis_id': analysis_id, 'photo_keys': [key, key]}).status_code == 400


def test_no_valid_photo_returns_abstention():
    analysis_id = str(uuid4())
    key = f'analyses/{analysis_id}/3.jpg'
    with client() as api:
        body = api.post('/v1/predict', json={'analysis_id': analysis_id, 'photo_keys': [key]}).json()
    assert body['bcs'] is None
    assert body['n_fotos_usadas'] == 0
    assert body['error'] == 'ninguna foto válida'


def test_prediction_requires_service_token_when_configured(monkeypatch):
    monkeypatch.setenv('BCS_SERVICE_TOKEN', 'test-only-secret')
    analysis_id = str(uuid4())
    key = f'analyses/{analysis_id}/3.jpg'
    with client() as api:
        payload = {'analysis_id': analysis_id, 'photo_keys': [key]}
        assert api.post('/v1/predict', json=payload).status_code == 401
        assert api.post('/v1/predict', json=payload,
                        headers={'X-BCS-Service-Token': 'wrong'}).status_code == 401
        assert api.post('/v1/predict', json=payload,
                        headers={'X-BCS-Service-Token': 'test-only-secret'}).status_code == 200
