from hashlib import sha256
from io import BytesIO

import pytest

from app.model_storage import ensure_model_artifacts


class FakeS3:
    def __init__(self, objects):
        self.objects = objects
        self.keys = []

    def get_object(self, Bucket, Key):
        self.keys.append((Bucket, Key))
        return {'Body': BytesIO(self.objects[Key])}


def test_download_verifies_and_reuses_model(tmp_path):
    model = tmp_path / 'modelo'
    manifest = tmp_path / 'HUELLAS.txt'
    manifest.write_text(sha256(b'pesos').hexdigest() + '  detector\\best.pt\n')
    client = FakeS3({'models/bcs-v1/detector/best.pt': b'pesos'})

    assert len(ensure_model_artifacts(model, 'photos', 'models/bcs-v1', manifest, client)) == 1
    assert (model / 'detector' / 'best.pt').read_bytes() == b'pesos'
    ensure_model_artifacts(model, 'photos', 'models/bcs-v1', manifest, client)
    assert client.keys == [('photos', 'models/bcs-v1/detector/best.pt')]


def test_rejects_wrong_download_and_does_not_install_it(tmp_path):
    manifest = tmp_path / 'HUELLAS.txt'
    manifest.write_text(sha256(b'correcto').hexdigest() + '  cabeza.joblib\n')
    model = tmp_path / 'modelo'
    client = FakeS3({'models/bcs-v1/cabeza.joblib': b'alterado'})

    with pytest.raises(ValueError, match='Huella SHA-256 distinta'):
        ensure_model_artifacts(model, 'photos', 'models/bcs-v1', manifest, client)
    assert not (model / 'cabeza.joblib').exists()
    assert not list(model.glob('.download-*'))
