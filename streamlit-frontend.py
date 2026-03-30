#using streamlit python package for quick web UI
#save below code as py file
#use "pip install streamlit" & "streamlit run <file_name>.py" to invoke UI

import streamlit as st

st.title("🚀 Slack-Recall: ODF Expert Brain")

# User Input
query = st.text_area("Paste OCP/ODF Log or Question:", "get_nodes_csr() timeout after 2400s")

if st.button("Search Collective Memory"):
    st.info("Searching past Slack threads...")
    # This is where your Vector Search logic goes
    st.success("Found 1 Relevant Solution from Petr Balogh (Oct 2025)")
    st.markdown("> 'The issue is caused by vSphere DHCP latency. Increase timeout in the yaml...'")

if st.button("Generate Troubleshooting Doc"):
    st.write("### New Confluence Draft:")
    st.code("Title: CSR Timeout Fix\nRoot Cause: vSphere Network Latency\nFix: Patch installer-config.yaml")