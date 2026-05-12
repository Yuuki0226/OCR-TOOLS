import re

def normalize_text(text):
    """
    统一一些容易 OCR 错的符号
    """
    if not text:
        return ""

    text = text.strip()
    text = text.replace("：", ":")
    text = text.replace("Ｓ", "S")
    text = text.replace("Ｎ", "N")
    text = text.replace("－", "-")
    text = text.replace("—", "-")
    text = text.replace(" ", "")
    return text

def merge_ocr_text(ocr_items):
    return "\n".join([item["text"] for item in ocr_items])

def extract_sn(ocr_items):
    """
    SN 规则：
    SN:N24051376
    SN: N23060489-1
    N24051376
    """
    candidates = []

    for item in ocr_items:
        raw = item["text"]
        text = normalize_text(raw)
        score = item["score"]

        # 强规则：有 SN 前缀
        patterns = [
            r"SN[:：]?(N\d{8}(?:-\d+)?)",
            r"S/N[:：]?(N\d{8}(?:-\d+)?)",
            r"SerialNo[:：]?(N\d{8}(?:-\d+)?)",
        ]

        for p in patterns:
            m = re.search(p, text, re.IGNORECASE)
            if m:
                candidates.append({
                    "value": m.group(1),
                    "score": score,
                    "reason": "匹配到SN前缀",
                    "level": "高"
                })

        # 弱规则：只有 N + 8位数字
        m2 = re.search(r"\b(N\d{8}(?:-\d+)?)\b", text, re.IGNORECASE)
        if m2:
            candidates.append({
                "value": m2.group(1),
                "score": score,
                "reason": "匹配到SN格式，但未确认SN前缀",
                "level": "中"
            })

    return choose_best_candidate(candidates)

def extract_model(ocr_items):
    """
    产品型号初版规则：
    优先找 型号 / Model / 产品型号 附近的 Nxxx
    """
    candidates = []

    keywords = ["型号", "产品型号", "Model", "MODEL", "model"]

    for item in ocr_items:
        raw = item["text"]
        text = normalize_text(raw)
        score = item["score"]

        has_keyword = any(k in raw for k in keywords) or any(k in text for k in keywords)

        # 排除明显 SN 格式 N + 8位数字
        model_matches = re.findall(r"\b(N[A-Z0-9]{2,12}(?:-[A-Z0-9]+)?)\b", text, re.IGNORECASE)

        for value in model_matches:
            value = value.upper()

            if re.fullmatch(r"N\d{8}(?:-\d+)?", value):
                continue

            if has_keyword:
                candidates.append({
                    "value": value,
                    "score": score,
                    "reason": "型号关键词附近匹配",
                    "level": "高"
                })
            else:
                candidates.append({
                    "value": value,
                    "score": score,
                    "reason": "匹配到疑似型号",
                    "level": "中"
                })

    return choose_best_candidate(candidates)

def extract_tracking_no(ocr_items):
    """
    快递单号：
    顺丰：SF + 数字
    京东：JD + 字母数字
    DPK：DPK + 字母数字
    以及 10-20 位长数字
    """
    candidates = []

    express_keywords = [
        "运单号", "快递单号", "单号", "母单号",
        "SF", "JD", "DPK", "顺丰", "京东", "德邦"
    ]

    for item in ocr_items:
        raw = item["text"]
        text = normalize_text(raw).upper()
        score = item["score"]

        has_keyword = any(k.upper() in text for k in express_keywords)

        patterns = [
            r"\b(SF\d{8,18})\b",
            r"\b(JD[A-Z0-9]{8,20})\b",
            r"\b(DPK[A-Z0-9]{6,20})\b",
            r"\b(\d{10,20})\b"
        ]

        for p in patterns:
            matches = re.findall(p, text, re.IGNORECASE)

            for value in matches:
                value = value.upper()

                level = "高" if has_keyword else "中"
                reason = "快递关键词附近匹配" if has_keyword else "匹配到疑似快递单号"

                candidates.append({
                    "value": value,
                    "score": score,
                    "reason": reason,
                    "level": level
                })

    return choose_best_candidate(candidates)

def choose_best_candidate(candidates):
    if not candidates:
        return {
            "value": "",
            "level": "低",
            "score": 0,
            "reason": "未识别到"
        }

    # 去重
    unique = {}
    for c in candidates:
        value = c["value"]
        if value not in unique:
            unique[value] = c
        else:
            if c["score"] > unique[value]["score"]:
                unique[value] = c

    candidates = list(unique.values())

    # 高可信优先，再按 OCR 分数
    level_weight = {
        "高": 3,
        "中": 2,
        "低": 1
    }

    candidates.sort(
        key=lambda x: (level_weight.get(x["level"], 0), x["score"]),
        reverse=True
    )

    best = candidates[0]

    # 如果候选太多，降低提示可信度
    if len(candidates) > 1 and best["level"] == "高":
        best["reason"] += f"，但存在{len(candidates)}个候选，请人工核对"

    return best

def extract_all(nameplate_items, express_items):
    sn = extract_sn(nameplate_items)
    model = extract_model(nameplate_items)
    tracking_no = extract_tracking_no(express_items)

    return {
        "model": model,
        "sn": sn,
        "tracking_no": tracking_no
    }