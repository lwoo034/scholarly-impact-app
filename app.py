"""
Scholarly Impact Output Generator
A Streamlit app for faculty to transform research articles into impact outputs.
"""

import os
import hmac
import time
import streamlit as st
import anthropic
import fitz  # PyMuPDF for PDF extraction
from prompts import OUTPUT_TYPES, build_prompt, SYSTEM_PROMPT
from export_docx import create_docx

# ─── Page Config ───
st.set_page_config(
    page_title="Article to Impact Outputs",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ───
st.markdown("""
<style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1B4F72;
        margin-bottom: 0;
    }
    .sub-header {
        font-size: 1.1rem;
        color: #666;
        margin-top: -10px;
        margin-bottom: 30px;
    }
    .stExpander {
        border: 1px solid #e0e0e0;
        border-radius: 8px;
    }
    div[data-testid="stSidebarContent"] {
        padding-top: 2rem;
    }
    .time-estimate {
        background: #E8F4FD;
        border-radius: 8px;
        padding: 12px 16px;
        margin: 10px 0;
        border-left: 4px solid #2874A6;
        font-size: 0.95rem;
    }
</style>
""", unsafe_allow_html=True)


# ─── Configuration ───
def get_config(key: str, default: str = "") -> str:
    """Get config from Streamlit secrets, environment, or default."""
    try:
        return st.secrets[key]
    except (FileNotFoundError, KeyError):
        return os.environ.get(key, default)


ANTHROPIC_API_KEY = get_config("ANTHROPIC_API_KEY")
APP_PASSWORD = get_config("APP_PASSWORD", "changeme")
APP_TITLE = get_config("APP_TITLE", "Article to Impact Outputs")
INSTITUTION_NAME = get_config("INSTITUTION_NAME", "")

# Rate limiting: seconds to wait between API calls
API_DELAY_SECONDS = int(get_config("API_DELAY_SECONDS", "10"))

# Estimated seconds per output (for time estimate display)
SECONDS_PER_OUTPUT = 30  # ~15s generation + delay


# ─── Password Protection ───
def check_password() -> bool:
    """Show login form and verify password. Returns True if authenticated."""
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if st.session_state.authenticated:
        return True

    st.markdown('<p class="main-header">🎓 Article to Impact Outputs</p>', unsafe_allow_html=True)
    if INSTITUTION_NAME:
        st.markdown(f'<p class="sub-header">{INSTITUTION_NAME}</p>', unsafe_allow_html=True)
    st.markdown("")

    with st.form("login_form"):
        password = st.text_input("Enter password to access the app", type="password")
        submitted = st.form_submit_button("Log In", type="primary", use_container_width=True)

        if submitted:
            if hmac.compare_digest(password, APP_PASSWORD):
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("Incorrect password. Please try again.")

    st.caption("Contact your research office if you need access.")
    return False


# ─── Session State ───
if "generated_outputs" not in st.session_state:
    st.session_state.generated_outputs = {}
if "generation_complete" not in st.session_state:
    st.session_state.generation_complete = False


def extract_pdf_text(pdf_file) -> str:
    """Extract text from an uploaded PDF file."""
    doc = fitz.open(stream=pdf_file.read(), filetype="pdf")
    text = ""
    for page in doc:
        text += page.get_text() + "\n"
    doc.close()
    return text.strip()


def generate_output(client, output_key: str, article_text: str, authors: str, journal_ref: str) -> str:
    """Generate a single output using Claude API."""
    prompt = build_prompt(output_key, article_text, authors, journal_ref)

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )

    return message.content[0].text


def format_time_estimate(num_outputs: int) -> str:
    """Return a human-readable time estimate."""
    total_seconds = num_outputs * SECONDS_PER_OUTPUT
    minutes = total_seconds / 60
    if minutes < 1:
        return "less than 1 minute"
    elif minutes < 2:
        return "about 1–2 minutes"
    else:
        low = int(minutes)
        high = low + 1
        return f"about {low}–{high} minutes"


# ─── Password Gate ───
if not check_password():
    st.stop()


# ─── Sidebar ───
with st.sidebar:
    st.markdown("### ⚙️ Configuration")

    # If server has API key, don't ask for one
    if ANTHROPIC_API_KEY:
        api_key = ANTHROPIC_API_KEY
        st.success("API key configured by administrator")
    else:
        api_key = st.text_input(
            "Anthropic API Key",
            type="password",
            help="Your Claude API key. Get one at console.anthropic.com",
            placeholder="sk-ant-..."
        )

    st.markdown("---")

    st.markdown("### 📝 Article Metadata")
    st.caption("Optional — improves citations in outputs")

    article_title = st.text_input(
        "Article Title",
        placeholder="e.g., Sustainable enhancement of healthcare delivery..."
    )
    authors = st.text_input(
        "Authors",
        placeholder="e.g., Koushan, M., Wood, L.C., & Greatbanks, R. (2026)"
    )
    journal_ref = st.text_input(
        "Journal Reference",
        placeholder="e.g., Computers & Industrial Engineering, 212, 111656"
    )

    st.markdown("---")

    # Logout button
    if st.button("🚪 Log Out"):
        st.session_state.authenticated = False
        st.session_state.generated_outputs = {}
        st.rerun()

    st.markdown(
        "<small style='color:#999'>AI-generated first drafts — always review "
        "and refine before use.</small>",
        unsafe_allow_html=True
    )


# ─── Main Area ───
st.markdown(f'<p class="main-header">🎓 {APP_TITLE}</p>', unsafe_allow_html=True)
st.markdown(
    '<p class="sub-header">Transform your research article into ready-to-use '
    'impact outputs for different audiences</p>',
    unsafe_allow_html=True
)

