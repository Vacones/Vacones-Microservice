"""Obtiene artefactos privados desde S3 antes de iniciar la inferencia."""

from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
import os

from .artifacts import MANIFEST, manifest_entries, verify_artifacts


def ensure_model_artifacts(model_dir: Path, bucket: str, prefix: str,
                           manifest: Path = MANIFEST, s3_client=None) -> list[Path]:
    """Descarga solo archivos faltantes o alterados y verifica las cinco huellas."""
    if not bucket or not prefix or prefix.startswith('/') or '..' in Path(prefix).parts:
        raise ValueError('Configura BCS_BUCKET y MODEL_S3_PREFIX válidos')
    root = Path(model_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    entries = manifest_entries(manifest)
    if s3_client is None:
        import boto3
        from botocore.config import Config
        s3_client = boto3.client(
            's3', endpoint_url=os.getenv('S3_ENDPOINT') or None,
            region_name=os.getenv('AWS_DEFAULT_REGION') or None,
            config=Config(s3={'addressing_style': 'virtual'}),
        )

    for expected, relative in entries:
        path = (root / relative).resolve()
        if not path.is_relative_to(root):
            raise ValueError(f'Artefacto fuera del directorio del modelo: {relative}')
        if path.is_file() and _digest(path) == expected:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        key = f"{prefix.rstrip('/')}/{relative.as_posix()}"
        response = s3_client.get_object(Bucket=bucket, Key=key)
        temporary = None
        try:
            with NamedTemporaryFile(dir=path.parent, prefix='.download-', delete=False) as output:
                temporary = Path(output.name)
                digest = sha256()
                while chunk := response['Body'].read(1024 * 1024):
                    output.write(chunk)
                    digest.update(chunk)
            if digest.hexdigest() != expected:
                raise ValueError(f'Huella SHA-256 distinta: {relative}')
            os.replace(temporary, path)
        finally:
            response['Body'].close()
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    return verify_artifacts(root, manifest)


def _digest(path: Path) -> str:
    digest = sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()
