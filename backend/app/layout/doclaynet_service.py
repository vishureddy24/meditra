import os
from pathlib import Path
from typing import Any

from app.config import get_settings


class LayoutParserDetector:
    def __init__(self) -> None:
        import layoutparser as lp
        settings = get_settings()
        config_path = Path(settings.doctlaynet_config_path)
        model_path = Path(settings.doctlaynet_weights_path)
        self.model = lp.Detectron2LayoutModel(
            config_path=str(config_path),
            model_path=str(model_path),
            extra_config=["MODEL.DEVICE", "cpu"],
        )

    def detect(self, image: Any) -> list[dict]:
        layout = self.model.detect(image)
        results = []
        for block in layout:
            label = block.type
            if label.lower() == "text":
                label = "Text"
            results.append(
                {
                    "page": getattr(block, "page_num", 1),
                    "label": label,
                    "bbox": [float(block.block.x_1), float(block.block.y_1), float(block.block.x_2), float(block.block.y_2)],
                    "confidence": float(block.score or 0.0),
                }
            )
        return results


_detector: LayoutParserDetector | None = None


def get_detector() -> LayoutParserDetector:
    global _detector
    if _detector is None:
        _detector = LayoutParserDetector()
    return _detector


def detect_layout_regions(image: Any) -> list[dict]:
    detector = get_detector()
    return detector.detect(image)
