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
    # Remove the '---output---' artifacts
    text = text.replace('---output---', '').strip()
    return text

# --- 2. BOB SHELL LOGIC ---
def call_bob_shell(user_query, slack_context):
    """
    Refined Bob Shell call with 'Synthesis' instructions to prevent
    duplicated facts in the final AI Expert Fix.
    """
    # This prompt tells the AI to act as an Editor, not just a parrot.
    prompt = f"""
    [Expert ODF Troubleshooter Mode]

    KNOWLEDGE SOURCE (Filtered Slack Threads):
    ---
    {slack_context}
    ---

    TASK:
    Based on the threads above, solve: "{user_query}"

    CRITICAL INSTRUCTIONS:
    1. DEDUPLICATION: If multiple messages discuss the same fix, merge them into one clear explanation. Do not repeat the same point.
    2. SUMMARIZATION: Provide a single, unified 'Root Cause' and 'Fix'.
    3. ATTRIBUTION: If multiple experts are mentioned, list them all in the 'Expert' section once.

    REQUIRED FORMAT:
    Root Cause: (One unified explanation)
    Fix/Resolution: (Step-by-step unique actions)
    Expert who solved it: (List of unique names)
    """

    try:
        # Use subprocess.run for more stable execution
        result = subprocess.run(
            ['bob', 'ask', prompt],
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout.strip()
    except Exception as e:
        return f"❌ System Error: {str(e)}"

# --- 3. THE UI ---
def run_app():
    st.set_page_config(page_title="Slack-Recall MVP", layout="wide", page_icon="🚀")

    # Custom CSS for "Chat Bubbles" and better visibility
    st.markdown("""
        <style>
        .slack-message {
            background-color: #f8f9fa;
            border-left: 5px solid #611f69; /* Slack Purple */
            padding: 15px;
            margin: 10px 0;
            border-radius: 8px;
            color: #1d1c1d;
            font-family: sans-serif;
            box-shadow: 2px 2px 5px rgba(0,0,0,0.05);
        }
        .user-header { font-weight: bold; color: #611f69; margin-bottom: 5px; }
        .relevance-badge { background-color: #e8f5e9; color: #2e7d32; padding: 2px 8px; border-radius: 10px; font-size: 0.8rem; }
        </style>
    """, unsafe_allow_html=True)

    st.title("🚀 Slack-Recall: The ODF Collective Brain")

    if os.path.exists("chats.txt"):
        with open("chats.txt", "r") as f:
            context_data = f.read()
    else:
        st.error("chats.txt missing!")
        return

    query = st.text_area("What OCP/ODF issue are you facing?", placeholder="e.g., AWS key deletion")

    col1, col2 = st.columns([2, 1])

    with col1:
        if st.button("🔍 Search Collective Memory"):
            if not query:
                st.warning("Please enter a query.")
            else:
                # 1. Semantic Search
                with st.spinner("🔍 Filtering chat.txt ..."):
                    relevant_context = search_slack_context(query, context_data, top_k=3)

                # --- NEW: VISUAL SLACK BUBBLES ---
                with st.expander("💬 View Source Slack Conversations", expanded=True):
                    # Split the context back into individual messages to style them
                    messages = relevant_context.split("---")
                    for msg in messages:
                        if msg.strip():
                            # Extract relevance score if present
                            score_match = re.search(r'\[Relevance: (.*?)\]', msg)
                            score = score_match.group(1) if score_match else "0.0"
                            clean_msg = re.sub(r'\[Relevance: .*?\]', '', msg).strip()

                            st.markdown(f"""
                                <div class="slack-message">
                                    <span class="relevance-badge">Match: {score}</span>
                                    <div style="margin-top:10px;">{clean_msg.replace('\n', '<br>')}</div>
                                </div>
                            """, unsafe_allow_html=True)


                            # 2. Bob Analysis
                            with st.spinner("🧠 AI is analyzing threads..."):
                                raw_answer = call_bob_shell(query, relevant_context)
                                answer = clean_bob_response(raw_answer)

                                st.success("Analysis Complete")
                                st.markdown("### 🧠 AI Expert Fix")

                                # Deduplication Logic for the UI
                                if "Root Cause:" in answer:
                                    # Improved regex to split precisely on the headers
                                    parts = re.split(r'(Root Cause:|Fix/Resolution:|Expert who solved it:)', answer)

                                    # Store shown content to prevent duplicates
                                    shown_sections = set()

                                    for i in range(1, len(parts), 2):
                                        label = parts[i].strip()
                                        content = parts[i + 1].strip() if i + 1 < len(parts) else ""

                                        # Create a unique key for this specific section
                                        section_key = f"{label}{content[:50]}"

                                        if section_key not in shown_sections and content:
                                            if "Root Cause" in label:
                                                st.error(f"**{label}** {content}")
                                            elif "Fix/Resolution" in label:
                                                st.success(f"**{label}** {content}")
                                            elif "Expert" in label:
                                                st.info(f"**{label}** {content}")

                                            shown_sections.add(section_key)
                                else:
                                    st.write(answer)

    with col2:
        # Show semantic search stats in sidebar/right col for transparency
        st.subheader("📊 Search Efficiency")
        original_size = len(context_data)
        # Re-run search for stats if button clicked (or use session state)
        if query:
            filtered_size = len(search_slack_context(query, context_data, top_k=3))
            reduction = (1 - filtered_size / original_size) * 100
            st.metric("Noise Filtered", f"{reduction:.1f}%")
            st.progress(reduction / 100)
            st.caption(f"Reduced {original_size} characters down to {filtered_size} core technical bytes.")

if __name__ == "__main__":
    run_app()