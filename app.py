"""
PREREQUISITES:
1.  System Requirements: Ensure 'bob-shell' is setup in your terminal.
2.  Python Dependencies: Run 'pip install -r requirements.txt' in your environment.
3.  Knowledge Base: Ensure a file named 'chats.txt' with sample slack discussions exists in this directory.

EXECUTION:
Run the following command in your terminal:
    python3 -m streamlit run app.py
"""

import warnings
import os

import streamlit as st
import subprocess
from semantic_search import search_slack_context

# --- 1. BOB SHELL LOGIC ---
def call_bob_shell(user_query, slack_context):
    """
    Executes the IBM Bob Shell command-line interface to perform inference.

    This function acts as the integration bridge between the local Python environment
    and the IBM Bob AI engine. It pipes unstructured Slack data and a specific
    technical query into the Bob Shell 'ask' command and captures the result.

    Args:
        user_query (str): The specific ODF/OCP error message or technical question.
        slack_context (str): The raw text data extracted from Slack conversations
                             to be used as the knowledge base for RAG (Retrieval-Augmented Generation).

    Returns:
        str: The AI-generated analysis of the issue, including root cause and resolution,
             or a detailed error message if the shell command fails.
    """
    # System prompt engineered to force Bob into a factual technical support role
    prompt = f"""
    [Expert ODF Troubleshooter Mode]
    The following are internal Slack conversations:
    ---
    {slack_context}
    ---
    Based ONLY on the chats above, what is the fix for this issue: "{user_query}"?

    Format the response with:
    - Root Cause
    - Fix/Resolution
    - Mention the expert who solved it.
    """
    
    # Print command info to console for debugging
    print("\n" + "="*80)
    print("🔧 BOB COMMAND DETAILS")
    print("="*80)
    print(f"Command: bob ask")
    print(f"Prompt Length: {len(prompt)} chars")
    print(f"Context Length: {len(slack_context)} chars")
    print(f"Full Command: bob ask '<prompt of {len(prompt)} chars>'")
    print("="*80 + "\n")
    
    try:
        # Popen is used to run 'bob ask' in non-interactive mode for automation
        process = subprocess.Popen(
            ['bob', 'ask', prompt],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        # 90s timeout accounts for potential internal network latency or large context sizes
        stdout, stderr = process.communicate(timeout=90)
        
        # Print result info to console
        print(f"Return Code: {process.returncode}")
        if stderr:
            print(f"Stderr: {stderr}")
        print("="*80 + "\n")
        
        return stdout.strip() if process.returncode == 0 else f"❌ Bob Error: {stderr}"
    except Exception as e:
        print(f"Error: {str(e)}")
        print("="*80 + "\n")
        return f"❌ System Error: {str(e)}"


# --- 2. FILE READER LOGIC ---
def get_local_chats():
    """
    Simulates real-time data ingestion by reading from a local text repository.

    In the production roadmap, this function is replaced by a live connection
    to the Slack Web API. For the MVP, it acts as the primary data source.

    Returns:
        str: The full content of 'chats.txt' as a single string.
    """
    if os.path.exists("chats.txt"):
        with open("chats.txt", "r") as f:
            return f.read()
    else:
        st.error("File 'chats.txt' not found! Please create it in the same folder.")
        return ""


# --- 3. THE UI ---
def run_app():
    """
    Initializes and renders the Streamlit web interface for Slack-Recall.

    This function sets up the dashboard layout, handles user input events,
    and displays the AI analysis results in real-time.
    """
    st.set_page_config(page_title="Slack-Recall MVP", layout="wide")
    st.title("🚀 Slack-Recall: The ODF Collective Brain")

    # Load data once to keep the session state efficient
    context_data = get_local_chats()

    # Sidebar: Used to demonstrate data transparency and the "RAG" context source
    with st.sidebar:
        st.header("📂 Knowledge Source")
        if st.checkbox("Show raw chats.txt"):
            st.text(context_data)
        st.info(f"Loaded {len(context_data.splitlines())} lines of history.")

    # Main Input Area
    query = st.text_area("What OCP/ODF issue are you facing?",
                         placeholder="e.g., compute-0 is stuck in get_nodes_csr")

    # Layout: Split screen to show retrieval and documentation side-by-side
    col1, col2 = st.columns(2)

    with col1:
        if st.button("🔍 Search Collective Memory"):
            if not query:
                st.warning("Please enter a query first.")
            else:
                with st.spinner("🔍 Finding relevant conversations..."):
                    # SEMANTIC SEARCH: Filter to top 3 most relevant threads
                    relevant_context = search_slack_context(query, context_data, top_k=3)
                
                # Show the filtered context that will be sent to Bob AI
                with st.expander("🎯 Relevant Context Found (Click to view)", expanded=False):
                    st.markdown("**These are the most relevant messages being sent to Bob AI:**")
                    st.text_area("Filtered Messages", relevant_context, height=300, disabled=True)
                    
                with st.spinner("🧠 Bob AI is analyzing..."):
                    answer = call_bob_shell(query, relevant_context)
                    st.success("Analysis Complete")
                    st.markdown("### 🧠 AI Expert Fix")
                    st.write(answer)
                    
                # Show context size comparison
                with st.expander("📊 Semantic Search Stats"):
                    original_size = len(context_data)
                    filtered_size = len(relevant_context)
                    reduction = (1 - filtered_size / original_size) * 100
                    st.metric("Context Reduction", f"{reduction:.1f}%")
                    st.metric("Original Size", f"{original_size} chars")
                    st.metric("Filtered Size", f"{filtered_size} chars")

    with col2:
        if st.button("📄 Export as Troubleshooting Doc"):
            if not query:
                st.warning("Please enter a query first.")
            else:
                # This demonstrates the 'Value Add' feature of auto-summarization
                with st.spinner("🔍 Finding relevant context..."):
                    relevant_context = search_slack_context(query, context_data, top_k=3)
                    
                st.info("📝 Generating professional documentation...")
                doc_prompt = f"Summarize this fix into a formal internal troubleshooting document: {query}"
                doc_result = call_bob_shell(doc_prompt, relevant_context)
                st.code(doc_result, language="markdown")

if __name__ == "__main__":
    run_app()