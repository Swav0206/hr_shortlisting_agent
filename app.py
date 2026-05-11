"""
app.py — Streamlit UI for the HR Resume Shortlisting Agent.

Run with: streamlit run app.py
"""

import os
import json
import tempfile
import streamlit as st
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

from pipeline import run_pipeline, apply_override
from utils.report_generator import generate_report

# ── Page config ────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="HR Shortlisting Agent",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ─────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
        color: white;
        padding: 2rem;
        border-radius: 12px;
        margin-bottom: 2rem;
        text-align: center;
    }
    .metric-card {
        background: white;
        padding: 1rem;
        border-radius: 10px;
        border: 1px solid #e0dff5;
        text-align: center;
    }
    .hire-badge   { background:#EAF3DE; color:#1D9E75; padding:4px 12px; border-radius:20px; font-weight:bold; }
    .maybe-badge  { background:#FAEEDA; color:#BA7517; padding:4px 12px; border-radius:20px; font-weight:bold; }
    .nohire-badge { background:#FCEBEB; color:#A32D2D; padding:4px 12px; border-radius:20px; font-weight:bold; }
    .score-bar-bg { background:#e9ecef; border-radius:10px; height:10px; }
    .score-bar    { background:#533AB7; border-radius:10px; height:10px; }
</style>
""", unsafe_allow_html=True)

# ── Header ─────────────────────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
    <h1>🤖 HR Resume Shortlisting Agent</h1>
    <p style="margin:0;opacity:0.8">Powered by Claude · Upload a JD and resumes to get an AI-ranked shortlist in seconds</p>
</div>
""", unsafe_allow_html=True)

# ── Sidebar — inputs ───────────────────────────────────────────────────────
with st.sidebar:
    st.header("⚙️ Configuration")

    api_key = st.text_input(
        "Groq API Key (FREE)",
        type="password",
        value=os.environ.get("GROQ_API_KEY", ""),
        help="Get your FREE key at: https://console.groq.com — no credit card needed!",
    )
    if api_key:
        os.environ["GROQ_API_KEY"] = api_key

    st.divider()
    st.subheader("📋 Job Description")
    jd_input_method = st.radio("Input method", ["Paste text", "Upload file"])

    jd_text = ""
    if jd_input_method == "Paste text":
        jd_text = st.text_area(
            "Paste JD here",
            height=200,
            placeholder="We are looking for a Senior Python Engineer with 5+ years experience..."
        )
    else:
        jd_file = st.file_uploader("Upload JD (PDF or TXT)", type=["pdf", "txt"])
        if jd_file:
            if jd_file.type == "application/pdf":
                import pdfplumber, io
                with pdfplumber.open(io.BytesIO(jd_file.read())) as pdf:
                    jd_text = "\n".join(p.extract_text() or "" for p in pdf.pages)
            else:
                jd_text = jd_file.read().decode("utf-8")

    st.divider()
    st.subheader("📄 Resume Files")
    resume_files = st.file_uploader(
        "Upload resumes (PDF or DOCX)",
        type=["pdf", "docx"],
        accept_multiple_files=True,
    )
    linkedin_files = st.file_uploader(
        "Or upload LinkedIn exports (JSON)",
        type=["json"],
        accept_multiple_files=True,
    )

    st.divider()
    run_btn = st.button("🚀 Run Shortlisting Agent", use_container_width=True, type="primary")

# ── Session state ──────────────────────────────────────────────────────────
if "jd" not in st.session_state:
    st.session_state.jd = None
if "scorecards" not in st.session_state:
    st.session_state.scorecards = []

# ── Main run ───────────────────────────────────────────────────────────────
if run_btn:
    if not api_key:
        st.error("Please enter your Groq API key in the sidebar. Get one free at https://console.groq.com")
        st.stop()
    if not jd_text.strip():
        st.error("Please provide a Job Description.")
        st.stop()
    all_uploads = (resume_files or []) + (linkedin_files or [])
    if not all_uploads:
        st.error("Please upload at least one resume or LinkedIn profile.")
        st.stop()

    # Save uploaded files to temp directory
    tmp_dir = tempfile.mkdtemp()
    saved_paths = []
    for uf in all_uploads:
        path = os.path.join(tmp_dir, uf.name)
        with open(path, "wb") as f:
            f.write(uf.getbuffer())
        saved_paths.append(path)

    # Progress tracking
    progress_bar = st.progress(0, text="Starting agent...")
    status_text = st.empty()

    def update_progress(step: str, pct: float):
        progress_bar.progress(pct, text=step)
        status_text.text(step)

    with st.spinner("Agent running..."):
        try:
            jd, scorecards = run_pipeline(
                jd_text=jd_text,
                resume_files=saved_paths,
                progress_callback=update_progress,
            )
            st.session_state.jd = jd
            st.session_state.scorecards = scorecards
            progress_bar.progress(1.0, text="✅ Complete!")
            status_text.empty()
        except Exception as e:
            st.error(f"Agent error: {e}")
            st.stop()

# ── Results ────────────────────────────────────────────────────────────────
if st.session_state.scorecards:
    jd = st.session_state.jd
    scorecards = st.session_state.scorecards

    st.success(f"✅ Evaluated {len(scorecards)} candidates for **{jd.title}**")

    # KPI row
    hires  = sum(1 for s in scorecards if s.recommendation == "hire")
    maybes = sum(1 for s in scorecards if s.recommendation == "maybe")
    nohires = sum(1 for s in scorecards if s.recommendation == "no-hire")
    avg_score = sum(s.weighted_total for s in scorecards) / len(scorecards)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("✅ Hire",    hires)
    k2.metric("🟡 Maybe",   maybes)
    k3.metric("❌ No-Hire", nohires)
    k4.metric("📊 Avg Score", f"{avg_score:.2f}/10")

    st.divider()

    # Skill Gap Analysis Panel
    all_candidate_skills = set()
    for sc in scorecards:
        for skill in sc.candidate_skills:
            all_candidate_skills.add(skill.lower().strip())

    missing_in_all = []
    for req_skill in jd.required_skills:
        if req_skill.lower().strip() not in all_candidate_skills:
            missing_in_all.append(req_skill)

    if missing_in_all:
        st.warning(f"🔍 **Skill Gap Alert:** The following required skills were not found in ANY candidate: {', '.join(missing_in_all)}")
        st.caption("Consider relaxing requirements or expanding sourcing for these skills.")
        st.divider()

    # ── Tabs: Ranking | Details | JD | Override | Download ────────────────
    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        ["🏆 Ranking", "📋 Detailed Scorecards", "📌 JD Analysis", "✏️ HR Override", "📥 Download Report"]
    )

    # TAB 1: Ranking table
    with tab1:
        st.subheader("Candidate Ranking")
        import pandas as pd
        rows = []
        for i, sc in enumerate(scorecards, 1):
            badge = {"hire": "✅ HIRE", "maybe": "🟡 MAYBE", "no-hire": "❌ NO-HIRE"}.get(sc.recommendation, sc.recommendation)
            rows.append({
                "Rank": i,
                "Candidate": sc.candidate_name,
                "File": sc.file_name,
                "Score / 10": sc.weighted_total,
                "Recommendation": badge,
                "Override": "⚠️ Yes" if sc.override_applied else "—",
            })
        df = pd.DataFrame(rows)
        st.dataframe(df, use_container_width=True, hide_index=True)

        # Comparison Radar Chart
        if len(scorecards) > 0:
            st.divider()
            st.subheader("Top Candidates Comparison")
            import plotly.graph_objects as go
            fig = go.Figure()
            for sc in scorecards[:3]:
                fig.add_trace(go.Scatterpolar(
                    r=[d.score for d in sc.scores],
                    theta=[d.dimension for d in sc.scores],
                    fill='toself',
                    name=sc.candidate_name
                ))
            fig.update_layout(
                polar=dict(radialaxis=dict(visible=True, range=[0, 10])),
                showlegend=True
            )
            st.plotly_chart(fig, use_container_width=True)

    # TAB 2: Detailed cards
    with tab2:
        for i, sc in enumerate(scorecards, 1):
            rec_emoji = {"hire": "✅", "maybe": "🟡", "no-hire": "❌"}.get(sc.recommendation, "")
            with st.expander(f"#{i} {sc.candidate_name} — {sc.weighted_total:.2f}/10 {rec_emoji}", expanded=(i==1)):
                st.write(f"**Overall:** {sc.overall_summary}")
                st.write(f"**Recommendation:** {rec_emoji} {sc.recommendation.upper()}")
                
                # Show confidence score
                conf_color = "green" if "High" in sc.confidence_score else "orange" if "Medium" in sc.confidence_score else "red"
                st.markdown(f"**AI Confidence:** :{conf_color}[{sc.confidence_score}]")
                
                if sc.override_applied:
                    st.warning(f"⚠️ Override by {sc.override_by}: {sc.override_reason}")
                
                # Show bias flags
                if sc.bias_flags:
                    for flag in sc.bias_flags:
                        st.error(flag)
                        
                st.write("---")
                for ds in sc.scores:
                    col_a, col_b = st.columns([3, 1])
                    col_a.write(f"**{ds.dimension}** (weight: {int(ds.weight*100)}%)")
                    col_b.write(f"**{ds.score:.0f} / 10**")
                    st.progress(ds.score / 10)
                    st.caption(f"_{ds.justification}_")

    # TAB 3: JD Analysis
    with tab3:
        st.subheader("Parsed Job Requirements")
        col1, col2 = st.columns(2)
        with col1:
            st.write(f"**Title:** {jd.title}")
            st.write(f"**Domain:** {jd.domain}")
            st.write(f"**Seniority:** {jd.seniority}")
            st.write(f"**Min Experience:** {jd.min_experience_years} years")
            st.write(f"**Education:** {jd.education}")
        with col2:
            st.write("**Required Skills:**")
            st.write(", ".join(jd.required_skills) if jd.required_skills else "—")
            st.write("**Preferred Skills:**")
            st.write(", ".join(jd.preferred_skills) if jd.preferred_skills else "—")
            st.write("**Certifications:**")
            st.write(", ".join(jd.certifications) if jd.certifications else "—")

    # TAB 4: Human override
    with tab4:
        st.subheader("HR Score Override")
        st.info("Use this to adjust an AI score. All changes are logged for audit.")
        candidate_names = [sc.candidate_name for sc in scorecards]
        selected = st.selectbox("Select candidate to override", candidate_names)
        current = next(s for s in scorecards if s.candidate_name == selected)
        st.write(f"Current score: **{current.weighted_total:.2f}/10** | Recommendation: **{current.recommendation}**")
        new_score = st.slider("New score", 0.0, 10.0, float(current.weighted_total), 0.1)
        override_reason = st.text_input("Reason for override (mandatory)")
        override_by = st.text_input("Your name / role", value="HR Manager")
        if st.button("Apply Override"):
            if not override_reason.strip():
                st.error("Please provide a reason for the override.")
            else:
                updated = apply_override(
                    scorecards, selected, new_score, override_reason, override_by
                )
                st.session_state.scorecards = updated
                st.success(f"Override applied. {selected}'s score updated to {new_score:.2f}/10.")
                st.rerun()

    # TAB 5: Download
    with tab5:
        st.subheader("Download Shortlist Report")
        st.write("Generate a professional PDF report with all scorecards.")
        if st.button("📄 Generate PDF Report"):
            with st.spinner("Generating PDF..."):
                out_path = os.path.join(
                    tempfile.gettempdir(),
                    f"shortlist_{jd.title.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
                )
                generate_report(scorecards, jd, out_path)
                with open(out_path, "rb") as f:
                    st.download_button(
                        label="⬇️ Download PDF",
                        data=f.read(),
                        file_name=os.path.basename(out_path),
                        mime="application/pdf",
                    )

        st.divider()
        st.write("Or download raw JSON:")
        json_data = [sc.model_dump() for sc in scorecards]
        st.download_button(
            label="⬇️ Download JSON",
            data=json.dumps(json_data, indent=2),
            file_name="shortlist.json",
            mime="application/json",
        )

# ── Footer ─────────────────────────────────────────────────────────────────
st.divider()
st.caption("🔒 Powered by Groq + Llama 3 (FREE) · API key used only for this session · No data stored")
