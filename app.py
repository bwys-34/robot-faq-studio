"""机器人活动 FAQ 问答工坊 — Streamlit 主界面

四步流程：
  ① 输入客户内容（粘贴或上传文件）
  ② 配置机器人人设（默认灵犀X2，可改）
  ③ 大模型生成 FAQ 初稿 → 网页表格校对
  ④ 保存到 SQLite → 导出平台格式 Excel

运行方式：streamlit run app.py
"""
import os
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

# 加载项目根目录的 .env 配置（API Key / Base URL / Model）
load_dotenv()

from src.exporter import export_to_excel
from src.generator import generate_faq
from src.llm_client import create_client
from src.persona import get_default_persona
from src.storage import delete_faq, get_connection, insert_faqs, list_faqs

# 页面基本设置
st.set_page_config(page_title="机器人活动 FAQ 问答工坊", layout="wide")
st.title("🤖 机器人活动 FAQ 问答工坊")

# 连接数据库（项目内 data/faq.db）
DB_PATH = Path(__file__).resolve().parent / "data" / "faq.db"
conn = get_connection(str(DB_PATH))


def read_uploaded_text(uploaded) -> str:
    """读取上传的 txt/md/docx 文件，返回其中的纯文本"""
    suffix = uploaded.name.split(".")[-1].lower()
    if suffix == "docx":
        # docx 是压缩包，用 python-docx 提取段落文本
        from docx import Document
        doc = Document(uploaded)
        return "\n".join(p.text for p in doc.paragraphs)
    # 其他文本类文件直接解码
    return uploaded.read().decode("utf-8", errors="ignore")


# ---- 侧边栏：LLM 配置 ----
with st.sidebar:
    st.header("⚙️ LLM 配置")
    # 默认值优先从 .env 读取，用户仍可在界面上临时修改
    env_provider = os.getenv("FAQ_PROVIDER", "mock")
    provider = st.selectbox(
        "Provider",
        ["mock", "openai-compat"],
        index=1 if env_provider == "openai-compat" else 0,
        help="mock=离线演示；openai-compat=云API/Ollama（需填Key）",
    )
    api_key = st.text_input("API Key", value=os.getenv("FAQ_API_KEY", ""), type="password")
    base_url = st.text_input("Base URL", os.getenv("FAQ_BASE_URL", "https://api.deepseek.com/v1"))
    model = st.text_input("Model", os.getenv("FAQ_MODEL", "deepseek-chat"))
    st.caption("Provider / API Key 可写入项目根目录 .env，启动自动读取")

config = {
    "provider": provider,
    "api_key": api_key,
    "base_url": base_url,
    "model": model,
}
llm = create_client(config)

# 连接测试按钮（调试学习点：先点这里，区分"代码问题"和"网络/Key问题"）
if st.sidebar.button("🔌 测试连接"):
    try:
        reply = llm.generate("你是连接测试助手", "请只回复两个字：成功")
        st.sidebar.success(f"连接成功！模型回复：{reply[:60]}")
    except Exception as e:
        st.sidebar.error(f"连接失败：{type(e).__name__}: {e}")

# ---- ① 客户内容 ----
st.header("① 客户内容")
activity_content = st.text_area("粘贴客户发来的活动内容", height=140)
uploaded = st.file_uploader("或上传文件（txt / md / docx）", type=["txt", "md", "docx"])
if uploaded is not None:
    try:
        activity_content = read_uploaded_text(uploaded)
        st.success(f"已读取文件：{uploaded.name}（{len(activity_content)} 字）")
    except Exception as e:
        st.error(f"读取文件失败：{e}")

# ---- ② 人设配置 ----
st.header("② 机器人人设")
persona_text = st.text_area("人设内容（可编辑，默认灵犀X2）", get_default_persona(), height=220)
if st.button("恢复默认人设"):
    persona_text = get_default_persona()
    st.rerun()

# ---- ③ 生成与校对 ----
st.header("③ 生成 FAQ 初稿")
if st.button("🚀 生成 FAQ 初稿"):
    if not activity_content.strip():
        st.warning("请先在第①步粘贴或上传客户内容")
    else:
        with st.spinner("大模型正在生成，请稍候..."):
            try:
                qa_list = generate_faq(llm, persona_text, activity_content)
                # 存到会话状态，生成后表格仍可编辑
                st.session_state["qa_list"] = qa_list
                st.success(f"生成成功，共 {len(qa_list)} 条问答")
            except Exception as e:
                # 调试学习点：把原始异常展示到界面，方便排查
                st.error(f"生成失败：{type(e).__name__}: {e}")

# 可编辑表格：生成后保留编辑状态
if "qa_list" in st.session_state:
    st.subheader("校对问答（可直接改 / 增 / 删行）")
    df = pd.DataFrame(st.session_state["qa_list"])
    edited = st.data_editor(df, num_rows="dynamic", use_container_width=True)
    # 表格编辑后同步回会话状态
    st.session_state["qa_list"] = edited.to_dict("records")

# ---- ④ 保存与导出 ----
st.header("④ 保存与导出")
activity_name = st.text_input("活动名称（如：永定区庆八一拥军活动）")
col1, col2 = st.columns(2)

with col1:
    if st.button("💾 保存到数据库"):
        if "qa_list" not in st.session_state or not st.session_state["qa_list"]:
            st.warning("还没有可保存的问答，请先生成")
        elif not activity_name.strip():
            st.warning("请填写活动名称")
        else:
            try:
                n = insert_faqs(conn, st.session_state["qa_list"], activity_name.strip())
                st.success(f"已保存 {n} 条问答到数据库（同活动同问题自动更新）")
            except Exception as e:
                st.error(f"保存失败：{type(e).__name__}: {e}")

with col2:
    if st.button("📥 导出 Excel"):
        if "qa_list" not in st.session_state or not st.session_state["qa_list"]:
            st.warning("还没有可导出的问答，请先生成")
        else:
            try:
                # 导出到临时文件，再交给浏览器下载
                with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
                    out = f.name
                export_to_excel(st.session_state["qa_list"], out)
                with open(out, "rb") as f:
                    st.download_button(
                        "点击下载 Excel",
                        f.read(),
                        file_name="FAQ导入模板.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )
                Path(out).unlink(missing_ok=True)  # 用完删除临时文件
            except Exception as e:
                st.error(f"导出失败：{type(e).__name__}: {e}")

# ---- 查看数据库已有内容 ----
st.header("📚 数据库已有问答")
view_activity = st.text_input("按活动名筛选（留空显示全部）")
if st.button("查询"):
    rows = list_faqs(conn, view_activity.strip() if view_activity.strip() else None)
    if rows:
        st.dataframe(pd.DataFrame(rows))
        # 每条后面放一个删除按钮
        for r in rows:
            if st.button(f"删除 #{r['id']} · {r['question'][:20]}", key=f"del_{r['id']}"):
                delete_faq(conn, r["id"])
                st.rerun()
    else:
        st.info("暂无匹配的问答记录")
