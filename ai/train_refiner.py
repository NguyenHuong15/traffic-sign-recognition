"""Train a crop classifier on the fixed VNTS training split (no mirrored signs)."""
from collections import Counter
from time import perf_counter
import numpy as np
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from app import load_image
from .cache_proposals import ROOT, dataset
from .refiner import features, WEIGHTS


def samples():
    rng = np.random.default_rng(42)
    for part, path, truth, _ in dataset():
        if part != "train":
            continue
        with load_image(path) as image:
            for code, corners in truth:
                box = np.array(corners) * (*image.size, *image.size)
                extent = box[2:] - box[:2]
                yield code, features(image, tuple(box.round().astype(int)))
                for _ in range(3):
                    shift = np.tile(extent, 2) * rng.uniform(-.12, .12, size=4)
                    shifted = np.clip(box + shift, 0, (*image.size, *image.size))
                    yield code, features(image, tuple(shifted.round().astype(int)))


def main():
    start = perf_counter()
    ROOT.mkdir(parents=True, exist_ok=True)
    codes, x = zip(*samples())
    print(len(x), Counter(codes), flush=True)
    assert len(x) == 4458 * 4 and len(set(codes)) == 23
    with threadpool_limits(limits=2):
        classifier = LogisticRegression(C=2., max_iter=500, tol=1e-5).fit(np.asarray(x), codes)
    np.savez_compressed(WEIGHTS, codes=classifier.classes_, coef=classifier.coef_.astype('f'),
                        bias=classifier.intercept_.astype('f'))
    print(WEIGHTS, classifier.n_iter_, round(perf_counter() - start, 2), "s", flush=True)


if __name__ == "__main__":
    main()
