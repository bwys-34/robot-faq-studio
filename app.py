"""机器人活动 FAQ 问答工坊 — Streamlit 主界面（v1.1 深色工具型布局）

布局：顶部导航条 → 左侧 LLM 配置(基础/高级折叠) → 中央分步卡片
      (①内容→②人设→③生成→④优化) → 右侧效果预览 → 底部状态栏

运行方式：streamlit run app.py
"""
import os
import tempfile
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from src.exporter import export_to_excel
from src.generator import generate_faq, rewrite_qa
from src.llm_client import PROVIDER_PRESETS, create_client
from src.persona import get_default_persona, seed_personas
from src.settings import SETTINGS_PATH, load_settings, save_settings
from src.storage import (
    delete_activity, delete_faq, delete_persona, get_connection,
    insert_persona, list_activities, list_faqs, list_faqs_by_activity,
    list_personas, save_activity, update_persona,
)

st.set_page_config(page_title="机器人活动 FAQ 问答工坊", layout="wide")

# ---- 全局深色样式（sticky 导航 / 卡片 / 预览气泡 / 状态栏）----
st.markdown("""
<style>
/* 顶部导航条：滚动时粘在顶部 */
.faq-topnav {
  position: sticky; top: 0; z-index: 1000;
  background: #111c33; border-bottom: 1px solid #1e293b;
  padding: 10px 18px; margin-bottom: 14px; border-radius: 12px;
  display: flex; align-items: center; gap: 14px; flex-wrap: wrap;
}
.faq-topnav .brand { font-weight: 700; font-size: 17px; color: #f8fafc; }
.faq-topnav .ver { font-size: 11px; color: #64748b; border: 1px solid #334155; border-radius: 4px; padding: 0 6px; }
.faq-topnav .nav-item { color: #94a3b8; font-size: 13px; }
.faq-topnav .nav-item.active { color: #38bdf8; border-bottom: 2px solid #38bdf8; padding-bottom: 2px; }
.faq-topnav .avatar { width: 22px; height: 22px; border-radius: 50%; background: #6366f1; color: #fff;
  display: inline-flex; align-items: center; justify-content: center; font-size: 12px; }
/* 步骤卡片：深色圆角 */
div[data-testid="stVerticalBlockBorderWrapper"] {
  background: #16233d; border-radius: 12px;
  border: 1px solid #1e293b !important;
  padding: 6px 8px; margin-bottom: 10px;
}
/* 底部状态栏 */
.faq-statusbar {
  border-top: 1px solid #1e293b; margin-top: 18px; padding: 10px 2px;
  display: flex; justify-content: space-between; flex-wrap: wrap;
  color: #64748b; font-size: 12px;
}
/* 预览气泡 */
.bubble-user { background:#1e293b; border-radius:12px 12px 12px 4px; padding:8px 10px; margin:6px 0; color:#cbd5e1; font-size:13px; }
.bubble-bot  { background:linear-gradient(90deg,#0ea5e9,#6366f1); border-radius:12px 12px 4px 12px; padding:8px 10px; margin:6px 0; color:#fff; font-size:13px; }
</style>
""", unsafe_allow_html=True)

# 连接数据库（项目内 data/faq.db）
DB_PATH = Path(__file__).resolve().parent / "data" / "faq.db"
conn = get_connection(str(DB_PATH))

# 首次启动：把默认人设灌进人设库（表非空则跳过）
seed_personas(conn)


def read_uploaded_text(uploaded) -> str:
    """读取上传的 txt/md/docx 文件，返回其中的纯文本"""
    suffix = uploaded.name.split(".")[-1].lower()
    if suffix == "docx":
        from docx import Document
        doc = Document(uploaded)
        return "\n".join(p.text for p in doc.paragraphs)
    return uploaded.read().decode("utf-8", errors="ignore")


# ==================== 顶部导航条 ====================
st.markdown("""
<div class="faq-topnav">
  <span class="brand">🤖 机器人活动 FAQ 问答工坊</span>
  <span class="ver">v1.2</span>
  <span style="margin-left:auto"></span>
  <span class="nav-item">🌓</span>
  <span class="avatar">郑</span>
</div>
""", unsafe_allow_html=True)

