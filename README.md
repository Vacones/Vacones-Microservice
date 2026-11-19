# Vacones Microservice

Microservicio FastAPI para estimar el BCS de una vaca con YOLO, DINOv2 ViT-S/14 y una cabeza StandardScaler + Ridge. El backend Vacones selecciona la vaca, guarda tres JPEG y llama a `POST /v1/predict`. Este servicio no identifica vacas ni escribe en PostgreSQL.

## Archivos y límites

- `GET /health`: proceso vivo.
- `GET /ready`: pesos verificados y modelos cargados.
- `POST /v1/predict`: `{"analysis_id":"UUID","photo_keys":["analyses/UUID/1.jpg", ...]}`. Acepta entre 1 y 5 claves únicas; el backend envía 3.
- Las fotos se leen de `PHOTO_HOST_PATH`; los pesos de `MODEL_HOST_PATH`. Ambos directorios se montan **solo lectura**. Ni las fotos ni los pesos forman parte de Git o de la imagen.
- `manifest/HUELLAS.txt` registra los SHA-256 de los cinco artefactos finales. El servicio falla al arrancar si falta alguno o cambia su contenido.

## 1. Preparar Docker Desktop y rutas locales

Abre Docker Desktop y espera a que responda:

```bash
docker info >/dev/null && echo 'Docker listo'
```

Entra en el proyecto, copia el ejemplo y abre `.env` con tu editor:

```bash
cd "$HOME/Proyectos/Vacones/microservice"
cp .env.example .env
open -e .env
```

Sustituye `MODEL_HOST_PATH` y `PHOTO_HOST_PATH` por rutas **absolutas**. En esta Mac son, respectivamente, las subcarpetas `modelo` y `fotos_locales` de `~/Proyectos/Modelos_BCS/modelos/Modelo final DINOv2 ridge BCS`. Conserva las comillas si hay espacios. `PHOTO_SOURCE=local` usa el mismo directorio en el que escribe el backend. No subas `.env`.

## 2. Verificar el modelo y construir

La aplicación verificará las huellas al arrancar. Puedes comprobarlas antes con:

```bash
python3 -m app.artifacts --model-dir "$HOME/Proyectos/Modelos_BCS/modelos/Modelo final DINOv2 ridge BCS/modelo"
docker compose config --quiet
docker compose build
```

La primera construcción instala PyTorch CPU y puede tardar varios minutos. El Dockerfile no copia la carpeta `modelo`.

## 3. Encender y probar

```bash
docker compose up -d
docker compose ps
curl -fsS http://127.0.0.1:8000/health
curl -fsS http://127.0.0.1:8000/ready
```

Para probar una carpeta `analyses/UUID` que tenga `1.jpg`, `2.jpg` y `3.jpg`, pega el UUID real:

```bash
BCS_TEST_ID='PEGA_AQUI_EL_UUID_DE_LA_CARPETA'
curl -sS -X POST 'http://127.0.0.1:8000/v1/predict' \
  -H 'Content-Type: application/json' \
  -d "{\"analysis_id\":\"$BCS_TEST_ID\",\"photo_keys\":[\"analyses/$BCS_TEST_ID/1.jpg\",\"analyses/$BCS_TEST_ID/2.jpg\",\"analyses/$BCS_TEST_ID/3.jpg\"]}"
```

`bcs` es el BCS redondeado; `bcs_continuo` conserva el valor calibrado; `fotos_rechazadas` explica fotos descartadas. Si ninguna sirve, `bcs` es `null`.

El backend local ya usa `BCS_SERVICE_URL=http://127.0.0.1:8000`. Si ambos servicios están en Docker Compose, sustituye el host por el nombre del servicio en su red interna.

## 4. Pruebas sin descargar pesos

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python -m pytest -q
```

CI ejecuta estas pruebas con un predictor simulado, valida Compose y comprueba que Git no rastree pesos, fotos o secretos. La prueba real con el modelo requiere Docker Desktop y los cinco artefactos locales.

Para detener el servicio:

```bash
docker compose down
```

## Despliegue posterior

El lector de fotos también admite `PHOTO_SOURCE=s3` y `BCS_BUCKET`, usando las credenciales de IAM del contenedor. Para alojarlo en la nube habrá que suministrar los mismos artefactos desde almacenamiento privado, comprobar sus SHA-256, mantener el servicio en red privada y cambiar `BCS_SERVICE_URL` del backend. Este repositorio todavía no crea esos recursos.
