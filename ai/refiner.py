"""Score a YOLO sign crop using the lightweight VNTS classifier."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

WEIGHTS = Path(__file__).with_name("weights") / "vnts-crops.npz"
CELLS = ((np.arange(32)[:, None] // 8 * 4 + np.arange(32) // 8) * 9).ravel()


def features(image, box):
    with image.crop(box) as patch:
        rgb = cv2.resize(np.asarray(patch), (32, 32)).astype(np.float32)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1)
    magnitude, angle = cv2.cartToPolar(gx, gy, angleInDegrees=True)
    orientation = angle.ravel() / 20
    bins = orientation.astype(np.int32)
    fraction = orientation - bins
    # Interpolate gradient directions into nine unsigned bins for each cell.
    hist = sum(np.bincount(CELLS + (bins + i) % 9, magnitude.ravel() * w, minlength=144)
               for i, w in enumerate((1 - fraction, fraction))).reshape(16, 9)
    hist /= np.linalg.norm(hist, axis=1, keepdims=True) + 1e-6
    color = cv2.resize(rgb, (6, 6), interpolation=cv2.INTER_AREA)
    chroma = (color - color.mean(axis=2, keepdims=True)) / 90
    light = cv2.resize(gray, (8, 8), interpolation=cv2.INTER_AREA)
    light = (light - light.mean()) / (light.std() + 12)
    return np.concatenate((hist.ravel(), .5 * chroma.ravel(), .35 * light.ravel())).astype(np.float32)


@lru_cache(maxsize=1)
def load_weights():
    with np.load(WEIGHTS, allow_pickle=False) as model:
        return tuple(model["codes"].tolist()), model["coef"], model["bias"]


def classify(image, box):
    codes, coef, bias = load_weights()
    logits = coef @ features(image, box) + bias
    probability = np.exp(logits - logits.max())
    probability /= probability.sum()
    index = probability.argmax()
    return codes[index], float(probability[index])


def evidence(image, code, score, box):
    if score < .015 or min(box[2] - box[0], box[3] - box[1]) < 8 or code not in load_weights()[0]:
        return None
    return classify(image, box)


def combine(code, score, vote, *, power, minimum, discount):
    """Only support sufficiently convincing votes. Preserve unsupported classes."""
    if vote is None:
        return code, score
    other, confidence = vote
    if other != code:
        # A disagreement matters most for uncertain boxes. Never flip the label.
        return code, score * (1 - discount * (1 - score))
    if confidence >= minimum:
        return code, max(score, score ** power * confidence ** (1 - power))
    return code, score
