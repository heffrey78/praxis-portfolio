# Milvus Vector Store Plugin

This transform plugin converts text content into vector embeddings and stores them in a Milvus vector database for semantic search and retrieval.

## Features

- **Semantic Chunking**: Intelligently breaks text into chunks based on semantic meaning
- **Text Embedding**: Creates vector embeddings for each text chunk
- **Milvus Integration**: Stores embeddings in Milvus for efficient vector search
- **Artifact Storage**: Saves the vector store as an artifact for later use

## Usage

```python
from src.core.context import PipelineContext
from src.plugins.transform.vector_store.plugin import MilvusVectorStorePlugin

# Create plugin instance with configuration
plugin = MilvusVectorStorePlugin(config={
    "uri": "./milvus.db",  # For local Milvus Lite
    # Alternative: "uri": "http://localhost:19530" for Milvus server
    "embedding_model": "text-embedding-ada-002",
    "embedding_dimension": 1536,
    "chunk_size": 5000,
    "similarity_threshold": 0.5
})

# Create context with text content
context = PipelineContext()
context["text"] = "Your text content to vectorize..."

# Run the plugin
await plugin.run(context)

# Access results
collection_name = context["collection_name"]
chunk_count = context["chunk_count"]
vector_count = context["vector_count"]
artifact_path = context["artifact_path"]
```

## Dependencies

- `pymilvus`: For Milvus vector database operations
- `openai`: For generating embeddings
- `chonkie`: For semantic chunking

## Configuration Options

| Option | Description | Default |
|--------|-------------|---------|
| `uri` | URI for Milvus connection (local file or server address) | `./milvus.db` |
| `token` | Optional authentication token | `None` |
| `embedding_model` | Embedding model to use | `text-embedding-ada-002` |
| `embedding_dimension` | Dimension of embedding vectors | `1536` |
| `chunk_size` | Maximum size of each text chunk | `5000` |
| `similarity_threshold` | Threshold for determining chunk boundaries | `0.5` |
| `batch_size` | Batch size for processing chunks | `32` |
| `mock_mode` | Use mock data instead of real vector embeddings | `False` |

## Output

The plugin adds the following keys to the context:

- `collection_name`: Name of the created Milvus collection
- `chunk_count`: Number of text chunks created
- `vector_count`: Number of vectors stored in the collection
- `db_path`: Path to Milvus database file (for lite mode)
- `connection_details`: Connection details for the Milvus collection
- `artifact_path`: Path to the saved artifact
- `metadata`: Additional metadata about the vector store 