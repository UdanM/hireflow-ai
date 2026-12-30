
import streamlit as st


st.set_page_config(
    page_title="HireFlow AI | Analytics Console",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.markdown(
    """
    <style>
        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
            max-width: 1500px;
        }

        [data-testid="stMetric"] {
            background-color: #151E2E;
            border-radius: 12px;
            padding: 18px;
        }

        [data-testid="stMetricValue"] {
            font-weight: 600;
        }

        [data-testid="stSidebar"] {
            border-right: 1px solid #263244;
        }

        h1, h2, h3 {
            letter-spacing: -0.5px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


with st.sidebar:

    st.title("HireFlow AI")

    st.caption(
        "Intelligent Recruitment Automation"
    )

    st.divider()

    st.markdown("**ANALYTICS CONSOLE**")

    st.caption(
        "Monitor AI performance, security decisions "
        "and operational reliability."
    )

    st.divider()

    st.markdown("**SYSTEM CAPABILITIES**")

    st.markdown(
        """
        - Hybrid LLM classification
        - Independent action authorization
        - Prompt injection detection
        - Persistent audit logging
        - Automated failure recovery
        """
    )

    st.divider()

    with st.expander("Technology stack"):

        st.markdown(
            """
            **AI**
            - Google Gemini
            - DeepSeek R1
            - Ollama

            **Automation**
            - n8n
            - JavaScript
            - Gmail API
            - Telegram Bot API

            **Data and Analytics**
            - PostgreSQL
            - Python
            - Pandas
            - Streamlit
            - Plotly

            **Infrastructure**
            - Docker
            """
        )

    st.divider()

    st.caption("Version 1.0.0")

    st.caption(
        "Developed by Udan Marapperuma"
    )

    st.markdown(
        "[GitHub](https://github.com/UdanM)"
    )


pages = [
    st.Page(
        "pages/1_Overview.py",
        title="Overview",
        icon=":material/dashboard:",
        default=True,
    ),
    st.Page(
        "pages/2_AI_Performance.py",
        title="AI Performance",
        icon=":material/psychology:",
    ),
    st.Page(
        "pages/3_Security_Analytics.py",
        title="Security Analytics",
        icon=":material/shield:",
    ),
    st.Page(
        "pages/4_System_Health.py",
        title="System Health",
        icon=":material/monitor_heart:",
    ),
]


navigation = st.navigation(pages)

navigation.run()
