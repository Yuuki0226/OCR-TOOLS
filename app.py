import os
import tempfile
import streamlit as st
from PIL import Image

from ocr_engine import OCREngine
from extractor import extract_all, merge_ocr_text

st.set_page_config(
    page_title="返修设备信息识别助手",
    page_icon="🔧",
    layout="wide"
)

@st.cache_resource
def load_ocr():
    return OCREngine()

def save_uploaded_file(uploaded_file):
    suffix = os.path.splitext(uploaded_file.name)[1]

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(uploaded_file.getbuffer())
        return tmp.name

def show_result_card(title, result):
    value = result.get("value", "")
    level = result.get("level", "低")
    score = result.get("score", 0)
    reason = result.get("reason", "")

    if level == "高":
        st.success(f"{title}：{value}")
    elif level == "中":
        st.warning(f"{title}：{value}")
    else:
        st.error(f"{title}：未识别到")

    st.caption(f"可信度：{level} | OCR分数：{score:.2f} | 原因：{reason}")

st.title("🔧 返修设备信息识别助手")
st.write("本工具用于从设备铭牌和快递面单中识别：产品型号、SN码、快递单号。")
st.warning("注意：识别结果必须人工确认后再复制到钉钉 Excel。")

col1, col2 = st.columns(2)

with col1:
    st.subheader("1. 上传设备铭牌照片")
    nameplate_file = st.file_uploader(
        "上传设备铭牌照片",
        type=["jpg", "jpeg", "png", "bmp"],
        key="nameplate"
    )

with col2:
    st.subheader("2. 上传快递面单照片")
    express_file = st.file_uploader(
        "上传快递面单照片",
        type=["jpg", "jpeg", "png", "bmp"],
        key="express"
    )

if nameplate_file:
    st.image(Image.open(nameplate_file), caption="设备铭牌照片", width=400)

if express_file:
    st.image(Image.open(express_file), caption="快递面单照片", width=400)

st.divider()

if st.button("开始识别", type="primary"):
    if not nameplate_file:
        st.error("请先上传设备铭牌照片")
        st.stop()

    if not express_file:
        st.error("请先上传快递面单照片")
        st.stop()

    with st.spinner("正在加载 OCR 模型，第一次运行可能需要较长时间..."):
        ocr = load_ocr()

    nameplate_path = save_uploaded_file(nameplate_file)
    express_path = save_uploaded_file(express_file)

    with st.spinner("正在识别设备铭牌..."):
        nameplate_items = ocr.recognize(nameplate_path)

    with st.spinner("正在识别快递面单..."):
        express_items = ocr.recognize(express_path)

    result = extract_all(nameplate_items, express_items)

    st.subheader("3. 识别结果")

    r1, r2, r3 = st.columns(3)

    with r1:
        show_result_card("产品型号", result["model"])

    with r2:
        show_result_card("SN码", result["sn"])

    with r3:
        show_result_card("快递单号", result["tracking_no"])

    model = result["model"]["value"]
    sn = result["sn"]["value"]
    tracking_no = result["tracking_no"]["value"]

    excel_line = f"{model}\t{sn}\t{tracking_no}"

    st.subheader("4. Excel 可复制行")
    st.code(excel_line, language="text")

    st.info("复制上面这一行，粘贴到 Excel 后会自动分成三列。")

    st.subheader("5. 原始 OCR 结果，方便排查")

    with st.expander("查看设备铭牌 OCR 文字"):
        st.text(merge_ocr_text(nameplate_items))

    with st.expander("查看快递面单 OCR 文字"):
        st.text(merge_ocr_text(express_items))

    st.subheader("6. 人工核对建议")

    need_check = []

    for field_name, field_result in [
        ("产品型号", result["model"]),
        ("SN码", result["sn"]),
        ("快递单号", result["tracking_no"])
    ]:
        if field_result["level"] != "高":
            need_check.append(field_name)

    if need_check:
        st.warning("建议重点核对：" + "、".join(need_check))
    else:
        st.success("三个字段均为高可信，但仍建议人工快速确认。")