import os
import sys
from pathlib import Path

task_id = "34c36a14-1d14-41f0-8c7e-5e0587da7a73"
backend_dir = os.path.dirname(os.path.abspath(__file__))
artifacts_dir = os.path.join(backend_dir, "artifacts")
task_dir = os.path.join(artifacts_dir, task_id)

print(f"Task directory: {task_dir}")
print(f"Exists: {os.path.exists(task_dir)}")

# Find Milvus DB files
db_files = list(Path(task_dir).glob("milvus_*.db"))
db_files = [f for f in db_files if "mock" not in f.name]

print(f"Found DB files: {db_files}")

if not db_files:
    print("No Milvus database files found")
    sys.exit(1)

# Use the first file found
db_path = db_files[0]
collection_name = db_path.stem.replace("milvus_", "")

print(f"Using collection name: {collection_name} from file: {db_path}")

try:
    from agno.vectordb.milvus import Milvus
    
    # Create vector store
    vector_store = Milvus(
        collection=collection_name,
        uri=str(db_path),
        dim=1536
    )
    
    print(f"Successfully created Milvus vector store")
    print(f"Vector store type: {type(vector_store).__name__}")
    
    # Generate a simple test vector
    test_vector = [0.1] * 1536
    
    # Try a basic search
    print("\nAttempting search...")
    try:
        # First try with k parameter (common in vector search APIs)
        results = vector_store.search(test_vector, k=1)
        print(f"Search results (k=1): {results}")
    except TypeError:
        try:
            # Try with limit parameter
            results = vector_store.search(test_vector, limit=1)
            print(f"Search results (limit=1): {results}")
        except TypeError:
            try:
                # Try with no additional parameters
                results = vector_store.search(test_vector)
                print(f"Search results (no params): {results}")
            except Exception as e:
                print(f"All search attempts failed: {e}")
                import inspect
                print(f"Search method signature: {inspect.signature(vector_store.search)}")
                print(f"Search method doc: {vector_store.search.__doc__}")
    
except ImportError as e:
    print(f"Import error: {e}")
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc() 