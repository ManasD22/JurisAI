"""
Pluggable search and retrieval service for JurisAI.

Combines live queries from Indian Kanoon (web scraping) with a local
Knowledge Base (KB). Features an optional semantic retrieval system using
SentenceTransformers + FAISS that activates automatically if the required
libraries are installed. Otherwise, defaults to a fast, zero-dependency keyword
matcher.
"""

from __future__ import annotations

import logging
from django.conf import settings
from chatbot.knowledge_base import KNOWLEDGE_BASE, match_entries

logger = logging.getLogger(__name__)

# Cache for semantic index to avoid re-encoding on every query
_semantic_model = None
_semantic_index = None
_indexed_entries = []


def _init_semantic_index():
    """Attempt to initialize the semantic index using faiss and sentence-transformers."""
    global _semantic_model, _semantic_index, _indexed_entries
    try:
        import numpy as np
        import faiss
        from sentence_transformers import SentenceTransformer

        logger.info("Initializing semantic retrieval index with sentence-transformers...")
        # Use a lightweight, fast model suitable for CPU execution
        _semantic_model = SentenceTransformer("all-MiniLM-L6-v2")
        
        # Prepare text for embedding
        _indexed_entries = KNOWLEDGE_BASE
        corpus = [
            f"Title: {e['title']}\nKeywords: {', '.join(e['keywords'])}\nContent: {e['answer']}"
            for e in _indexed_entries
        ]
        
        embeddings = _semantic_model.encode(corpus, convert_to_numpy=True)
        dimension = embeddings.shape[1]
        
        # Build L2 index
        _semantic_index = faiss.IndexFlatL2(dimension)
        _semantic_index.add(embeddings.astype("float32"))
        logger.info("Semantic index built successfully with %d entries.", len(_indexed_entries))
        return True
    except ImportError:
        logger.debug("Semantic retrieval libraries not installed. Using keyword search.")
        return False
    except Exception as exc:
        logger.error("Failed to build semantic index: %s", exc)
        return False


def retrieve_kb_entries(query: str, limit: int = 3) -> list[dict]:
    """
    Retrieve matching entries from the offline knowledge base.
    Attempts semantic search first; falls back to keyword matching.
    """
    global _semantic_index, _semantic_model, _indexed_entries

    if not query:
        return []

    # 1. Try semantic search if libraries are present
    if _semantic_index is None:
        _init_semantic_index()

    if _semantic_index is not None and _semantic_model is not None:
        try:
            import numpy as np
            # Encode query
            query_vector = _semantic_model.encode([query], convert_to_numpy=True).astype("float32")
            # Search
            k = min(limit, len(_indexed_entries))
            distances, indices = _semantic_index.search(query_vector, k)
            
            results = []
            for idx, dist in zip(indices[0], distances[0]):
                if idx < 0 or idx >= len(_indexed_entries):
                    continue
                # Higher distance means less similar, keep results under threshold (or all sorted)
                results.append(_indexed_entries[idx])
            
            logger.info("Semantic search matched %d entries for: %s", len(results), query[:40])
            return results
        except Exception as exc:
            logger.error("Semantic search runtime failed, falling back: %s", exc)

    # 2. Fallback to keyword matching
    logger.debug("Running fallback keyword search for: %s", query[:40])
    return match_entries(query)[:limit]
