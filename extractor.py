import re
from datetime import datetime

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

def choose_best_candidate(candidates):
    if not candidates:
        return {
            "value": "",
            "level": "低",
            "score": 0,
            "reason": "未识别到"
        }

    unique = {}
    for c in candidates:
        value = c["value"]
        if value not in unique:
            unique[value] = c
        else:
            if c["score"] > unique[value]["score"]:
                unique[value] = c

    candidates = list(unique.values())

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

    if len(candidates) > 1 and best["level"] == "高":
        best["reason"] += f"，但存在{len(candidates)}个候选，请人工核对"

    return best

def dedupe_candidates(candidates):
    """
    候选去重，保留每个值最高分的一条
    """
    unique = {}

    for c in candidates:
        value = c["value"]
        if value not in unique:
            unique[value] = c
        else:
            if c["score"] > unique[value]["score"]:
                unique[value] = c

    result = list(unique.values())

    level_weight = {
        "高": 3,
        "中": 2,
        "低": 1
    }

    result.sort(
        key=lambda x: (level_weight.get(x["level"], 0), x["score"]),
        reverse=True
    )

    return result

def extract_sn_candidates(ocr_items):
    """
    提取所有 SN 候选：
    SN:N24051376
    SN: N23060489-1
    S/N:N24051376
    N24051376
    """
    candidates = []

    for item in ocr_items:
        raw = item["text"]
        text = normalize_text(raw)
        score = item["score"]

        patterns = [
            r"SN[:：]?(N\d{8}(?:-\d+)?)",
            r"S/N[:：]?(N\d{8}(?:-\d+)?)",
            r"SerialNo[:：]?(N\d{8}(?:-\d+)?)",
            r"SERIALNO[:：]?(N\d{8}(?:-\d+)?)",
        ]

        for p in patterns:
            m = re.search(p, text, re.IGNORECASE)
            if m:
                candidates.append({
                    "value": m.group(1).upper(),
                    "score": score,
                    "reason": "匹配到SN前缀",
                    "level": "高"
                })

        # 弱规则：只有 N + 8位数字
        m2 = re.search(r"\b(N\d{8}(?:-\d+)?)\b", text, re.IGNORECASE)
        if m2:
            candidates.append({
                "value": m2.group(1).upper(),
                "score": score,
                "reason": "匹配到SN格式，但未确认SN前缀",
                "level": "中"
            })

    return dedupe_candidates(candidates)

def extract_model_candidates(ocr_items):
    """
    提取所有产品型号候选。

    兼容：
    IT-M3900C
    IT-M3800
    N83524
    Nxxx
    Model: xxx
    产品型号: xxx
    """
    candidates = []

    keywords = ["型号", "产品型号", "Model", "MODEL", "model"]

    for item in ocr_items:
        raw = item["text"]
        text = normalize_text(raw)
        score = item["score"]

        has_keyword = any(k in raw for k in keywords) or any(k in text for k in keywords)

        # 常见 IT 型号
        patterns = [
            r"\b(IT[-_]?[A-Z0-9]{3,15}(?:[-_][A-Z0-9]+)?)\b",
            r"\b(N[A-Z0-9]{2,12}(?:-[A-Z0-9]+)?)\b",
        ]

        for p in patterns:
            matches = re.findall(p, text, re.IGNORECASE)

            for value in matches:
                value = value.upper().replace("_", "-")

                # 排除 SN
                if re.fullmatch(r"N\d{8}(?:-\d+)?", value):
                    continue

                # 排除纯快递单号
                if re.fullmatch(r"\d{10,20}", value):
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

    return dedupe_candidates(candidates)

def extract_tracking_candidates(ocr_items):
    """
    提取所有快递单号候选：
    顺丰：SF + 数字
    京东：JD + 字母数字
    DPK：DPK + 字母数字
    以及 10-20 位长数字
    """
    candidates = []

    express_keywords = [
        "运单号", "快递单号", "单号", "母单号",
        "SF", "JD", "DPK", "顺丰", "京东", "德邦",
        "中通", "圆通", "申通", "韵达", "极兔"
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

    return dedupe_candidates(candidates)

def extract_batch(all_ocr_items):
    """
    批量提取：
    - 所有产品型号候选
    - 所有SN候选
    - 所有快递单号候选
    """
    model_candidates = extract_model_candidates(all_ocr_items)
    sn_candidates = extract_sn_candidates(all_ocr_items)
    tracking_candidates = extract_tracking_candidates(all_ocr_items)

    return {
        "models": model_candidates,
        "sns": sn_candidates,
        "tracking_numbers": tracking_candidates,
        "model": choose_best_candidate(model_candidates),
        "sn": choose_best_candidate(sn_candidates),
        "tracking_no": choose_best_candidate(tracking_candidates),
    }

def get_today_cn():
    now = datetime.now()
    return f"{now.year}年{now.month}月{now.day}日"

def get_current_month_number():
    return str(datetime.now().month)

def build_excel_text(model, tracking_no, sn_list):
    """
    生成可直接复制到 Excel 的 TSV 文本。
    一行 = 一台设备。
    """
    columns = [
        "日期",
        "月份",
        "产品型号",
        "型号分类",
        "序列号",
        "数量",
        "快递单号",
        "快递费",
        "出厂日期",
        "是否过保",
        "是否三个月以内",
        "是否走售后追溯",
        "有无配件",
        "产品去向",
        "维修完成情况",
        "处理完成时间",
        "是否及时完成",
        "对接人",
        "客户名称",
        "故障现象",
        "金蝶退货单号",
        "设备位置",
        "发货地址",
        "问题类别",
        "故障原因",
        "改善措施",
        "验证闭环",
    ]

    today = get_today_cn()
    month = get_current_month_number()

    rows = []
    rows.append("\t".join(columns))

    if not sn_list:
        sn_list = [""]

    for sn in sn_list:
        row = [
            today,
            month,
            model,
            "",
            sn,
            "1",
            tracking_no,
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
        ]

        rows.append("\t".join(row))

    return "\n".join(rows)

# 兼容你旧版 app.py 里的函数名，避免其他地方报错
def extract_sn(ocr_items):
    return choose_best_candidate(extract_sn_candidates(ocr_items))

def extract_model(ocr_items):
    return choose_best_candidate(extract_model_candidates(ocr_items))

def extract_tracking_no(ocr_items):
    return choose_best_candidate(extract_tracking_candidates(ocr_items))

def extract_all(nameplate_items, express_items):
    sn = extract_sn(nameplate_items)
    model = extract_model(nameplate_items)
    tracking_no = extract_tracking_no(express_items)

    return {
        "model": model,
        "sn": sn,
        "tracking_no": tracking_no
    }