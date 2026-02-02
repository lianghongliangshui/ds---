import streamlit as st
from dsk.api import DeepSeekAPI, AuthenticationError, RateLimitError, NetworkError, APIError
import os

# --- CONFIGURATION & STYLES ---
st.set_page_config(
    page_title="A股舆情分析系统",
    page_icon="📊",
    layout="wide"
)

# Custom CSS to match the original HTML look
st.markdown("""
<style>
    .reportview-container {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    }
    .stButton>button {
        width: 100%;
        background-color: #667eea;
        color: white;
    }
    .news-card {
        background-color: white;
        padding: 20px;
        border-radius: 10px;
        border: 1px solid #e9ecef;
        margin-bottom: 15px;
        box-shadow: 0 2px 5px rgba(0,0,0,0.05);
    }
    .news-title {
        font-weight: bold;
        font-size: 18px;
        color: #333;
    }
    .badge {
        padding: 3px 8px;
        border-radius: 12px;
        font-size: 12px;
        font-weight: bold;
        margin-left: 10px;
    }
    .badge-pos { background-color: #d1fae5; color: #065f46; }
    .badge-neu { background-color: #fef3c7; color: #92400e; }
    .badge-neg { background-color: #fee2e2; color: #991b1b; }
    
    .dashboard {
        background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
        color: white;
        padding: 20px;
        border-radius: 12px;
        margin-bottom: 20px;
    }
    .thinking-box {
        background-color: #f8f9fa;
        border-left: 4px solid #667eea;
        padding: 10px;
        margin-bottom: 20px;
        font-size: 0.9em;
        color: #555;
    }
</style>
""", unsafe_allow_html=True)

# --- HELPER FUNCTIONS ---

def get_sentiment_badge(text):
    """Simple keyword-based sentiment detection."""
    text = text.lower()
    positive_words = ['上涨', '增长', '利好', '突破', '创新高', '盈利', '业绩', '增持', '看好', '大涨']
    negative_words = ['下跌', '下滑', '利空', '风险', '亏损', '下调', '减持', '担忧', '下降', '大跌', '跌停']
    
    pos_count = sum(1 for w in positive_words if w in text)
    neg_count = sum(1 for w in negative_words if w in text)
    
    if pos_count > neg_count:
        return "正面", "badge-pos"
    elif neg_count > pos_count:
        return "负面", "badge-neg"
    else:
        return "中性", "badge-neu"

def determine_signal(text):
    """Analyze text to determine the Dashboard signal."""
    if "买入" in text[:200] or "看多" in text[:200]:
        return "#10b981", "买入"
    elif "卖出" in text[:200] or "减持" in text[:200]:
        return "#ef4444", "卖出"
    else:
        return "#f59e0b", "观望"

# --- MAIN UI ---

