import boto3
import pytest

from app.s3_client import create_s3_client


def test_explicit_bucket_credentials_do_not_use_lambda_role(monkeypatch):
    captured = {}
    monkeypatch.setattr(boto3, 'client', lambda name, **kwargs: captured.update(name=name, **kwargs))
    monkeypatch.setenv('AWS_ACCESS_KEY_ID', 'lambda-role-key')
    monkeypatch.setenv('AWS_SECRET_ACCESS_KEY', 'lambda-role-secret')
    monkeypatch.setenv('AWS_DEFAULT_REGION', 'us-east-1')
    monkeypatch.setenv('BCS_S3_ACCESS_KEY_ID', 'railway-key')
    monkeypatch.setenv('BCS_S3_SECRET_ACCESS_KEY', 'railway-secret')
    monkeypatch.setenv('BCS_S3_REGION', 'auto')
    monkeypatch.setenv('S3_ENDPOINT', 'https://bucket.example.test')
    create_s3_client()
    assert captured['name'] == 's3'
    assert captured['aws_access_key_id'] == 'railway-key'
    assert captured['aws_secret_access_key'] == 'railway-secret'
    assert captured['region_name'] == 'auto'


def test_rejects_half_configured_bucket_credentials(monkeypatch):
    monkeypatch.setenv('BCS_S3_ACCESS_KEY_ID', 'key')
    monkeypatch.delenv('BCS_S3_SECRET_ACCESS_KEY', raising=False)
    with pytest.raises(ValueError, match='ambas credenciales'):
        create_s3_client()
