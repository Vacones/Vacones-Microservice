"""API HTTP del modelo BCS. El backend es su único cliente en producción."""

from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from uuid import UUID
import os
import secrets

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from PIL import UnidentifiedImageError

from .artifacts import verify_artifacts
from .photos import PhotoReader


class PredictRequest(BaseModel):
    analysis_id: UUID
    photo_keys: list[str]


def create_app(runtime_loader=None, photo_reader_loader=None):
    def initialize(application: FastAPI):
        if hasattr(application.state, 'runtime'):
            return
        if runtime_loader is None:
            model_dir = Path(os.getenv('MODEL_DIR', 'modelo')).resolve()
            model_prefix = os.getenv('MODEL_S3_PREFIX', '').strip()
            if model_prefix:
                from .model_storage import ensure_model_artifacts
                ensure_model_artifacts(model_dir, os.getenv('BCS_BUCKET', ''), model_prefix)
            else:
                verify_artifacts(model_dir)
            from .inference import ModelRuntime
            runtime = ModelRuntime.load(model_dir)
        else:
            runtime = runtime_loader()
        if photo_reader_loader is None:
            reader = PhotoReader(
                source=os.getenv('PHOTO_SOURCE', 'local'),
                photo_dir=os.getenv('PHOTO_DIR', 'fotos_locales'),
                bucket=os.getenv('BCS_BUCKET', ''),
            )
        else:
            reader = photo_reader_loader()
        application.state.runtime = runtime
        application.state.photo_reader = reader
        application.state.inference_lock = Lock()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        initialize(application)
        yield
        del application.state.runtime
        del application.state.photo_reader
        del application.state.inference_lock

    application = FastAPI(title='Vacones BCS', version='1', lifespan=lifespan)

    @application.get('/health')
    def health():
        return {'status': 'alive'}

    @application.get('/ready')
    def ready():
        if not hasattr(application.state, 'runtime'):
            raise HTTPException(503, 'Modelo no cargado')
        return {'status': 'ready'}

    @application.post('/v1/predict')
    def predict(request: PredictRequest, service_token: str | None = Header(default=None, alias='X-BCS-Service-Token')):
        required_token = os.getenv('BCS_SERVICE_TOKEN')
        if required_token and not secrets.compare_digest(service_token or '', required_token):
            raise HTTPException(401, 'No autorizado')
        if not 1 <= len(request.photo_keys) <= 5:
            raise HTTPException(400, 'Se requieren entre 1 y 5 fotos')
        if len(set(request.photo_keys)) != len(request.photo_keys):
            raise HTTPException(400, 'Hay fotos repetidas')

        used, rejected, crops = [], [], []
        with application.state.inference_lock:
            for key in request.photo_keys:
                try:
                    image = application.state.photo_reader.read(request.analysis_id, key)
                    crops.append(application.state.runtime.detect_and_crop(image))
                    used.append(key)
                except (FileNotFoundError, IsADirectoryError):
                    rejected.append({'foto': key, 'motivo': 'foto no encontrada'})
                except UnidentifiedImageError:
                    rejected.append({'foto': key, 'motivo': 'foto inválida'})
                except ValueError as exc:
                    rejected.append({'foto': key, 'motivo': str(exc)[:160]})
                except Exception:
                    rejected.append({'foto': key, 'motivo': 'no se pudo procesar la foto'})

            result = {
                'analysis_id': str(request.analysis_id),
                'n_fotos_usadas': len(used),
                'fotos_usadas': used,
                'fotos_rechazadas': rejected,
            }
            if not crops:
                result.update({
                    'bcs': None, 'bcs_continuo': None, 'rango': None,
                    'alerta_flaca': None, 'error': 'ninguna foto válida',
                })
                return result
            result.update(application.state.runtime.predict_crops(crops))
            return result

    application.state.initialize_runtime = lambda: initialize(application)
    return application


app = create_app()
