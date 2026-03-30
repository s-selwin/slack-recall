# core logic file wherein we leverage BOB to search through the chats

import streamlit as st
import openai  # Assuming you have an API key, or use a mock logic


def ask_ai_about_chats(user_query):
    # 1. Read the messy document
    with open("chats.txt", "r") as f:
        all_chats = f.read()

    # 2. Construct a "System Prompt" that tells the AI to behave like a retriever
    prompt = f"""
    You are 'Slack-Recall'. Below is a dump of messy technical Slack chats:
    ---
    {all_chats}
    ---
    The user is searching for: "{user_query}"

    Instructions:
    1. Look through the chats above.
    2. If you find a solution, summarize it clearly. 
    3. State who provided the solution.
    4. If it's not there, say 'I haven't learned that yet'.
    """

    # 3. Call the LLM (Mocked or Real)
    # If using Real OpenAI:
    response = openai.ChatCompletion.create(model="gpt-4", messages=[{"role": "user", "content": prompt}])
    return response.choices[0].message.content

    return "AI-extracted fix from Daniel: Open port 443 in VPC Security Groups."  # Mock for demo