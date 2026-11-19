"""Carga una vez el pipeline YOLO → DINOv2 → Ridge."""

import json
import os
from pathlib import Path


class ModelRuntime:
    def __init__(self, detector, dino, ridge, config, common, original):
        self.detector = detector
        self.dino = dino
        self.ridge = ridge
        self.config = config
        self.common = common
        self.original = original

    @classmethod
    def load(cls, model_dir: Path):
        # Importaciones pesadas solo al arrancar el servicio real; CI prueba la API sin pesos.
        import joblib
        import torch
        from ultralytics import YOLO

        from codigo import bcs_comun as common
        from codigo import predecir as original

        root = Path(model_dir)
        torch.set_num_threads(int(os.getenv('TORCH_THREADS', '2')))
        config = json.loads((root / 'config.json').read_text(encoding='utf-8'))
        detector = YOLO(str(root / 'detector' / 'best.pt'))
        dino = common.cargar_dinov2(str(root / 'pesos' / 'dinov2_vits14.safetensors'))
        ridge = joblib.load(root / 'cabeza.joblib')
        return cls(detector, dino, ridge, config, common, original)

    def detect_and_crop(self, image):
        boxes = self.original.cajas_detector(self.detector, image)
        selected = self.common.elegir_grupa(boxes)
        if selected is None:
            raise ValueError('no se detectó la grupa dentro de la vaca')
        confidence, box = selected
        threshold = self.config['rechazo']['conf_min_grupa']
        if confidence < threshold:
            raise ValueError(f'confianza de grupa {confidence:.2f} < {threshold}')
        return self.common.recortar(image, box)

    def predict_crops(self, crops):
        import numpy as np

        features = self.common.features(self.dino, crops)
        per_photo = self.ridge.predict(features)
        cfg = self.config
        continuous = cfg['calibracion']['a'] * float(per_photo.mean()) + cfg['calibracion']['b']
        rounding = cfg['redondeo']
        step = rounding['paso']
        bcs = float(np.clip(np.round(continuous / step) * step,
                            rounding['min'], rounding['max']))
        return {
            'bcs': bcs,
            'bcs_continuo': round(continuous, 3),
            'rango': [bcs - 0.25, bcs + 0.25],
            'alerta_flaca': bool(continuous <= cfg['alerta_flaca']['umbral'] + 1e-9),
            'pred_por_foto_sin_calibrar': [round(float(x), 3) for x in per_photo],
        }
