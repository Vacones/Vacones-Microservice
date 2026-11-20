# Vacones Microservice

Microservicio FastAPI para estimar el BCS de una vaca con YOLO, DINOv2 ViT-S/14 y una cabeza StandardScaler + Ridge. El backend Vacones selecciona la vaca, guarda tres JPEG y llama a `POST /v1/predict`. Este servicio no identifica vacas ni escribe en PostgreSQL.

## Archivos y límites

- `GET /health`: proceso vivo.
- `GET /ready`: pesos verificados y modelos cargados.
- `POST /v1/predict`: `{"analysis_id":"UUID","photo_keys":["analyses/UUID/1.jpg", ...]}`. Acepta entre 1 y 5 claves únicas; el backend envía 3.
- En local, las fotos se leen de `PHOTO_HOST_PATH` y los pesos de `MODEL_HOST_PATH`. Ambos directorios se montan **solo lectura**. En Railway, `PHOTO_SOURCE=s3` lee las fotos del bucket privado y `MODEL_S3_PREFIX` descarga los pesos a `MODEL_DIR` antes de cargar el modelo. Ni las fotos ni los pesos forman parte de Git o de la imagen.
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

## Railway: modelo desde bucket privado

Sube los cinco archivos que figuran en `manifest/HUELLAS.txt` al bucket privado `photos`, bajo `models/bcs-v1/`, conservando las subcarpetas `detector/` y `pesos/`. Comprueba primero las huellas locales con el comando de la sección 2. Los archivos no deben subirse a Git ni añadirse a la imagen Docker.

En las variables del servicio `bcs` configura `MODEL_DIR=/tmp/modelo`, `MODEL_S3_PREFIX=models/bcs-v1`, `BCS_BUCKET`, `S3_ENDPOINT`, `AWS_DEFAULT_REGION`, `AWS_ACCESS_KEY_ID` y `AWS_SECRET_ACCESS_KEY`. Las cinco últimas variables pueden ser referencias al bucket `photos`. Mantén `PHOTO_SOURCE=s3`, el healthcheck `/ready` y el servicio en la red privada. No se necesita un volumen para los pesos en esta modalidad.

Al arrancar, el servicio descarga los archivos faltantes o alterados, valida cada SHA-256 contra el manifiesto incluido en la imagen y solo entonces carga YOLO, DINOv2 y Ridge. Si falta un objeto o su contenido no coincide, el arranque falla y `/ready` no queda disponible. El contenedor de Railway usa almacenamiento temporal, así que descargará los pesos de nuevo cuando se reinicie o despierte; si más adelante se usa un volumen escribible, `MODEL_DIR` puede apuntar allí para conservar la caché.
