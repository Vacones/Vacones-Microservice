"""Adaptador de AWS Lambda Function URL; reutiliza el modelo en invocaciones cálidas."""

from mangum import Mangum
import os

from .main import app

_adapter = Mangum(app, lifespan='off')


def handler(event, context):
    if not os.getenv('BCS_SERVICE_TOKEN'):
        raise RuntimeError('BCS_SERVICE_TOKEN es obligatorio en AWS Lambda')
    if not hasattr(app.state, 'runtime'):
        app.state.initialize_runtime()
    return _adapter(event, context)
