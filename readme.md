# 返修设备信息识别助手

本项目用于从设备铭牌照片和快递面单照片中识别：

- 产品型号
- SN码
- 快递单号

## 技术栈

- Python
- Streamlit
- PaddleOCR
- OpenCV

## 使用方式

```bash
py -3.10 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
