from paddleocr import PaddleOCR

class OCREngine:
    def __init__(self):
        self.ocr = PaddleOCR(
            use_angle_cls=True,
            lang="ch",
            show_log=False
        )

    def recognize(self, image_path):
        """
        返回格式：
        [
            {
                "text": "SN:N24051376",
                "score": 0.96,
                "box": [...]
            }
        ]
        """
        result = self.ocr.ocr(image_path, cls=True)

        items = []

        if not result:
            return items

        for page in result:
            if not page:
                continue

            for line in page:
                box = line[0]
                text = line[1][0]
                score = float(line[1][1])

                items.append({
                    "text": text,
                    "score": score,
                    "box": box
                })

        return items