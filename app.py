import streamlit as st
import subprocess
import os
import re
from semantic_search import search_slack_context


# --- 1. CLEANING LOGIC ---
def clean_bob_response(text):
    """
    Strips out AI 'Chain of Thought' (<thinking>) and
    technical tool markers to show only the clean answer.
    """
    # Remove everything between <thinking> tags
    text = re.sub(r'<thinking>.*?</thinking>', '', text, flags=re.DOTALL)
    # Remove tool output markers like [using tool...]
    text = re.sub(r'\[using tool.*?\]', '', text)
    # Remove technical artifacts
    text = text.replace('---output---', '').strip()
    return text


# --- 2. BOB SHELL LOGIC ---
def call_bob_shell(user_query, slack_context):
    """
    Executes the IBM Bob Shell command-line interface.
    """
    # If context is provided separately, we wrap it. If it's already in the query, we don't.
    context_wrapper = f"KNOWLEDGE SOURCE:\n---\n{slack_context}\n---\n" if slack_context else ""

    prompt = f"""
    {context_wrapper}
    TASK: {user_query}
    """

    try:
        process = subprocess.Popen(
            ['bob', 'ask', prompt],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        stdout, stderr = process.communicate(timeout=90)
        return stdout.strip() if process.returncode == 0 else f"❌ Bob Error: {stderr}"
    except Exception as e:
        return f"❌ System Error: {str(e)}"


# --- 3. THE UI ---
def run_app():
    st.set_page_config(page_title="Slack-Recall MVP", layout="wide", page_icon="🚀")

    # --- SESSION STATE INITIALIZATION ---
    # Prevents UnboundLocalError across button clicks
    if 'relevant_context' not in st.session_state:
        st.session_state['relevant_context'] = ""
    if 'last_query' not in st.session_state:
        st.session_state['last_query'] = ""

    st.title("🚀 Slack-Recall: The ODF Collective Brain")

    if os.path.exists("chats.txt"):
        with open("chats.txt", "r") as f:
            context_data = f.read()
    else:
        st.error("chats.txt missing! Please upload history.")
        return

    query = st.text_area("What OCP/ODF issue are you facing?",
                         placeholder="Describe the error or paste a log snippet...")

    col1, col2 = st.columns([2, 1])

    with col1:
        if st.button("🔍 Search Collective Memory"):
            if not query:
                st.warning("Please enter a query first.")
            else:
                with st.spinner("🔍 Filtering technical noise..."):
                    # Save results to session state
                    st.session_state['relevant_context'] = search_slack_context(query, context_data, top_k=3)
                    st.session_state['last_query'] = query

                # --- ENHANCED SLACK CONVERSATION HIGHLIGHTING ---
                with st.expander("🎯 Relevant Context Found", expanded=True):
                    messages = st.session_state['relevant_context'].split("---")
                    for msg in messages:
                        if msg.strip():
                            score_match = re.search(r'\[Relevance:\s*(0\.\d+)\]', msg)
                            score = float(score_match.group(1)) if score_match else 0.0

                            clean_msg = re.sub(r'\[Relevance: .*?\]', '', msg).strip()
                            # Prep content outside f-string to avoid backslash errors
                            display_msg = clean_msg.replace('\n', '<br><div style="margin-top:8px;"></div>')

                            bg_color = "#e8f5e9" if score >= 0.90 else "#f8f9fa"
                            border_color = "#2e7d32" if score >= 0.90 else "#611f69"
                            badge = f"<span style='color:{border_color}; font-weight:bold;'>⭐ TOP MATCH</span>" if score >= 0.90 else "Relevant Thread"

                            st.markdown(f"""
                                <div style="background-color: {bg_color}; border-left: 5px solid {border_color}; 
                                            padding: 15px; border-radius: 8px; margin-bottom: 15px; color: #1d1c1d;">
                                    <div style="font-size: 0.8rem; margin-bottom: 5px;">{badge} (Score: {score})</div>
                                    {display_msg}
                                </div>
                            """, unsafe_allow_html=True)

                with st.spinner("🧠 AI Expert is analyzing..."):
                    analysis_prompt = f"""
                    [Expert ODF Troubleshooter Mode]
                    Based ONLY on the provided chats, what is the fix for: "{query}"?

                    REQUIRED FORMAT:
                    Root Cause: (One unified explanation)
                    Fix/Resolution: (Step-by-step unique actions)
                    Expert Who Solved It: (List of unique names)
                    """
                    raw_answer = call_bob_shell(analysis_prompt, st.session_state['relevant_context'])
                    answer = clean_bob_response(raw_answer)

                    st.success("Analysis Complete")
                    st.markdown("### 🧠 AI Expert Fix")

                    if "Root Cause:" in answer:
                        parts = re.split(r'(Root Cause:|Fix/Resolution:|Expert Who Solved It:)', answer,
                                         flags=re.IGNORECASE)
                        shown_keys = set()
                        for i in range(1, len(parts), 2):
                            label = parts[i].strip()
                            content = parts[i + 1].strip() if i + 1 < len(parts) else ""
                            if not content or content in shown_keys: continue
                            shown_keys.add(content)

                            if "Root Cause" in label:
                                st.error(f"**{label}** \n\n{content}")
                            elif "Fix/Resolution" in label:
                                st.success(f"**{label}** \n\n{content}")
                            else:
                                st.info(f"**{label}** \n\n{content}")
                    else:
                        st.write(answer)

    with col2:
        st.subheader("📊 Semantic Insights")
        if st.session_state['relevant_context']:
            original_size = len(context_data)
            filtered_size = len(st.session_state['relevant_context'])
            reduction = (1 - filtered_size / original_size) * 100
            st.metric("Noise Filtered", f"{reduction:.1f}%")
            st.progress(min(reduction / 100, 1.0))
            st.caption(f"Filtered {original_size} characters down to {filtered_size} bytes.")

        st.divider()
        if st.button("📄 Export as Troubleshooting Doc"):
            target_query = query if query else st.session_state['last_query']
            if not target_query:
                st.warning("Please search for an issue first.")
            else:
                with st.spinner("Drafting single-entry documentation..."):
                    if not st.session_state['relevant_context']:
                        st.session_state['relevant_context'] = search_slack_context(target_query, context_data, top_k=3)

                    # Synthesis Prompt to prevent duplicated entries in the doc
                    export_prompt = f"""
                    [Technical Wiki Mode]
                    Combine the following Slack threads into ONE unique troubleshooting guide for: "{target_query}"

                    SOURCE DATA:
                    {st.session_state['relevant_context']}

                    INSTRUCTIONS:
                    1. Merge all technical facts. Do not repeat headers or info.
                    2. Provide ONE cohesive Root Cause and ONE resolution list.
                    3. Format in clean Markdown.
                    """
                    doc_result = call_bob_shell(export_prompt, "")
                    st.success("Documentation Ready")
                    st.code(clean_bob_response(doc_result), language="markdown")


if __name__ == "__main__":
    run_app()