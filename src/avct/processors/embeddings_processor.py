"""Handles document embedding and retrieval for RAG functionality."""
from typing import List, Dict, Any, Optional
import json
import logging
from pathlib import Path
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

class EmbeddingsProcessor:
    """Processes documents for embeddings and handles retrieval."""
    
    def __init__(self, model_name: str = 'all-MiniLM-L6-v2'):
        """Initialize with specified embedding model."""
        self.model = SentenceTransformer(model_name)
        self.chunk_size = 512  # Adjust based on model's optimal input length
        
    def _chunk_text(self, text: str) -> List[str]:
        """Split text into chunks suitable for embedding."""
        sentences = text.split('.')
        chunks = []
        current_chunk = []
        current_length = 0
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
                
            sentence_length = len(sentence.split())
            
            if current_length + sentence_length > self.chunk_size:
                if current_chunk:
                    chunks.append(' '.join(current_chunk))
                current_chunk = [sentence]
                current_length = sentence_length
            else:
                current_chunk.append(sentence)
                current_length += sentence_length
        
        if current_chunk:
            chunks.append(' '.join(current_chunk))
            
        return chunks
    
    def process_folder(self, folder_path: Path) -> Dict[str, Any]:
        """Process all relevant files in a folder and generate embeddings."""
        try:
            embeddings_data = {
                'chunks': [],
                'embeddings': [],
                'metadata': []
            }
            
            # Process transcript if available
            transcript_path = folder_path / 'transcript.txt'
            if transcript_path.exists():
                with open(transcript_path, 'r') as f:
                    text = f.read()
                chunks = self._chunk_text(text)
                
                for chunk in chunks:
                    embedding = self.model.encode(chunk)
                    embeddings_data['chunks'].append(chunk)
                    embeddings_data['embeddings'].append(embedding)
                    embeddings_data['metadata'].append({
                        'source': 'transcript',
                        'type': 'text'
                    })
            
            # Process chapter summaries if available
            summaries_path = folder_path / 'chapter_summaries.json'
            if summaries_path.exists():
                with open(summaries_path, 'r') as f:
                    summaries = json.load(f)
                
                for summary in summaries:
                    chunks = self._chunk_text(summary['summary'])
                    for chunk in chunks:
                        embedding = self.model.encode(chunk)
                        embeddings_data['chunks'].append(chunk)
                        embeddings_data['embeddings'].append(embedding)
                        embeddings_data['metadata'].append({
                            'source': 'chapter_summary',
                            'type': 'summary',
                            'timestamp': summary.get('start', '')
                        })
            
            # Save embeddings
            embeddings_path = folder_path / 'embeddings.npz'
            np.savez(
                embeddings_path,
                chunks=embeddings_data['chunks'],
                embeddings=np.array(embeddings_data['embeddings']),
                metadata=embeddings_data['metadata']
            )
            
            logger.info(f"Generated {len(embeddings_data['chunks'])} embeddings for {folder_path}")
            return {
                'status': 'success',
                'num_chunks': len(embeddings_data['chunks'])
            }
            
        except Exception as e:
            logger.error(f"Failed to process folder {folder_path}: {str(e)}")
            return {
                'status': 'error',
                'error': str(e)
            }
    
    def retrieve_relevant_chunks(self, 
                               query: str, 
                               folder_path: Path,
                               top_k: int = 5) -> List[Dict[str, Any]]:
        """Retrieve most relevant chunks for a query."""
        try:
            # Load embeddings
            embeddings_path = folder_path / 'embeddings.npz'
            if not embeddings_path.exists():
                logger.warning(f"No embeddings found at {embeddings_path}")
                return []
                
            data = np.load(embeddings_path, allow_pickle=True)
            stored_embeddings = data['embeddings']
            chunks = data['chunks']
            metadata = data['metadata']
            
            # Generate query embedding
            query_embedding = self.model.encode(query)
            
            # Calculate similarities
            similarities = cosine_similarity(
                [query_embedding],
                stored_embeddings
            )[0]
            
            # Get top-k matches
            top_indices = np.argsort(similarities)[-top_k:][::-1]
            
            results = []
            for idx in top_indices:
                results.append({
                    'chunk': chunks[idx],
                    'similarity': float(similarities[idx]),
                    'metadata': metadata[idx]
                })
            
            return results
            
        except Exception as e:
            logger.error(f"Failed to retrieve chunks from {folder_path}: {str(e)}")
            return []
