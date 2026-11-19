from fastapi import FastAPI, HTTPException

app = FastAPI(title='Vacones BCS', version='1')


@app.get('/health')
def health():
    return {'status': 'alive'}


@app.get('/ready')
def ready():
    raise HTTPException(503, 'Modelo no cargado')
