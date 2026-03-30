"""
Semantic Search Module for Slack-Recall
========================================
This module implements intelligent context retrieval using sentence embeddings
and cosine similarity to find the most relevant Slack conversations for a given query.

Author: Devidas Gaikwad
Purpose: Pre-filter Slack messages before sending to Bob AI to reduce token usage and improve accuracy
"""

import warnings
import os

# Suppress transformers warnings about optional dependencies
warnings.filterwarnings('ignore', category=FutureWarning)
warnings.filterwarnings('ignore', message='.*__path__.*')
os.environ['TRANSFORMERS_VERBOSITY'] = 'error'

from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
import re


class SemanticSearchEngine:
    """
    A semantic search engine that converts text into vector embeddings and finds similar content.
    
    Uses the 'all-MiniLM-L6-v2' model which is:
    - Fast (384-dimensional embeddings)
    - Accurate for semantic similarity tasks
    - Lightweight (~80MB model size)
    """
    
    def __init__(self, model_name='all-MiniLM-L6-v2'):
        """
        Initialize the semantic search engine with a pre-trained sentence transformer model.
        
        Args:
            model_name (str): Name of the sentence-transformers model to use
        """
        print(f"🔄 Loading semantic search model: {model_name}...")
        self.model = SentenceTransformer(model_name)
        print("✅ Model loaded successfully!")
        
    def parse_slack_messages(self, raw_text):
        """
        Parse raw Slack chat text into meaningful conversation chunks.
        
        Strategy: Group messages by user to maintain conversation context.
        Each chunk represents a complete thought or response from one person.
        
        Args:
            raw_text (str): Raw content from chats.txt
            
        Returns:
            list: List of message chunks with metadata
        """
        if not raw_text or raw_text.strip() == "":
            return []
        
        lines = raw_text.strip().split('\n')
        chunks = []
        current_chunk = []
        current_user = None
        
        for line in lines:
            # Detect user messages (format: "Username [timestamp]")
            user_match = re.match(r'^(.+?)\s+\[.+?\]$', line)
            
            if user_match:
                # New user detected - save previous chunk if exists
                if current_chunk and current_user:
                    chunk_text = '\n'.join(current_chunk)
                    chunks.append({
                        'user': current_user,
                        'text': chunk_text,
                        'line_count': len(current_chunk)
                    })
                
                # Start new chunk
                current_user = user_match.group(1).strip()
                current_chunk = [line]
            else:
                # Continue current chunk
                if current_chunk:
                    current_chunk.append(line)
        
        # Don't forget the last chunk
        if current_chunk and current_user:
            chunk_text = '\n'.join(current_chunk)
            chunks.append({
                'user': current_user,
                'text': chunk_text,
                'line_count': len(current_chunk)
            })
        
        return chunks
    
    def vectorize_messages(self, message_chunks):
        """
        Convert message chunks into vector embeddings.
        
        Each message is transformed into a 384-dimensional vector that captures
        its semantic meaning. Similar messages will have similar vectors.
        
        Args:
            message_chunks (list): List of message dictionaries from parse_slack_messages()
            
        Returns:
            numpy.ndarray: Matrix of embeddings (n_messages x 384)
        """
        if not message_chunks:
            return np.array([])
        
        # Extract just the text content for embedding
        texts = [chunk['text'] for chunk in message_chunks]
        
        # Generate embeddings using the sentence transformer model
        embeddings = self.model.encode(texts, convert_to_numpy=True)
        
        return embeddings
    
    def find_similar_threads(self, query, message_chunks, message_embeddings, top_k=3):
        """
        Find the most semantically similar message chunks to the user's query.
        
        Uses cosine similarity to measure how "close" the query is to each message
        in the high-dimensional embedding space.
        
        Args:
            query (str): User's search query
            message_chunks (list): Parsed message chunks
            message_embeddings (numpy.ndarray): Pre-computed embeddings of messages
            top_k (int): Number of top results to return
            
        Returns:
            list: Top K most similar message chunks with similarity scores
        """
        if not message_chunks or len(message_embeddings) == 0:
            return []
        
        # Convert query to embedding
        query_embedding = self.model.encode([query], convert_to_numpy=True)
        
        # Calculate cosine similarity between query and all messages
        similarities = cosine_similarity(query_embedding, message_embeddings)[0]
        
        # Get indices of top K most similar messages
        top_indices = np.argsort(similarities)[-top_k:][::-1]
        
        # Build result list with similarity scores
        results = []
        for idx in top_indices:
            results.append({
                'chunk': message_chunks[idx],
                'similarity_score': float(similarities[idx]),
                'rank': len(results) + 1
            })
        
        return results
    
    def get_top_k_context(self, query, raw_slack_text, k=3):
        """
        Main API function: Given a query and raw Slack text, return the top K most relevant chunks.
        
        This is the function that app.py will call to get filtered context for Bob AI.
        
        Args:
            query (str): User's technical question or error message
            raw_slack_text (str): Full content of chats.txt
            k (int): Number of relevant chunks to return (default: 3)
            
        Returns:
            str: Concatenated text of the top K most relevant message chunks
        """
        # Step 1: Parse messages
        chunks = self.parse_slack_messages(raw_slack_text)
        
        if not chunks:
            return raw_slack_text  # Fallback to full text if parsing fails
        
        # Step 2: Vectorize
        embeddings = self.vectorize_messages(chunks)
        
        # Step 3: Find similar
        results = self.find_similar_threads(query, chunks, embeddings, top_k=k)
        
        # Step 4: Combine top results into context string
        if not results:
            return raw_slack_text  # Fallback
        
        context_parts = []
        for result in results:
            context_parts.append(f"[Relevance: {result['similarity_score']:.2f}]")
            context_parts.append(result['chunk']['text'])
            context_parts.append("---")
        
        return '\n'.join(context_parts)


# Singleton instance for efficient reuse (model only loads once)
_search_engine = None

def get_search_engine():
    """
    Get or create the singleton semantic search engine instance.
    
    This ensures the model is only loaded once per application lifecycle,
    improving performance for subsequent searches.
    
    Returns:
        SemanticSearchEngine: The initialized search engine
    """
    global _search_engine
    if _search_engine is None:
        _search_engine = SemanticSearchEngine()
    return _search_engine


def search_slack_context(query, raw_slack_text, top_k=3):
    """
    Convenience function for quick semantic search.
    
    This is the simplest API for integration - just call this function
    from app.py instead of passing the full chats.txt to Bob AI.
    
    Args:
        query (str): User's question
        raw_slack_text (str): Full Slack chat history
        top_k (int): Number of relevant chunks to return
        
    Returns:
        str: Filtered context containing only the most relevant messages
    
    Example:
        >>> relevant_context = search_slack_context(
        ...     "Why is compute-0 stuck?",
        ...     full_chats_txt,
        ...     top_k=3
        ... )
        >>> answer = call_bob_shell(query, relevant_context)
    """
    print(f"QUERY: {query}")
    engine = get_search_engine()
    ret= engine.get_top_k_context(query, raw_slack_text, k=top_k)
    print(ret)
    return ret

# Made with Bob