def main():
    st.title("📊 A股新闻搜索与舆情分析系统")
    st.markdown("基于 **DeepSeek R1/V3** 的实时联网搜索与智能分析平台")

    # --- Sidebar Configuration ---
    with st.sidebar:
        st.header("⚙️ 配置")
        
        # 1. Initialize logic to retrieve token from Env or Session State
        initial_token_value = os.getenv("DEEPSEEK_AUTH_TOKEN", "")
        # If the user has already input the token in this session, Streamlit uses the widget key value
        
        # 2. Token Input with Persistence (key="user_token")
        deepseek_key = st.text_input(
            "Auth", 
            value=initial_token_value, 
            type="password",
            help="输入 Token 后，系统会在本次会话中记住它。",
            key="user_token" 
        )
        
        st.divider()
        
        # 3. Thinking Mode Switch (Default: False)
        enable_thinking = st.checkbox(
            "启用深度思考 (Thinking)", 
            value=False,
            help="开启后将显示 DeepSeek R1 的思维链过程，会增加响应时间。"
        )
        
        st.info("请输入Auth。系统将自动进行联网搜索和分析。")

    # --- Search Input ---
    col1, col2 = st.columns([3, 1])
    with col1:
        stock_input = st.text_input("输入股票代码或名称", placeholder="例如：600600 或 青岛啤酒")
    with col2:
        st.write("") # Spacer
        st.write("") # Spacer
        search_btn = st.button("🔍 搜索分析")

    # --- Execution Logic ---
    if search_btn:
        if not stock_input:
            st.error("❌ 请输入股票代码")
            return
        if not deepseek_key:
            st.error("❌ 请输入 Auth")
            return

        # Prepare UI Containers
        dashboard_placeholder = st.empty()
        status_text = "🚀 正在启动 DeepSeek..."
        if enable_thinking:
            status_text += " (深度思考模式)"
            
        status_container = st.status(status_text, expanded=True)
        
        # Only initialize thinking UI if enabled
        thinking_placeholder = None
        if enable_thinking:
            thinking_expander = st.expander("🧠 查看深度思考过程 (Thinking)", expanded=True)
            with thinking_expander:
                thinking_placeholder = st.empty()
        
        st.subheader("🧠 AI 综合分析报告")
        report_placeholder = st.empty()
        
        sources_placeholder = st.container()

        # Initialize Data
        full_response = ""
        full_thinking = ""
        captured_sources = []
        thinking_lines_set = set() 

        try:
            # Initialize API
            api = DeepSeekAPI(deepseek_key)
            session_id = api.create_chat_session()

            # Construct Prompt
            prompt = f"""请搜索关于「{stock_input}」的最新新闻和公告。
            基于搜索结果，请按以下格式输出分析报告：

            1. **决策建议**: 给出明确的 🟢买入/🟡观望/🔴卖出 建议，并用一句话说明核心理由
            2. **舆情分析**: 
               - 分析近期新闻的整体情感倾向（正面/中性/负面）
               - 总结影响股价的关键事件和因素
            3. **风险提示**: 列出投资该股票需要注意的风险点
            4. **检查清单**: 用 ✅/⚠️/❌ 标记以下项目的状态
               - 政策环境
               - 行业趋势
               - 公司基本面
               - 舆论情绪
               - 资金流向

            请务必基于搜索到的真实新闻进行客观分析。"""

            status_container.write("🌐 正在联网搜索...")

            # Stream Response with Dynamic Thinking Parameter
            chunks = api.chat_completion(
                session_id,
                prompt,
                thinking_enabled=enable_thinking, # Dynamically set based on checkbox
                search_enabled=True
            )

            for chunk in chunks:
                chunk_type = chunk.get('type')
                content = chunk.get('content')

                # Handle Thinking (Only if enabled and content exists)
                if chunk_type == 'thinking' and enable_thinking:
                    if content and content not in thinking_lines_set:
                        thinking_lines_set.add(content)
                        full_thinking += f"• {content}\n"
                        if thinking_placeholder:
                            thinking_placeholder.markdown(f"```text\n{full_thinking}\n```")
                
                elif chunk_type == 'text':
                    # Accumulate text response
                    full_response += content
                    report_placeholder.markdown(full_response + "▌")
                
                elif chunk_type == 'search_results':
                    # Capture sources
                    captured_sources.extend(content)
                    status_container.write(f"📡 已获取 {len(captured_sources)} 条相关资讯...")

            # Finalize UI
            report_placeholder.markdown(full_response)
            status_container.update(label="✅ 分析完成", state="complete")

            # --- Render Dashboard (Post-Processing) ---
            signal_color, signal_text = determine_signal(full_response)
            
            dashboard_placeholder.markdown(f"""
                <div class="dashboard">
                    <h2>📊 {stock_input} 决策仪表盘</h2>
                    <div style="font-size: 24px; font-weight: bold;">
                        <span style="background-color: {signal_color}; padding: 5px 15px; border-radius: 20px;">
                            🎯 {signal_text}
                        </span>
                    </div>
                    <p style="margin-top: 10px; opacity: 0.8;">基于 DeepSeek 联网搜索分析</p>
                </div>
            """, unsafe_allow_html=True)

            # --- Render News Sources ---
            if captured_sources:
                with sources_placeholder:
                    st.divider()
                    st.subheader(f"📰 引用来源 ({len(captured_sources)})")
                    
                    for idx, item in enumerate(captured_sources):
                        title = item.get('title', '无标题')
                        url = item.get('url', '#')
                        
                        # Generate a badge based on title
                        sentiment, badge_class = get_sentiment_badge(title)
                        
                        st.markdown(f"""
                        <div class="news-card">
                            <div class="news-title">
                                <span style="color:#666; font-size:14px; margin-right:5px;">[{idx+1}]</span>
                                <a href="{url}" target="_blank" style="text-decoration:none; color:#333;">
                                    {title}
                                </a>
                                <span class="badge {badge_class}">{sentiment}</span>
                            </div>
                            <div style="color: #999; font-size: 12px; margin-top: 5px;">
                                来源链接: <a href="{url}" target="_blank">{url[:60]}...</a>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)
            else:
                with sources_placeholder:
                    st.warning("⚠️ 未检测到具体的引用来源链接，分析可能基于模型内部知识库。")

        except AuthenticationError:
            status_container.update(label="❌ 认证失败", state="error")
            st.error("Auth Token 无效，请检查配置。")
        except RateLimitError:
            status_container.update(label="❌ 请求受限", state="error")
            st.error("请求过于频繁，请稍后再试。")
        except NetworkError:
            status_container.update(label="❌ 网络错误", state="error")
            st.error("网络连接失败，请检查网络设置。")
        except Exception as e:
            status_container.update(label="❌ 发生错误", state="error")
            st.error(f"系统异常: {str(e)}")

if __name__ == "__main__":
    main()