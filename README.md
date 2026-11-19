# Vacones Microservice

Servicio de predicción BCS. Este primer commit ofrece `GET /health` y deja la plantilla de PR en `main`. Los módulos de inferencia llegarán mediante PR a `develop`.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python -m pytest -q
```

Los pesos y las fotos se mantienen fuera de Git.
