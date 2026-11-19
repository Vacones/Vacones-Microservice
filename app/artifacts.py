"""Comprueba la integridad de los artefactos entrenados antes de cargarlos."""

from hashlib import sha256
from pathlib import Path
import re

MANIFEST = Path(__file__).resolve().parents[1] / 'manifest' / 'HUELLAS.txt'


def verify_artifacts(model_dir: Path, manifest: Path = MANIFEST) -> list[Path]:
    root = Path(model_dir).resolve(strict=True)
    verified = []
    for line in Path(manifest).read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():
            continue
        expected, relative = line.split(maxsplit=1)
        if not re.fullmatch(r'[0-9a-fA-F]{64}', expected):
            raise ValueError(f'Huella SHA-256 inválida en {manifest}')
        parts = Path(relative.replace('\\', '/'))
        if parts.is_absolute() or '..' in parts.parts:
            raise ValueError(f'Ruta de artefacto inválida: {relative}')
        path = (root / parts).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f'Artefacto fuera del directorio del modelo: {relative}')
        digest = sha256()
        with path.open('rb') as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b''):
                digest.update(chunk)
        if digest.hexdigest().lower() != expected.lower():
            raise ValueError(f'Huella SHA-256 distinta: {relative}')
        verified.append(path)
    if not verified:
        raise ValueError('El manifiesto de artefactos está vacío')
    return verified


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Verificar los SHA-256 del modelo BCS')
    parser.add_argument('--model-dir', type=Path, required=True)
    args = parser.parse_args()
    print(f'Artefactos verificados: {len(verify_artifacts(args.model_dir))}')
