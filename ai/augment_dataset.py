"""Training-only transforms. Validation and test use the original frames."""

AUGMENTATION = {
    "baseline": {"mosaic": .35},
    "tuned": {"mosaic": .20, "hsv_v": .32},
}


def training_augmentation(profile):
    return {"fliplr": 0., "flipud": 0., "close_mosaic": 0, **AUGMENTATION[profile]}
