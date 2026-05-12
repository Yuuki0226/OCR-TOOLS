from paddleocr import PaddleOCR

class OCREngine:
    def __init__(self):
        """
        PaddleOCR 3.x 新版初始化方式
        """
        self.ocr = PaddleOCR(
            lang="ch",
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=True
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
        items = []

        try:
            # PaddleOCR 3.x 推荐使用 predict
            result = self.ocr.predict(image_path)
        except Exception as e:
            raise RuntimeError(f"OCR识别失败：{e}")

        if not result:
            return items

        for page_result in result:
            # PaddleOCR 3.x 结果通常是 dict-like 对象
            try:
                rec_texts = page_result.get("rec_texts", [])
                rec_scores = page_result.get("rec_scores", [])
                rec_polys = page_result.get("rec_polys", [])
            except AttributeError:
                continue

            for i, text in enumerate(rec_texts):
                score = float(rec_scores[i]) if i < len(rec_scores) else 0.0

                if i < len(rec_polys):
                    box = rec_polys[i].tolist() if hasattr(rec_polys[i], "tolist") else rec_polys[i]
                else:
                    box = []

                items.append({
                    "text": str(text),
                    "score": score,
                    "box": box
                })

        return items