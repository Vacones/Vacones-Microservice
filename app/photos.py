"""Lee fotos privadas del directorio compartido o de S3."""

from io import BytesIO
from pathlib import Path
from uuid import UUID
import os

from PIL import Image, ImageOps

MAX_BYTES = 15 * 1024 * 1024


class PhotoReader:
    def __init__(self, source='local', photo_dir='fotos_locales', bucket='', s3_client=None):
        if source not in {'local', 's3'}:
            raise ValueError('PHOTO_SOURCE debe ser local o s3')
        if source == 's3' and not bucket:
            raise ValueError('Falta BCS_BUCKET')
        self.source = source
        self.photo_dir = Path(photo_dir).resolve()
        self.bucket = bucket
        self.s3_client = s3_client
        if source == 's3' and s3_client is None:
            import boto3
            from botocore.config import Config
            self.s3_client = boto3.client(
                's3',
                endpoint_url=os.getenv('S3_ENDPOINT') or None,
                region_name=os.getenv('AWS_DEFAULT_REGION') or None,
                config=Config(s3={'addressing_style': 'virtual'}),
            )

    def read(self, analysis_id: UUID, key: str) -> Image.Image:
        prefix = f'analyses/{analysis_id}/'
        if not key.startswith(prefix) or '..' in Path(key).parts:
            raise ValueError('clave de foto fuera del análisis')
        if self.source == 'local':
            path = (self.photo_dir / key).resolve()
            if not path.is_relative_to(self.photo_dir):
                raise ValueError('ruta fuera del directorio de fotos')
            if path.stat().st_size > MAX_BYTES:
                raise ValueError('foto demasiado grande')
            data = path.read_bytes()
        else:
            response = self.s3_client.get_object(Bucket=self.bucket, Key=key)
            if response['ContentLength'] > MAX_BYTES:
                raise ValueError('foto demasiado grande')
            data = response['Body'].read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError('foto demasiado grande')
        with Image.open(BytesIO(data)) as raw:
            return ImageOps.exif_transpose(raw).convert('RGB')
