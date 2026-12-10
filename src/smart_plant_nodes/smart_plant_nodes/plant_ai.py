#!/usr/bin/env python3
"""
plant_ai —— 摄像头 → NPU(YOLOv5) → 物体检测
"""
import numpy as np
import cv2
import time
import json

from rknnlite.api import RKNNLite

MODEL_PATH = "/usr/bin/rknpu2_examples/rknn_yolov5_demo/model/RK3588/yolov5s-640-640.rknn"
LABELS_PATH = "/usr/bin/rknpu2_examples/rknn_yolov5_demo/model/coco_80_labels_list.txt"
CAMERA_INDEX = 21
IMG_SIZE = 640
CONF_THRESHOLD = 0.25
NMS_THRESHOLD = 0.45

ANCHORS = [
    [[10, 13], [16, 30], [33, 23]],
    [[30, 61], [62, 45], [59, 119]],
    [[116, 90], [156, 198], [373, 326]],
]
STRIDES = [8, 16, 32]


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


class YoloV5Detector:
    def __init__(self, model_path, labels_path):
        with open(labels_path, "r", encoding="utf-8") as f:
            self.labels = [line.strip() for line in f if line.strip()]

        self.rknn = RKNNLite()
        ret = self.rknn.load_rknn(model_path)
        if ret != 0:
            raise RuntimeError(f"load_rknn 失败: {ret}")
        ret = self.rknn.init_runtime(core_mask=RKNNLite.NPU_CORE_0)
        if ret != 0:
            raise RuntimeError(f"init_runtime 失败: {ret}")
        print(f"模型已加载, 标签数={len(self.labels)}")

    def preprocess(self, img):
        h, w = img.shape[:2]
        scale = min(IMG_SIZE / w, IMG_SIZE / h)
        new_w, new_h = int(round(w * scale)), int(round(h * scale))
        resized = cv2.resize(img, (new_w, new_h))
        canvas = np.full((IMG_SIZE, IMG_SIZE, 3), 114, dtype=np.uint8)
        pad_w = (IMG_SIZE - new_w) // 2
        pad_h = (IMG_SIZE - new_h) // 2
        canvas[pad_h:pad_h + new_h, pad_w:pad_w + new_w] = resized
        return canvas, scale, pad_w, pad_h

    def postprocess(self, outputs):
        all_boxes, all_scores, all_class_ids = [], [], []

        for i, out in enumerate(outputs):
            _, num_anchors, num_attrs, grid_h, grid_w = out.shape
            stride = STRIDES[i]
            anchors = ANCHORS[i]
            out = out[0]

            for a in range(num_anchors):
                cx_raw = out[a, 0]
                cy_raw = out[a, 1]
                w_raw = out[a, 2]
                h_raw = out[a, 3]
                obj_raw = out[a, 4]
                cls_raw = out[a, 5:]

                obj = sigmoid(obj_raw)
                cls = sigmoid(cls_raw)

                mask = obj > CONF_THRESHOLD
                if not mask.any():
                    continue

                ys, xs = np.nonzero(mask)
                for y, x in zip(ys, xs):
                    score = obj[y, x]
                    cls_scores = cls[:, y, x]
                    cls_id = int(np.argmax(cls_scores))
                    conf = score * cls_scores[cls_id]
                    if conf < CONF_THRESHOLD:
                        continue

                    cx = (sigmoid(cx_raw[y, x]) * 2 - 0.5 + x) * stride
                    cy = (sigmoid(cy_raw[y, x]) * 2 - 0.5 + y) * stride
                    bw = (sigmoid(w_raw[y, x]) * 2) ** 2 * anchors[a][0]
                    bh = (sigmoid(h_raw[y, x]) * 2) ** 2 * anchors[a][1]

                    all_boxes.append([cx - bw / 2, cy - bh / 2, bw, bh])
                    all_scores.append(float(conf))
                    all_class_ids.append(cls_id)

        if not all_boxes:
            return []

        indices = cv2.dnn.NMSBoxes(all_boxes, all_scores, CONF_THRESHOLD, NMS_THRESHOLD)
        results = []
        if len(indices) > 0:
            for idx in indices.flatten():
                x, y, w, h = all_boxes[idx]
                results.append({
                    "label": self.labels[all_class_ids[idx]] if all_class_ids[idx] < len(self.labels) else f"class_{all_class_ids[idx]}",
                    "score": round(all_scores[idx], 3),
                    "box": [int(x), int(y), int(w), int(h)],
                })
        return results

    def letterbox_to_orig(self, results, scale, pad_w, pad_h, orig_w, orig_h):
        for r in results:
            x, y, w, h = r["box"]
            x = int((x - pad_w) / scale)
            y = int((y - pad_h) / scale)
            w = int(w / scale)
            h = int(h / scale)
            x = max(0, min(x, orig_w - 1))
            y = max(0, min(y, orig_h - 1))
            w = max(1, min(w, orig_w - x))
            h = max(1, min(h, orig_h - y))
            r["box"] = [x, y, w, h]
        return results

    def detect(self, img):
        orig_h, orig_w = img.shape[:2]
        canvas, scale, pad_w, pad_h = self.preprocess(img)
        input_data = np.expand_dims(canvas, axis=0).astype(np.uint8)
        outputs = self.rknn.inference(inputs=[input_data])
        if outputs is None:
            return []
        results = self.postprocess(outputs)
        return self.letterbox_to_orig(results, scale, pad_w, pad_h, orig_w, orig_h)


if __name__ == "__main__":
    detector = YoloV5Detector(MODEL_PATH, LABELS_PATH)
    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    n = 0
    while True:
        ret, frame = cap.read()
        if not ret: continue
        n += 1
        if n % 5 == 0:
            t0 = time.time()
            dets = detector.detect(frame)
            print(json.dumps({"n": n, "ms": round((time.time()-t0)*1000,1),
                              "objs": [d["label"] for d in dets]}, ensure_ascii=False))
        if n % 50 == 0:
            break
    cap.release()
