from io import BytesIO
from uuid import uuid4

import pytest
from PIL import Image

from app.photos import PhotoReader


def jpeg_bytes():
    data = BytesIO()
    Image.new('RGB', (8, 8), 'brown').save(data, format='JPEG')
    return data.getvalue()


def test_local_reader_accepts_photo_of_matching_analysis(tmp_path):
    analysis_id = uuid4()
    key = f'analyses/{analysis_id}/1.jpg'
    photo = tmp_path / key
    photo.parent.mkdir(parents=True)
    photo.write_bytes(jpeg_bytes())
    image = PhotoReader(photo_dir=tmp_path).read(analysis_id, key)
    assert image.size == (8, 8) and image.mode == 'RGB'


def test_local_reader_rejects_other_analysis_and_traversal(tmp_path):
    analysis_id = uuid4()
    reader = PhotoReader(photo_dir=tmp_path)
    with pytest.raises(ValueError, match='fuera del análisis'):
        reader.read(analysis_id, f'analyses/{uuid4()}/1.jpg')
    with pytest.raises(ValueError, match='fuera del análisis'):
        reader.read(analysis_id, f'analyses/{analysis_id}/../2.jpg')


def test_s3_reader_uses_exact_bucket_and_key():
    analysis_id = uuid4()
    key = f'analyses/{analysis_id}/1.jpg'

    class FakeS3:
        def get_object(self, *, Bucket, Key):
            assert (Bucket, Key) == ('vacones-private', key)
            data = jpeg_bytes()
            return {'ContentLength': len(data), 'Body': BytesIO(data)}

    reader = PhotoReader(source='s3', bucket='vacones-private', s3_client=FakeS3())
    assert reader.read(analysis_id, key).size == (8, 8)
