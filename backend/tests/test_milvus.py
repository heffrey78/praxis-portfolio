import os
import sys
from pathlib import Path

# Add the project root to the Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, project_root)

# Import Agno's Milvus
try:
    from agno.vectordb.milvus.milvus import Milvus
    print("Successfully imported Milvus from agno.vectordb.milvus.milvus")
except ImportError:
    try:
        from agno.vectordb.milvus import Milvus
        print("Successfully imported Milvus from agno.vectordb.milvus")
    except ImportError:
        try:
            from agno.vectordb import Milvus
            print("Successfully imported Milvus from agno.vectordb")
        except ImportError as e:
            print(f"Failed to import Milvus: {e}")
            sys.exit(1)

# Test loading a specific vector store
task_id = "34c36a14-1d14-41f0-8c7e-5e0587da7a73"
artifacts_dir = os.path.join(project_root, "artifacts")
task_dir = os.path.join(artifacts_dir, task_id)

print(f"Looking for Milvus DB files in task directory: {task_dir}")

# Find Milvus DB files
db_files = list(Path(task_dir).glob("milvus_*.db"))
db_files = [f for f in db_files if "mock" not in f.name]

if not db_files:
    print(f"No Milvus database files found for task_id: {task_id}")
    sys.exit(1)

# Use the first file found
db_path = db_files[0]

# Extract collection name from the DB file name
filename = db_path.stem  # Gets filename without extension
collection_name = filename.replace("milvus_", "")

print(f"Using collection name: {collection_name} from file: {db_path}")

try:
    # Create the Milvus vector store
    db_path_str = str(db_path)
    print(f"Creating Milvus vector store with URI: {db_path_str}")
    
    vector_store = Milvus(
        collection=collection_name,
        uri=db_path_str,
        search_params={"metric_type": "COSINE", "params": {"ef": 64}},
        dim=1536  # Default OpenAI embedding dimension
    )
    
    print(f"Successfully loaded vector store!")
    print(f"Vector store type: {type(vector_store).__name__}")
    print(f"Collection: {getattr(vector_store, 'collection', 'unknown')}")
    print(f"URI: {getattr(vector_store, 'uri', 'unknown')}")
    
    # Try to perform a simple vector search
    test_query = [0.1] * 1536  # Simple test vector
    
    print("\nAttempting vector search...")
    results = vector_store.query(test_query, top_k=1)
    print(f"Search results: {results}")
    
except Exception as e:
    print(f"Failed to load vector store: {str(e)}")
    import traceback
    traceback.print_exc()
    sys.exit(1) 