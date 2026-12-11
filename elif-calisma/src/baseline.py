"""Karşılaştırma için eski (omr.py) sabit eşikli baloncuk okuma skorları."""
import cv2
import numpy as np

import omr


def fixed_threshold_scores(rectified, centers):
    """omr.read_marks ile aynı ölçü: sabit gri eşik (160), 25x25 kutuda
    koyu piksel oranı. centers: (soru, şık, 2) tasarım koordinatları."""
    gray = cv2.cvtColor(rectified, cv2.COLOR_BGR2GRAY)
    binary = gray < omr.BINARY_THRESHOLD
    radius = omr.SAMPLE_RADIUS
    scores = np.zeros(centers.shape[:2], np.float32)

    for q, row in enumerate(centers):
        for i, (cx, cy) in enumerate(row):
            cx, cy = int(round(cx)), int(round(cy))
            box = binary[cy - radius:cy + radius + 1, cx - radius:cx + radius + 1]
            scores[q, i] = box.mean()

    return scores
