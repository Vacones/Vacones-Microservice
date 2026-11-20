"""Cliente S3 compatible, aislado de las credenciales IAM de Lambda."""

import os


def create_s3_client():
    import boto3
    from botocore.config import Config

    access_key = os.getenv('BCS_S3_ACCESS_KEY_ID')
    secret_key = os.getenv('BCS_S3_SECRET_ACCESS_KEY')
    if bool(access_key) != bool(secret_key):
        raise ValueError('Configura ambas credenciales BCS_S3_* o ninguna')
    settings = {
        'endpoint_url': os.getenv('S3_ENDPOINT') or None,
        'region_name': os.getenv('BCS_S3_REGION') or os.getenv('AWS_DEFAULT_REGION') or None,
        'config': Config(s3={'addressing_style': 'virtual'}),
    }
    if access_key:
        settings['aws_access_key_id'] = access_key
        settings['aws_secret_access_key'] = secret_key
    return boto3.client('s3', **settings)
