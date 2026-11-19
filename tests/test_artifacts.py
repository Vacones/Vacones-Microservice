from hashlib import sha256

import pytest

from app.artifacts import verify_artifacts


def test_verify_artifacts_accepts_bom_and_windows_paths(tmp_path):
    model = tmp_path / 'modelo'
    (model / 'detector').mkdir(parents=True)
    (model / 'detector' / 'best.pt').write_bytes(b'modelo')
    manifest = tmp_path / 'HUELLAS.txt'
    manifest.write_text('\ufeff' + sha256(b'modelo').hexdigest() + '  detector\\best.pt\n')
    assert verify_artifacts(model, manifest) == [(model / 'detector' / 'best.pt').resolve()]


def test_verify_artifacts_rejects_changed_or_missing_file(tmp_path):
    model = tmp_path / 'modelo'
    model.mkdir()
    manifest = tmp_path / 'HUELLAS.txt'
    manifest.write_text(sha256(b'correcto').hexdigest() + '  cabeza.joblib\n')
    with pytest.raises(FileNotFoundError):
        verify_artifacts(model, manifest)
    (model / 'cabeza.joblib').write_bytes(b'alterado')
    with pytest.raises(ValueError, match='Huella SHA-256 distinta'):
        verify_artifacts(model, manifest)


def test_verify_artifacts_rejects_path_traversal(tmp_path):
    model = tmp_path / 'modelo'
    model.mkdir()
    manifest = tmp_path / 'HUELLAS.txt'
    manifest.write_text('0' * 64 + '  ../fuera.pt\n')
    with pytest.raises(ValueError, match='Ruta de artefacto inválida'):
        verify_artifacts(model, manifest)