# 跨页跳转请求：需在 page radio 实例化之前消费，否则 Streamlit 会拒绝修改已实例化的控件值
_pending_page = st.session_state.pop("page_request", None)
if _pending_page:
    st.session_state["page"] = _pending_page

# 页面切换（三个标签页）
page = st.radio(
    "导航",
    ["faq", "personas", "history"],
    format_func=lambda v: {"faq": "📄 FAQ 生成", "personas": "🤖 人设库", "history": "🗂️ 历史作品"}[v],
    horizontal=True,
    label_visibility="collapsed",
    key="page",
)

# ==================== 侧边栏：LLM 配置 ====================
with st.sidebar:
    st.markdown("### ⚙️ LLM 配置")

    # 启动时从 settings.json 恢复配置（仅首次加载生效，之后用户改动优先）；无配置文件则保持 .env / 默认
    _saved = load_settings() if SETTINGS_PATH.exists() else {}
    _models = PROVIDER_PRESETS.get(_saved.get("provider"), {}).get("models", [])
    if "cfg_provider" not in st.session_state and _saved.get("provider") in PROVIDER_PRESETS:
        st.session_state["cfg_provider"] = _saved["provider"]
    if "cfg_model" not in st.session_state and _saved.get("model") in _models:
        st.session_state["cfg_model"] = _saved["model"]
    if "cfg_base_url" not in st.session_state and "base_url" in _saved:
        st.session_state["cfg_base_url"] = _saved["base_url"]
    if "cfg_temperature" not in st.session_state and "temperature" in _saved:
        st.session_state["cfg_temperature"] = _saved["temperature"]
    if "cfg_max_tokens" not in st.session_state and "max_tokens" in _saved:
        st.session_state["cfg_max_tokens"] = _saved["max_tokens"]
    if "cfg_extra_system" not in st.session_state and "extra_system" in _saved:
        st.session_state["cfg_extra_system"] = _saved["extra_system"]

    st.markdown("**基础配置**")
    provider_list = list(PROVIDER_PRESETS.keys())
    env_provider = os.getenv("FAQ_PROVIDER", "mock")
    default_provider = "deepseek" if env_provider == "openai-compat" else env_provider
    provider = st.selectbox(
        "Provider",
        provider_list,
        index=provider_list.index(default_provider) if default_provider in provider_list else 0,
        help="选择模型服务商；mock 为离线演示",
        key="cfg_provider",
    )
    preset = PROVIDER_PRESETS.get(provider, PROVIDER_PRESETS["deepseek"])
    model = st.selectbox("模型选择", preset["models"], index=0, key="cfg_model")

    show_key = st.checkbox("显示密钥")
    api_key = st.text_input(
        "API Key",
        value=os.getenv("FAQ_API_KEY", ""),
        type="text" if show_key else "password",
        key="cfg_api_key",
    )
    base_url = st.text_input("Base URL", value=os.getenv("FAQ_BASE_URL", preset["base_url"]), key="cfg_base_url")

    st.markdown("**连接检测**")
    conn_status = st.session_state.get("conn_status", "gray")
    dot_map = {"green": "🟢 已连接", "red": "🔴 连接失败", "gray": "⚪ 未检测"}
    st.markdown(f"状态：{dot_map[conn_status]}")

    with st.expander("高级参数"):
        temperature = st.slider("温度（越高越随机）", 0.0, 2.0,
                                float(preset["default_temperature"]), 0.1, key="cfg_temperature")
        max_tokens = st.number_input("最大输出 Token", 128, 8192, 2048, 64, key="cfg_max_tokens")
        extra_system = st.text_area("自定义系统提示词（追加）", height=80, key="cfg_extra_system")
        if st.button("💾 保存配置"):
            save_settings({
                "provider": provider, "model": model, "base_url": base_url,
                "temperature": temperature, "max_tokens": max_tokens,
                "extra_system": extra_system,
            })
            st.toast("配置已保存到 data/settings.json")
        if st.button("↩️ 重置默认"):
            SETTINGS_PATH.unlink(missing_ok=True)
            for _k in ["cfg_provider", "cfg_model", "cfg_api_key", "cfg_base_url",
                       "cfg_temperature", "cfg_max_tokens", "cfg_extra_system"]:
                st.session_state.pop(_k, None)
            st.rerun()

    config = {
        "provider": provider,
        "api_key": api_key,
        "base_url": base_url,
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    llm = create_client(config)

    if st.button("🔌 测试连接"):
        try:
            reply = llm.generate("你是连接测试助手", "请只回复两个字：成功")
            st.session_state["conn_status"] = "green"
            st.success(f"连接成功！模型回复：{reply[:60]}")
        except Exception as e:
            st.session_state["conn_status"] = "red"
            st.error(f"连接失败：{type(e).__name__}: {e}")

# ==================== 页面内容（按顶部标签切换） ====================
if page == "faq":
    # ---- 主区 + 右侧预览（原样移入，仅两处加 key） ----
    col_main, col_preview = st.columns([3, 1], gap="large")

    with col_main:
        # 分步进度条
        st.markdown("""
        <div style="display:flex;gap:8px;align-items:center;margin:4px 0 14px;
                    color:#94a3b8;font-size:13px;">
          <span style="color:#22c55e;">✓ ①客户内容</span><span style="color:#334155;">→</span>
          <span style="color:#22c55e;">✓ ②机器人人设</span><span style="color:#334155;">→</span>
          <span style="color:#38bdf8;font-weight:700;">③ 生成FAQ初稿</span><span style="color:#334155;">→</span>
          <span>④ 优化导出</span>
        </div>
        """, unsafe_allow_html=True)

        # ① 客户内容卡片
        with st.container(border=True):
            st.markdown("#### ① 客户内容")
            activity_content = st.text_area("粘贴客户发来的活动内容", height=120, key="activity_content")
            uploaded = st.file_uploader("或上传文件（txt / md / docx）", type=["txt", "md", "docx"])
            if uploaded is not None:
                try:
                    activity_content = read_uploaded_text(uploaded)
                    st.success(f"已读取文件：{uploaded.name}（{len(activity_content)} 字）")
                except Exception as e:
                    st.error(f"读取文件失败：{e}")
            st.caption(f"当前内容字数：{len(activity_content)}")

        # ② 人设卡片
        with st.container(border=True):
            st.markdown("#### ② 机器人人设")
            # 从人设库选用：选中后覆盖人设文本区，并把下拉重置回“手动编辑”，避免反复覆盖手动修改。
            # 注意：消费/重置必须发生在 selectbox 实例化之前，否则 Streamlit 会拒绝修改已实例化的控件值
            _personas = list_personas(conn)
            _pname = st.session_state.get("persona_selector")
            if _pname and _pname != "（手动编辑）":
                for _p in _personas:
                    if _p["name"] == _pname:
                        st.session_state["persona_text"] = _p["content"]
                st.session_state["persona_selector"] = "（手动编辑）"
            st.selectbox(
                "从人设库选用（选中后覆盖下方内容）",
                ["（手动编辑）"] + [p["name"] for p in _personas],
                key="persona_selector",
            )
            # “恢复默认”请求需在 text_area 创建前写入 session_state，否则 Streamlit 会拒绝修改已实例化的控件值
            if st.session_state.pop("persona_reset", False):
                st.session_state["persona_text"] = get_default_persona()
            persona_text = st.text_area("人设内容（可编辑，默认灵犀X2）", get_default_persona(), height=160, key="persona_text")
            if st.button("恢复默认人设"):
                st.session_state["persona_reset"] = True
                st.rerun()

        # ③ 生成卡片
        with st.container(border=True):
            st.markdown("#### ③ 生成 FAQ 初稿")
            gen_c1, gen_c2, gen_c3 = st.columns(3)
            gen_count = gen_c1.selectbox("生成条数", [5, 10, 15, 20], index=2)
            gen_style = gen_c2.selectbox("问答风格", ["正式", "活泼", "科普"], index=1)
            if gen_c3.button("🚀 生成 FAQ 初稿"):
                if not activity_content.strip():
                    st.warning("请先在第①步粘贴或上传客户内容")
                else:
                    with st.spinner("大模型正在生成，请稍候..."):
                        try:
                            # 人设 + 高级参数里的自定义系统提示词，拼在一起给模型
                            gen_persona = persona_text + (
                                "\n" + extra_system if extra_system.strip() else ""
                            )
                            qa_list = generate_faq(llm, gen_persona, activity_content,
                                                   style=gen_style, count=gen_count)
                            st.session_state["qa_list"] = qa_list
                            st.success(f"生成成功，共 {len(qa_list)} 条问答")
                        except Exception as e:
                            st.error(f"生成失败：{type(e).__name__}: {e}")

            if "qa_list" in st.session_state:
                st.markdown("**校对问答（可直接改 / 增 / 删行）**")
                df = pd.DataFrame(st.session_state["qa_list"])
                edited = st.data_editor(df, num_rows="dynamic", use_container_width=True)
                st.session_state["qa_list"] = edited.to_dict("records")

        # ④ 优化导出卡片
        with st.container(border=True):
            st.markdown("#### ④ 保存与导出")
            st.markdown("**🛠 按意见重写某一条**")
            qa_list_now = st.session_state.get("qa_list", [])
            if qa_list_now:
                r_idx = st.selectbox(
                    "选择要改的问答",
                    range(len(qa_list_now)),
                    format_func=lambda i: f"{i+1}. {qa_list_now[i]['question'][:15]}",
                    key="rewrite_idx",
                )
                # 预设意见标签：点击自动填入意见框
                presets = [
                    ("更口语化", "更口语化一点，像和朋友聊天"),
                    ("更正式", "更正式专业一点"),
                    ("缩短字数", "更精简，控制在30字内"),
                    ("增加互动感", "增加互动感，带语气词"),
                ]
                p_cols = st.columns(4)
                for j, (label, text) in enumerate(presets):
                    with p_cols[j]:
                        if st.button(label, key=f"preset_{label}"):
                            st.session_state["rewrite_feedback"] = text
                            st.rerun()
                feedback = st.text_input("你的修改意见", key="rewrite_feedback")
                rewrite_question = st.checkbox("连问题一起改（默认只重写答案）")
                if st.button("🔁 按意见重新生成"):
                    if not feedback.strip():
                        st.warning("请先输入修改意见")
                    else:
                        try:
                            gen_persona = persona_text + (
                                "\n" + extra_system if extra_system.strip() else ""
                            )
                            new_qa = rewrite_qa(
                                llm, gen_persona,
                                qa_list_now[r_idx]["question"],
                                qa_list_now[r_idx]["answer"],
                                feedback,
                                rewrite_question=rewrite_question,
                            )
                            st.session_state["qa_list"][r_idx] = new_qa
                            st.session_state.pop("rewrite_feedback", None)
                            st.success(f"已重写第 {r_idx + 1} 条")
                            st.rerun()
                        except Exception as e:
                            st.error(f"重写失败：{type(e).__name__}: {e}")
            else:
                st.caption("先生成问答后，可在这里对某一条提出修改意见")
            activity_name = st.text_input("活动名称（如：永定区庆八一拥军活动）", key="activity_name")
            exp_c1, exp_c2 = st.columns(2)
            with exp_c1:
                if st.button("💾 保存到数据库"):
                    if "qa_list" not in st.session_state or not st.session_state["qa_list"]:
                        st.warning("还没有可保存的问答，请先生成")
                    elif not activity_name.strip():
                        st.warning("请填写活动名称")
                    else:
                        try:
                            # 保存完整作品：活动原文 + 人设快照 + 问答（同名活动覆盖更新）
                            save_activity(
                                conn, activity_name.strip(), activity_content,
                                persona_text, persona_text, st.session_state["qa_list"],
                            )
                            st.session_state["last_save_time"] = "刚刚"
                            st.success(f"已保存 {len(st.session_state['qa_list'])} 条问答到数据库")
                        except Exception as e:
                            st.error(f"保存失败：{type(e).__name__}: {e}")
            with exp_c2:
                if "qa_list" in st.session_state and st.session_state["qa_list"]:
                    out = None
                    try:
                        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
                            out = f.name
                        export_to_excel(st.session_state["qa_list"], out)
                        with open(out, "rb") as f:
                            st.download_button(
                                "📥 导出 Excel",
                                f.read(),
                                file_name="FAQ导入模板.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            )
                    except Exception as e:
                        st.error(f"导出失败：{type(e).__name__}: {e}")
                    finally:
                        if out:
                            Path(out).unlink(missing_ok=True)

    # 右侧：效果预览栏
    with col_preview:
        st.markdown("#### 👁 效果预览")
        preview_list = st.session_state.get("qa_list", [])
        if preview_list:
            p_idx = st.selectbox(
                "选择查看的问答",
                range(len(preview_list)),
                format_func=lambda i: f"{i+1}. {preview_list[i]['question'][:12]}",
                key="preview_idx",
            )
            q = preview_list[p_idx]
            st.markdown(f'<div class="bubble-user">👤 {escape(q["question"])}</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="bubble-bot">🤖 {escape(q["answer"])}</div>', unsafe_allow_html=True)
        else:
            st.info("先生成 FAQ，这里会以对话气泡预览效果")

    # ---- 数据库查询区（旧版，只留在 FAQ 页底部） ----
    st.markdown("---")
    st.header("📚 数据库已有问答")
    view_activity = st.text_input("按活动名筛选（留空显示全部）")
    if st.button("查询"):
        rows = list_faqs(conn, view_activity.strip() if view_activity.strip() else None)
        if rows:
            st.dataframe(pd.DataFrame(rows))
            for r in rows:
                if st.button(f"删除 #{r['id']} · {r['question'][:20]}", key=f"del_{r['id']}"):
                    delete_faq(conn, r["id"])
                    st.rerun()
        else:
            st.info("暂无匹配的问答记录")

elif page == "personas":
    st.markdown("#### 🤖 人设库")
    # 新建人设
    with st.form("new_persona_form"):
        st.markdown("**新建人设**")
        np_name = st.text_input("名字")
        np_content = st.text_area("人设内容", height=140)
        if st.form_submit_button("💾 保存人设"):
            if not np_name.strip() or not np_content.strip():
                st.warning("名字和内容都不能为空")
            elif not insert_persona(conn, np_name.strip(), np_content.strip()):
                st.error(f"人设「{np_name.strip()}」已存在")
            else:
                st.success(f"已保存人设：{np_name.strip()}")
                st.rerun()
    st.markdown("---")
    st.markdown("**现有的人设**")
    _personas = list_personas(conn)
    if not _personas:
        st.caption("人设库为空（正常情况下首次启动会自动 seed 默认人设）")
    for _p in _personas:
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
            c1.markdown(f"**{escape(_p['name'])}**\n\n{escape(_p['content'][:60])}…")
            if c2.button("设为当前", key=f"use_{_p['id']}"):
                st.session_state["persona_text"] = _p["content"]
                st.session_state["persona_selector"] = "（手动编辑）"
                st.session_state["page_request"] = "faq"
                st.rerun()
            if c3.button("编辑", key=f"edit_{_p['id']}"):
                st.session_state["edit_pid"] = _p["id"]
                st.session_state["edit_name"] = _p["name"]
                st.session_state["edit_content"] = _p["content"]
                st.rerun()
            if c4.button("删除", key=f"delp_{_p['id']}"):
                st.session_state["confirm_del_persona"] = _p["id"]
                st.rerun()
    # 编辑表单（点了编辑才显示）
    if st.session_state.get("edit_pid"):
        with st.form("edit_persona_form"):
            st.markdown("**编辑人设**")
            ep_name = st.text_input("名字", st.session_state["edit_name"])
            ep_content = st.text_area("人设内容", st.session_state["edit_content"], height=140)
            if st.form_submit_button("💾 保存修改"):
                ok = update_persona(
                    conn, st.session_state["edit_pid"], ep_name.strip(), ep_content.strip(),
                )
                if not ok:
                    st.error("新名字已存在")
                else:
                    for _k in ["edit_pid", "edit_name", "edit_content"]:
                        st.session_state.pop(_k, None)
                    st.rerun()
    # 删除二次确认
    _cid = st.session_state.get("confirm_del_persona")
    if _cid:
        st.warning("确定删除这个人设？历史作品里保存的人设快照不受影响。")
        cc1, cc2 = st.columns(2)
        with cc1:
            if st.button("✅ 确认删除", key="confirm_del_persona_yes"):
                delete_persona(conn, _cid)
                st.session_state.pop("confirm_del_persona", None)
                st.rerun()
        with cc2:
            if st.button("取消", key="confirm_del_persona_no"):
                st.session_state.pop("confirm_del_persona", None)
                st.rerun()

elif page == "history":
    st.markdown("#### 🗂️ 历史作品")
    kw = st.text_input("按活动名筛选（留空显示全部）")
    _acts = list_activities(conn, kw.strip() if kw.strip() else None)
    if not _acts:
        st.info("暂无作品。先到「FAQ 生成」页生成并保存一个活动吧。")
    for _a in _acts:
        with st.container(border=True):
            st.markdown(
                f"**📁 {escape(_a['name'])}** · {_a['faq_count']} 条 · 更新于 {_a['updated_at'][:10]}"
            )
            hc1, hc2, hc3 = st.columns(3)
            if hc1.button("打开", key=f"open_{_a['id']}"):
                _faqs = list_faqs_by_activity(conn, _a["id"])
                st.session_state["activity_content"] = _a["content"]
                st.session_state["persona_text"] = _a["persona_snapshot"]
                st.session_state["persona_selector"] = "（手动编辑）"
                st.session_state["qa_list"] = [
                    {"question": _f["question"], "answer": _f["answer"]} for _f in _faqs
                ]
                st.session_state["activity_name"] = _a["name"]
                st.session_state["page_request"] = "faq"   # 适配：用 page_request，勿直接写 page
                st.rerun()
            if hc2.button("导出 Excel", key=f"exp_{_a['id']}"):
                _faqs = list_faqs_by_activity(conn, _a["id"])
                _out = None
                try:
                    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as _f:
                        _out = _f.name
                    export_to_excel(_faqs, _out)
                    with open(_out, "rb") as _f:
                        st.download_button(
                            "📥 下载 Excel", _f.read(),
                            file_name=f"{_a['name']}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        )
                except Exception as _e:
                    st.error(f"导出失败：{type(_e).__name__}: {_e}")
                finally:
                    if _out:
                        Path(_out).unlink(missing_ok=True)
            if hc3.button("删除", key=f"del_{_a['id']}"):
                st.session_state["confirm_del_activity"] = _a["id"]
                st.rerun()
    # 删除二次确认
    _cid = st.session_state.get("confirm_del_activity")
    if _cid:
        st.warning("确定删除这个作品？它名下的所有问答会一并删除，且不可恢复。")
        cc1, cc2 = st.columns(2)
        with cc1:
            if st.button("✅ 确认删除", key="confirm_del_activity_yes"):
                delete_activity(conn, _cid)
                st.session_state.pop("confirm_del_activity", None)
                st.rerun()
        with cc2:
            if st.button("取消", key="confirm_del_activity_no"):
                st.session_state.pop("confirm_del_activity", None)
                st.rerun()

# ==================== 底部状态栏（三个页面共用） ====================
qa_list_all = st.session_state.get("qa_list", [])
qa_total = len(qa_list_all)
qa_chars = sum(len(q["question"]) + len(q["answer"]) for q in qa_list_all)
status_dot = {"green": "🟢", "red": "🔴", "gray": "⚪"}[conn_status]
last_save = st.session_state.get("last_save_time", "尚未保存")
st.markdown(f"""
<div class="faq-statusbar">
  <span>{status_dot} 模型：{provider} / {model}</span>
  <span>当前 FAQ：{qa_total} 条 · {qa_chars} 字</span>
  <span>保存状态：{last_save}</span>
</div>
""", unsafe_allow_html=True)
