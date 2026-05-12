import os
import tempfile
import streamlit as st
from PIL import Image

from ocr_engine import OCREngine
from extractor import (
    extract_batch,
    merge_ocr_text,
    build_excel_text
)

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

def show_candidates(title, candidates):
    st.markdown(f"### {title}")

    if not candidates:
        st.error("未识别到")
        return

    for idx, c in enumerate(candidates, start=1):
        value = c.get("value", "")
        level = c.get("level", "低")
        score = c.get("score", 0)
        reason = c.get("reason", "")

        if level == "高":
            st.success(f"{idx}. {value}")
        elif level == "中":
            st.warning(f"{idx}. {value}")
        else:
            st.error(f"{idx}. {value}")

        st.caption(f"可信度：{level} | OCR分数：{score:.2f} | 原因：{reason}")

st.title("🔧 返修设备信息识别助手")

st.write(
    "本工具用于从一批照片中识别：产品型号、SN码、快递单号，并生成可直接复制到 Excel 的表格文本。"
)

st.warning("注意：识别结果必须人工确认后再复制到钉钉 Excel。")

st.divider()

st.subheader("1. 上传本批次照片")

uploaded_files = st.file_uploader(
    "一次选择多张照片：快递面单、设备型号照片、SN照片都可以放在一起上传",
    type=["jpg", "jpeg", "png", "bmp"],
    accept_multiple_files=True
)

if uploaded_files:
    st.info(f"已上传 {len(uploaded_files)} 张照片")

    preview_cols = st.columns(4)

    for idx, uploaded_file in enumerate(uploaded_files):
        with preview_cols[idx % 4]:
            try:
                st.image(
                    Image.open(uploaded_file),
                    caption=uploaded_file.name,
                    use_container_width=True
                )
            except Exception:
                st.warning(f"{uploaded_file.name} 预览失败，但仍会尝试识别")

st.divider()

if st.button("开始识别", type="primary"):
    if not uploaded_files:
        st.error("请先上传本批次照片")
        st.stop()

    with st.spinner("正在加载 OCR 模型，第一次运行可能需要较长时间..."):
        ocr = load_ocr()

    all_ocr_items = []
    file_ocr_map = {}

    progress = st.progress(0)

    for idx, uploaded_file in enumerate(uploaded_files, start=1):
        with st.spinner(f"正在识别第 {idx}/{len(uploaded_files)} 张：{uploaded_file.name}"):
            image_path = save_uploaded_file(uploaded_file)
            items = ocr.recognize(image_path)

            all_ocr_items.extend(items)
            file_ocr_map[uploaded_file.name] = items

        progress.progress(idx / len(uploaded_files))

    result = extract_batch(all_ocr_items)

    model_candidates = result["models"]
    sn_candidates = result["sns"]
    tracking_candidates = result["tracking_numbers"]

    default_model = model_candidates[0]["value"] if model_candidates else ""
    default_tracking_no = tracking_candidates[0]["value"] if tracking_candidates else ""
    default_sn_list = [item["value"] for item in sn_candidates]

    st.subheader("2. 识别候选结果")

    c1, c2, c3 = st.columns(3)

    with c1:
        show_candidates("产品型号候选", model_candidates)

    with c2:
        show_candidates("SN / 序列号候选", sn_candidates)

    with c3:
        show_candidates("快递单号候选", tracking_candidates)

    st.divider()

    st.subheader("3. 人工确认后生成表格")

    st.caption("如果识别结果不准确，可以在下面手动修改。")

    confirm_col1, confirm_col2 = st.columns(2)

    with confirm_col1:
        model = st.text_input(
            "产品型号",
            value=default_model,
            help="如果本批次有多个型号，第一版默认填这个型号，复制到 Excel 后可手动修改个别行。"
        )

    with confirm_col2:
        tracking_no = st.text_input(
            "快递单号",
            value=default_tracking_no,
            help="如果识别到多个快递单号，请确认本批次实际使用哪个。"
        )

    sn_text = st.text_area(
        "SN / 序列号，一行一个",
        value="\n".join(default_sn_list),
        height=180,
        help="一行代表一台设备。可以手动新增、删除或修改。"
    )

    sn_list = []

    for line in sn_text.splitlines():
        line = line.strip()
        if line:
            sn_list.append(line)

    excel_text = build_excel_text(
        model=model.strip(),
        tracking_no=tracking_no.strip(),
        sn_list=sn_list
    )

    st.subheader("4. Excel 可复制表格")

    st.info("复制下面文本，直接粘贴到 Excel，会自动按列分开。")

    st.text_area(
        "复制这里的全部内容",
        value=excel_text,
        height=300
    )

    st.divider()

    st.subheader("5. 原始 OCR 结果，方便排查")

    with st.expander("查看全部 OCR 文字"):
        st.text(merge_ocr_text(all_ocr_items))

    with st.expander("按照片查看 OCR 文字"):
        for file_name, items in file_ocr_map.items():
            st.markdown(f"#### {file_name}")
            st.text(merge_ocr_text(items))

    st.divider()

    st.subheader("6. 人工核对建议")

    need_check = []

    if not model_candidates:
        need_check.append("产品型号")

    if not sn_candidates:
        need_check.append("SN码")

    if not tracking_candidates:
        need_check.append("快递单号")

    if len(model_candidates) > 1:
        st.warning("识别到多个产品型号，请确认每个 SN 对应的型号。")

    if len(tracking_candidates) > 1:
        st.warning("识别到多个快递单号，请确认本批次实际使用哪个快递单号。")

    if need_check:
        st.warning("建议重点核对：" + "、".join(need_check))
    else:
        st.success("核心字段均已识别到，但仍建议人工快速确认。")