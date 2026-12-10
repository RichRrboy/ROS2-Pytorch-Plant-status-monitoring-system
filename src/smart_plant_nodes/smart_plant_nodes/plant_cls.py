#!/usr/bin/env python3
"""植物状态分类器：封装 RKNNLite，供 plant_ai_node 调用"""
import json
import numpy as np
import cv2
from rknnlite.api import RKNNLite

DEFAULT_MODEL = "/home/elf/models/plant_cls.rknn"
DEFAULT_LABELS = "/home/elf/models/labels.json"


class PlantClassifier:
    def __init__(self, model_path=DEFAULT_MODEL, label_path=DEFAULT_LABELS):
        cfg = json.load(open(label_path))
        self.classes = cfg["classes"]
        self.img_size = int(cfg.get("img", 224))
        self.rknn = RKNNLite()
        if self.rknn.load_rknn(model_path) != 0:
            raise RuntimeError("load_rknn failed: " + model_path)
        if self.rknn.init_runtime(core_mask=RKNNLite.NPU_CORE_0) != 0:
            raise RuntimeError("init_runtime failed")

    def predict(self, frame_bgr, roi=None):
        """返回 (state, prob, probs_dict)"""
        img = frame_bgr
        if roi is not None:
            x, y, w, h = roi
            mx, my = int(w * 0.1), int(h * 0.1)
            x1, y1 = max(x - mx, 0), max(y - my, 0)
            x2 = min(x + w + mx, img.shape[1])
            y2 = min(y + h + my, img.shape[0])
            crop = img[y1:y2, x1:x2]
            if crop.size > 0:
                img = crop

        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        inp = cv2.resize(rgb, (self.img_size, self.img_size))
        inp = np.expand_dims(inp, 0)
        out = self.rknn.inference(inputs=[inp])
        if out is None:
            return "unknown", 0.0, {}

        logits = np.asarray(out[0][0], dtype=np.float32)
        e = np.exp(logits - logits.max())
        probs = e / e.sum()
        idx = int(np.argmax(probs))
        return (self.classes[idx], float(probs[idx]),
                {c: float(p) for c, p in zip(self.classes, probs)})

    def release(self):
        try:
            self.rknn.release()
        except Exception:
            pass