# ─── Step 1: Article Input ───
st.markdown("### Step 1: Provide Your Article")

input_method = st.radio(
    "How would you like to provide your article?",
    ["📄 Paste text", "📎 Upload PDF"],
    horizontal=True,
    label_visibility="collapsed",
)

article_text = ""

if input_method == "📄 Paste text":
    article_text = st.text_area(
        "Paste your article text below",
        height=250,
        placeholder="Paste the full text of your article here...",
    )
elif input_method == "📎 Upload PDF":
    uploaded_file = st.file_uploader(
        "Upload your article PDF",
        type=["pdf"],
        help="Upload the published PDF of your article"
    )
    if uploaded_file is not None:
        with st.spinner("Extracting text from PDF..."):
            article_text = extract_pdf_text(uploaded_file)
        st.success(f"Extracted {len(article_text):,} characters from PDF")
        with st.expander("Preview extracted text", expanded=False):
            st.text(article_text[:2000] + ("..." if len(article_text) > 2000 else ""))


# ─── Step 2: Select Outputs ───
st.markdown("### Step 2: Select Your Outputs")

col1, col2 = st.columns(2)

selected_outputs = {}
output_keys = list(OUTPUT_TYPES.keys())
half = len(output_keys) // 2

for i, key in enumerate(output_keys):
    info = OUTPUT_TYPES[key]
    col = col1 if i < half else col2
    with col:
        selected_outputs[key] = st.checkbox(
            f'{info["icon"]} {info["label"]}',
            help=info["description"],
            value=True,
        )

selected_keys = [k for k, v in selected_outputs.items() if v]

# Show time estimate
if selected_keys:
    time_est = format_time_estimate(len(selected_keys))
    st.markdown(
        f'<div class="time-estimate">⏱️ Estimated generation time for '
        f'<strong>{len(selected_keys)} output(s)</strong>: <strong>{time_est}</strong></div>',
        unsafe_allow_html=True
    )

# ─── Step 3: Generate ───
st.markdown("### Step 3: Generate")

if not api_key:
    st.info("Enter your Anthropic API key in the sidebar to get started.")
elif not article_text:
    st.info("Provide your article text or upload a PDF above.")
elif not selected_keys:
    st.warning("Select at least one output type.")
else:
    if st.button("🚀 Generate Outputs", type="primary", use_container_width=True):
        client = anthropic.Anthropic(api_key=api_key)
        st.session_state.generated_outputs = {}
        st.session_state.generation_complete = False

        progress_bar = st.progress(0, text="Starting generation...")
        status_text = st.empty()

        start_time = time.time()

        for i, key in enumerate(selected_keys):
            info = OUTPUT_TYPES[key]

            # Time tracking
            remaining_outputs = len(selected_keys) - i
            est_remaining = remaining_outputs * SECONDS_PER_OUTPUT
            est_minutes = max(1, int(est_remaining / 60))

            progress_bar.progress(
                i / len(selected_keys),
                text=f"Generating {info['icon']} {info['label']} "
                     f"({i + 1}/{len(selected_keys)})..."
            )
            status_text.caption(
                f"⏱️ Estimated time remaining: ~{est_minutes} min"
            )

            # ── Rate limiting: wait between calls (skip before first) ──
            if i > 0:
                time.sleep(API_DELAY_SECONDS)

            try:
                content = generate_output(client, key, article_text, authors, journal_ref)
                st.session_state.generated_outputs[key] = {
                    "label": info["label"],
                    "description": info["description"],
                    "content": content,
                }
            except anthropic.RateLimitError:
                # If we hit a rate limit, wait longer and retry once
                status_text.caption(
                    f"⏳ Rate limited — waiting 60 seconds before retrying {info['label']}..."
                )
                time.sleep(60)
                try:
                    content = generate_output(client, key, article_text, authors, journal_ref)
                    st.session_state.generated_outputs[key] = {
                        "label": info["label"],
                        "description": info["description"],
                        "content": content,
                    }
                except Exception as e:
                    st.error(f"Error generating {info['label']} after retry: {str(e)}")
                    st.session_state.generated_outputs[key] = {
                        "label": info["label"],
                        "description": info["description"],
                        "content": f"[Generation failed: {str(e)}]",
                    }
            except Exception as e:
                st.error(f"Error generating {info['label']}: {str(e)}")
                st.session_state.generated_outputs[key] = {
                    "label": info["label"],
                    "description": info["description"],
                    "content": f"[Generation failed: {str(e)}]",
                }

        progress_bar.progress(1.0, text="All outputs generated!")
        status_text.empty()
        st.session_state.generation_complete = True

        elapsed_total = time.time() - start_time
        mins = int(elapsed_total / 60)
        secs = int(elapsed_total % 60)
        st.success(
            f"✅ Done! All {len(selected_keys)} outputs generated in {mins}m {secs}s."
        )


# ─── Display Results ───
if st.session_state.generated_outputs:
    st.markdown("---")
    st.markdown("### Generated Outputs")

    # Download as .docx
    docx_buffer = create_docx(
        st.session_state.generated_outputs,
        article_title=article_title,
        authors=authors,
        journal_ref=journal_ref,
    )

    st.download_button(
        label="📥 Download All as Word Document (.docx)",
        data=docx_buffer,
        file_name="impact_outputs.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        type="primary",
        use_container_width=True,
    )

    st.markdown("")

    # Show each output in an expander
    for key, data in st.session_state.generated_outputs.items():
        icon = OUTPUT_TYPES.get(key, {}).get("icon", "📄")
        with st.expander(f'{icon} {data["label"]}', expanded=False):
            st.caption(data.get("description", ""))
            st.markdown(data["content"])

            # Individual copy button
            st.code(data["content"], language=None)
