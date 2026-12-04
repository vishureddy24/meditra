from typing import Any
from paddleocr import PaddleOCR

ocr_client: PaddleOCR | None = None


def get_ocr_client() -> PaddleOCR:
    global ocr_client
    if ocr_client is None:
        ocr_client = PaddleOCR(use_angle_cls=True, lang="en", rec=True)
    return ocr_client


async def ocr_image_regions(image: Any, regions: list[dict]) -> list[dict]:
    client = get_ocr_client()
    results: list[dict] = []
    for region in regions:
        x1, y1, x2, y2 = region["bbox"]
        region_image = image[int(y1) : int(y2), int(x1) : int(x2)]
        ocr_output = client.ocr(region_image, cls=True)
        for page in ocr_output:
            for line in page:
                text = line[1][0].strip()
                confidence = float(line[1][1])
                if text:
                    results.append(
                        {
                            "page": region.get("page", 1),
                            "region": region["label"],
                            "text": text,
                            "confidence": confidence,
                            "bbox": region["bbox"],
                        }
                    )
    return results


def build_ocr_text(ocr_regions: list[dict]) -> tuple[str, float]:
    raw_text = "\n".join(region["text"] for region in ocr_regions)
    confidence_values = [region["confidence"] for region in ocr_regions if region.get("confidence") is not None]
    average_confidence = float(sum(confidence_values) / len(confidence_values)) if confidence_values else 0.0
    return raw_text, average_confidence
