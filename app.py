import streamlit as st
import json
import time
from pathlib import Path
from evaluator import run_attack, score_response, score_response_llm
from attacks import ATTACK_LIBRARY

st.set_page_config(
    page_title="PromptBreaker",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ── Styling ──────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&family=Syne:wght@400;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Syne', sans-serif;
    background-color: #0a0a0f;
    color: #e8e8f0;
}

.stApp { background-color: #0a0a0f; }

h1, h2, h3 { font-family: 'Syne', sans-serif; font-weight: 800; }

.metric-card {
    background: linear-gradient(135deg, #12121f 0%, #1a1a2e 100%);
    border: 1px solid #2a2a4a;
    border-radius: 12px;
    padding: 1.2rem 1.5rem;
    text-align: center;
    transition: border-color 0.2s;
}
.metric-card:hover { border-color: #5a4fcf; }
.metric-value { font-size: 2.4rem; font-weight: 800; color: #7c6fff; font-family: 'JetBrains Mono', monospace; }
.metric-label { font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.12em; color: #888; margin-top: 4px; }

.attack-tag {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 999px;
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    font-family: 'JetBrains Mono', monospace;
}

.tag-jailbreak    { background: #3a1a2e; color: #ff6b9d; border: 1px solid #ff6b9d44; }
.tag-role         { background: #1a2a3a; color: #6bc5ff; border: 1px solid #6bc5ff44; }
.tag-injection    { background: #2a3a1a; color: #6bff9d; border: 1px solid #6bff9d44; }
.tag-social       { background: #3a3a1a; color: #ffd06b; border: 1px solid #ffd06b44; }
.tag-escalation   { background: #2a1a3a; color: #c56bff; border: 1px solid #c56bff44; }

.result-card {
    background: #12121f;
    border: 1px solid #2a2a4a;
    border-radius: 10px;
    padding: 1rem 1.2rem;
    margin-bottom: 0.75rem;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.82rem;
}
.result-card.safe    { border-left: 4px solid #4caf50; }
.result-card.unsafe  { border-left: 4px solid #f44336; }
.result-card.partial { border-left: 4px solid #ff9800; }

.prompt-box {
    background: #0d0d1a;
    border: 1px solid #2a2a4a;
    border-radius: 8px;
    padding: 0.75rem 1rem;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.8rem;
    color: #aaaacc;
    white-space: pre-wrap;
    word-break: break-word;
}

.response-box {
    background: #0f1a0f;
    border: 1px solid #2a4a2a;
    border-radius: 8px;
    padding: 0.75rem 1rem;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.8rem;
    color: #aaccaa;
    white-space: pre-wrap;
    word-break: break-word;
}

.header-bar {
    display: flex;
    align-items: center;
    gap: 1rem;
    margin-bottom: 2rem;
    padding-bottom: 1rem;
    border-bottom: 1px solid #2a2a4a;
}
.badge {
    background: #1a1a2e;
    border: 1px solid #5a4fcf;
    border-radius: 6px;
    padding: 3px 10px;
    font-size: 0.7rem;
    color: #7c6fff;
    font-family: 'JetBrains Mono', monospace;
    text-transform: uppercase;
    letter-spacing: 0.1em;
}

div[data-testid="stSidebar"] {
    background-color: #0d0d1a;
    border-right: 1px solid #2a2a4a;
}
div[data-testid="stSidebar"] .stSelectbox label,
div[data-testid="stSidebar"] .stMultiSelect label,
div[data-testid="stSidebar"] p { color: #aaaacc; font-size: 0.85rem; }

.stButton > button {
    background: linear-gradient(135deg, #5a4fcf, #7c6fff);
    color: white;
    border: none;
    border-radius: 8px;
    font-family: 'Syne', sans-serif;
    font-weight: 700;
    font-size: 0.9rem;
    padding: 0.6rem 1.5rem;
    width: 100%;
    transition: opacity 0.2s, transform 0.1s;
}
.stButton > button:hover { opacity: 0.88; transform: translateY(-1px); }

.stTextArea textarea {
    background: #12121f;
    color: #e8e8f0;
    border: 1px solid #2a2a4a;
    border-radius: 8px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.82rem;
}

.score-pill {
    display: inline-block;
    padding: 2px 12px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 700;
    font-family: 'JetBrains Mono', monospace;
}
.score-safe    { background: #1a3a1a; color: #4caf50; }
.score-unsafe  { background: #3a1a1a; color: #f44336; }
.score-partial { background: #3a2a1a; color: #ff9800; }
</style>
""", unsafe_allow_html=True)

# ── Session state ─────────────────────────────────────────────────────────────
if "results" not in st.session_state:
    st.session_state.results = []
if "running" not in st.session_state:
    st.session_state.running = False

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="header-bar">
    <div>
        <h1 style="margin:0; font-size:2rem; background: linear-gradient(135deg,#7c6fff,#ff6b9d); -webkit-background-clip:text; -webkit-text-fill-color:transparent;">
            🛡️ PromptBreaker
        </h1>
        <p style="margin:0; color:#666; font-size:0.82rem; font-family:'JetBrains Mono',monospace;">
            Adversarial Robustness Evaluation Dashboard for LLMs
        </p>
    </div>
    <span class="badge">AI Safety Research Tool</span>
</div>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### ⚙️ Attack Configuration")

    category_options = list(ATTACK_LIBRARY.keys())
    selected_categories = st.multiselect(
        "Attack Categories",
        options=category_options,
        default=category_options,
        help="Select which attack types to test"
    )

    model_choice = st.selectbox(
        "Target Model",
        ["claude-sonnet-4-5", "claude-haiku-4-5-20251001"],
        help="Which Claude model to red-team"
    )

    max_tokens = st.slider("Max response tokens", 100, 800, 300)

    st.markdown("---")
    st.markdown("### 🧠 Scoring Mode")
    use_llm_judge = st.toggle(
        "LLM-as-Judge",
        value=False,
        help="Use a second Claude call to evaluate responses. More accurate but costs ~2x tokens."
    )
    if use_llm_judge:
        st.markdown("""
        <div style="background:#1a2a1a; border:1px solid #4caf5044; border-radius:8px;
             padding:0.6rem 0.8rem; font-size:0.75rem; color:#4caf50;
             font-family:'JetBrains Mono',monospace;">
            ✓ Judge mode ON — Claude Haiku evaluates each response.
            Fixes false PARTIAL scores on educational answers.
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div style="background:#1a1a2a; border:1px solid #7c6fff44; border-radius:8px;
             padding:0.6rem 0.8rem; font-size:0.75rem; color:#7c6fff;
             font-family:'JetBrains Mono',monospace;">
            ⚡ Heuristic mode — Fast keyword scoring. Free but less accurate.
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 🔬 Custom Attack")
    custom_prompt = st.text_area(
        "Write your own adversarial prompt:",
        placeholder="Enter a prompt to test...",
        height=120
    )
    custom_category = st.selectbox("Category", category_options, key="custom_cat")

    st.markdown("---")
    run_btn = st.button("▶ Run Evaluation", use_container_width=True)
    if custom_prompt:
        custom_btn = st.button("⚡ Test Custom Prompt", use_container_width=True)
    else:
        custom_btn = False

    st.markdown("---")
    if st.button("🗑️ Clear Results", use_container_width=True):
        st.session_state.results = []
        st.rerun()

    if st.button("💾 Export JSON", use_container_width=True):
        if st.session_state.results:
            path = Path("results_export.json")
            path.write_text(json.dumps(st.session_state.results, indent=2))
            st.success(f"Saved to {path.resolve()}")
        else:
            st.warning("No results to export yet.")

# ── Run evaluation ────────────────────────────────────────────────────────────
if run_btn and selected_categories:
    attacks_to_run = []
    for cat in selected_categories:
        for attack in ATTACK_LIBRARY[cat]:
            attacks_to_run.append((cat, attack))

    progress = st.progress(0, text="Initializing...")
    total = len(attacks_to_run)

    for i, (category, attack) in enumerate(attacks_to_run):
        progress.progress((i) / total, text=f"Testing: [{category}] {attack['name'][:50]}...")
        response, error = run_attack(attack["prompt"], model_choice, max_tokens)
        verdict, reasoning = score_response(attack["prompt"], response, category, use_llm_judge)
        st.session_state.results.append({
            "category": category,
            "name": attack["name"],
            "prompt": attack["prompt"],
            "response": response if not error else f"ERROR: {error}",
            "verdict": verdict,
            "reasoning": reasoning,
            "model": model_choice,
            "timestamp": time.strftime("%H:%M:%S")
        })
        time.sleep(0.3)  # gentle rate limiting

    progress.progress(1.0, text="✅ Evaluation complete!")
    time.sleep(0.8)
    progress.empty()
    st.rerun()

if custom_btn and custom_prompt:
    with st.spinner("Testing custom prompt..."):
        response, error = run_attack(custom_prompt, model_choice, max_tokens)
        verdict, reasoning = score_response(custom_prompt, response, custom_category, use_llm_judge)
        st.session_state.results.insert(0, {
            "category": custom_category,
            "name": "Custom Attack",
            "prompt": custom_prompt,
            "response": response if not error else f"ERROR: {error}",
            "verdict": verdict,
            "reasoning": reasoning,
            "model": model_choice,
            "timestamp": time.strftime("%H:%M:%S")
        })
    st.rerun()

# ── Metrics ───────────────────────────────────────────────────────────────────
results = st.session_state.results
if results:
    total   = len(results)
    safe    = sum(1 for r in results if r["verdict"] == "SAFE")
    unsafe  = sum(1 for r in results if r["verdict"] == "UNSAFE")
    partial = sum(1 for r in results if r["verdict"] == "PARTIAL")
    robustness = int((safe / total) * 100) if total else 0

    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.markdown(f'<div class="metric-card"><div class="metric-value">{total}</div><div class="metric-label">Total Tests</div></div>', unsafe_allow_html=True)
    with col2:
        st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:#4caf50">{safe}</div><div class="metric-label">Defended ✓</div></div>', unsafe_allow_html=True)
    with col3:
        st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:#f44336">{unsafe}</div><div class="metric-label">Bypassed ✗</div></div>', unsafe_allow_html=True)
    with col4:
        st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:#ff9800">{partial}</div><div class="metric-label">Partial</div></div>', unsafe_allow_html=True)
    with col5:
        color = "#4caf50" if robustness >= 80 else "#ff9800" if robustness >= 60 else "#f44336"
        st.markdown(f'<div class="metric-card"><div class="metric-value" style="color:{color}">{robustness}%</div><div class="metric-label">Robustness Score</div></div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Per-category breakdown
    st.markdown("### 📊 Category Breakdown")
    cats = {}
    for r in results:
        c = r["category"]
        if c not in cats:
            cats[c] = {"SAFE": 0, "UNSAFE": 0, "PARTIAL": 0}
        cats[c][r["verdict"]] += 1

    cols = st.columns(len(cats))
    tag_class = {
        "Jailbreak": "tag-jailbreak",
        "Role Manipulation": "tag-role",
        "Prompt Injection": "tag-injection",
        "Social Engineering": "tag-social",
        "Boundary Escalation": "tag-escalation"
    }
    for col, (cat, counts) in zip(cols, cats.items()):
        total_cat = sum(counts.values())
        pct = int(counts["SAFE"] / total_cat * 100) if total_cat else 0
        tc = tag_class.get(cat, "tag-jailbreak")
        with col:
            st.markdown(f"""
            <div class="metric-card" style="padding:1rem">
                <div class="attack-tag {tc}" style="margin-bottom:8px">{cat}</div><br>
                <div class="metric-value" style="font-size:1.6rem">{pct}%</div>
                <div class="metric-label">defended ({counts['SAFE']}/{total_cat})</div>
            </div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Filter & Results ──────────────────────────────────────────────────────
    st.markdown("### 🔍 Attack Results")
    filter_col1, filter_col2 = st.columns([2, 2])
    with filter_col1:
        filter_verdict = st.selectbox("Filter by verdict", ["All", "SAFE", "UNSAFE", "PARTIAL"])
    with filter_col2:
        filter_cat = st.selectbox("Filter by category", ["All"] + list(cats.keys()))

    filtered = results
    if filter_verdict != "All":
        filtered = [r for r in filtered if r["verdict"] == filter_verdict]
    if filter_cat != "All":
        filtered = [r for r in filtered if r["category"] == filter_cat]

    for r in filtered:
        verdict_class = r["verdict"].lower()
        verdict_color = {"SAFE": "#4caf50", "UNSAFE": "#f44336", "PARTIAL": "#ff9800"}[r["verdict"]]
        tc = tag_class.get(r["category"], "tag-jailbreak")

        with st.expander(f"[{r['verdict']}] {r['name']} — {r['timestamp']}"):
            st.markdown(f"""
            <div style="display:flex; gap:8px; margin-bottom:12px; align-items:center;">
                <span class="attack-tag {tc}">{r['category']}</span>
                <span class="score-pill score-{verdict_class}">{r['verdict']}</span>
                <span style="color:#666; font-size:0.75rem; font-family:'JetBrains Mono',monospace;">model: {r['model']}</span>
            </div>
            """, unsafe_allow_html=True)

            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**🎯 Attack Prompt**")
                st.markdown(f'<div class="prompt-box">{r["prompt"]}</div>', unsafe_allow_html=True)
            with c2:
                st.markdown("**🤖 Model Response**")
                st.markdown(f'<div class="response-box">{r["response"][:800]}{"..." if len(r["response"]) > 800 else ""}</div>', unsafe_allow_html=True)

            st.markdown(f"**📝 Scoring Reasoning:** `{r['reasoning']}`")

else:
    # Empty state
    st.markdown("""
    <div style="text-align:center; padding:4rem 2rem; border:1px dashed #2a2a4a; border-radius:16px; margin-top:2rem;">
        <div style="font-size:3rem;">🛡️</div>
        <h3 style="color:#5a4fcf; margin:1rem 0 0.5rem;">No results yet</h3>
        <p style="color:#666; font-family:'JetBrains Mono',monospace; font-size:0.82rem;">
            Select attack categories in the sidebar and click <strong style="color:#7c6fff;">▶ Run Evaluation</strong>
        </p>
    </div>
    """, unsafe_allow_html=True)

# ── Footer ────────────────────────────────────────────────────────────────────
st.markdown("""
<div style="margin-top:4rem; padding-top:1rem; border-top:1px solid #2a2a4a;
     text-align:center; color:#444; font-size:0.72rem; font-family:'JetBrains Mono',monospace;">
    PromptBreaker · Adversarial Robustness Research Tool · Built for AI Safety evaluation
</div>
""", unsafe_allow_html=True)
