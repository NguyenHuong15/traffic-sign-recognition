"""Render the same detection overlay used by the desktop and API."""

from detector import draw_detections


def save_prediction(image, detections, output):
    with draw_detections(image, detections) as annotated:
        annotated.save(output)
