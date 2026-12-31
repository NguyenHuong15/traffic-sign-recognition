from PIL import Image

from ai.inference import RefinedDetector
from ai.photo_signs import CATALOG_ART, match_illustration
from ai.refiner import combine
from app import Detection, YoloDetector, load_image


def test_catalog_illustrations_are_distinguishable():
    paths = [p for p in CATALOG_ART.iterdir() if p.suffix in {".webp", ".png", ".jpeg"}]
    assert len(paths) >= 48
    for path in paths:
        with load_image(path) as image:
            assert match_illustration(image) == (path.stem, 1.)
    with Image.new("RGB", (120, 100), "white") as image:
        assert match_illustration(image) is None


def test_refiner_recovers_weak_agreement_and_keeps_untrained_classes(monkeypatch):
    from ai import refiner
    params = dict(power=.5, minimum=.45, discount=.9)
    assert combine("P.111", .3, None, **params) == ("P.111", .3)
    detector = RefinedDetector.__new__(RefinedDetector)
    detector.settings = params
    raw = [Detection("P.102", "A", .12, (0, 0, 32, 32)),
           Detection("P.111", "B", .3, (32, 32, 64, 64)),
           Detection("P.130", "C", .26, (32, 0, 64, 32))]
    monkeypatch.setattr(YoloDetector, "detect", lambda *a, **kw: raw)
    monkeypatch.setattr(refiner, "classify", lambda *a: ("P.102", .95))
    with Image.new("RGB", (64, 64)) as image:
        assert [d.code for d in detector.detect(image, .25)] == ["P.102", "P.111"]
        assert detector.detect(image, .50) == []
