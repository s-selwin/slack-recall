"""
Semantic Search Module for Slack-Recall (Optimized)
========================================
Enhanced with:
1. Noise Filtering: Removes CSS and Slack UI telemetry (huddle heights, split views).
2. De-duplication: Ensures unique message threads even if they rank highly multiple times.
3. Ranking Scorer: Improves signal-to-noise for the LLM.
"""

import warnings
import os
import re
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

# Suppress technical noise
warnings.filterwarnings('ignore')
os.environ['TRANSFORMERS_VERBOSITY'] = 'error'

class SemanticSearchEngine:
    def __init__(self, model_name='all-MiniLM-L6-v2'):
        print(f"🔄 Loading semantic search model: {model_name}...")
        self.model = SentenceTransformer(model_name)
        print("✅ Model loaded successfully!")

    def is_junk_line(self, line):
        """
        Filters out Slack UI metadata and CSS fragments identified in the logs.
        """
        junk_patterns = [
            r'--huddles',          # CSS variables
            r'WorkspaceHeight',    # UI Telemetry
            r'\{', r'\}',          # Braces/Code noise
            r'Open in split view', # UI buttons
            r'How was the audio',  # Slack feedback prompts
            r'video\?',            # Slack feedback prompts
            r'px;',                # CSS units
            r'huddle-workspace'    # Internal Slack tags
        ]
        return any(re.search(p, line, re.IGNORECASE) for p in junk_patterns)

    def parse_slack_messages(self, raw_text):
        """
        Parses chats.txt into chunks while stripping out non-human telemetry.
        """
        if not raw_text or raw_text.strip() == "":
            return []

        lines = raw_text.strip().split('\n')
        chunks = []
        current_chunk = []
        current_user = None

        for line in lines:
            # Detect user message header: "Username [Timestamp]"
            user_match = re.match(r'^(.+?)\s+\[\d{1,2}:\d{2}\s?[APM]{2}\]$', line.strip())

            if user_match:
                if current_chunk and current_user:
                    chunk_text = '\n'.join(current_chunk).strip()
                    if len(chunk_text) > 10: # Avoid empty or tiny chunks
                        chunks.append({'user': current_user, 'text': chunk_text})

                current_user = user_match.group(1).strip()
                current_chunk = [line]
            else:
                # Add line only if it's NOT junk/telemetry
                if current_user and not self.is_junk_line(line):
                    # Clean the line of extra white space or tabs
                    clean_line = line.strip()
                    if clean_line:
                        current_chunk.append(clean_line)

        # Add final chunk
        if current_chunk and current_user:
            chunks.append({'user': current_user, 'text': '\n'.join(current_chunk)})

        return chunks

    def get_top_k_context(self, query, raw_slack_text, k=3):
        """
        Main API: Returns the top K unique, relevant message threads.
        """
        chunks = self.parse_slack_messages(raw_slack_text)
        if not chunks:
            return ""

        # Vectorize
        texts = [c['text'] for c in chunks]
        embeddings = self.model.encode(texts, convert_to_numpy=True)
        query_embedding = self.model.encode([query], convert_to_numpy=True)

        # Calculate Similarity
        similarities = cosine_similarity(query_embedding, embeddings)[0]
        top_indices = np.argsort(similarities)[::-1] # Sort descending

        seen_content = set()
        unique_results = []

        for idx in top_indices:
            content = chunks[idx]['text']
            # De-duplication Logic: Ensure we don't show the same text twice
            # Using a simplified 'fingerprint' to catch near-duplicates
            fingerprint = re.sub(r'\s+', '', content.lower())[:100]

            if fingerprint not in seen_content:
                unique_results.append({
                    'text': content,
                    'score': float(similarities[idx])
                })
                seen_content.add(fingerprint)

            if len(unique_results) >= k:
                break

        # Format for Bob AI
        context_parts = []
        for res in unique_results:
            context_parts.append(f"[Relevance: {res['score']:.2f}]")
            context_parts.append(res['text'])
            context_parts.append("---")

        return '\n'.join(context_parts)

# Singleton Pattern
_engine = None

def search_slack_context(query, raw_slack_text, top_k=3):
    global _engine
    if _engine is None:
        _engine = SemanticSearchEngine()
    return _engine.get_top_k_context(query, raw_slack_text, k=top_k)