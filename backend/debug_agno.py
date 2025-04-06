#!/usr/bin/env python

"""Debug script to print information about agno package."""

import sys
import os
import pkgutil
import inspect

# Try to import agno
try:
    import agno
    print(f"Successfully imported agno version: {getattr(agno, '__version__', 'unknown')}")
    print(f"Agno package path: {agno.__file__}")
    
    # List agno modules
    print("\nAgno modules:")
    for finder, name, ispkg in pkgutil.iter_modules(agno.__path__, agno.__name__ + "."):
        print(f"- {name} ({'package' if ispkg else 'module'})")
    
    # Specifically check for vectordb
    print("\nChecking vectordb module:")
    try:
        import agno.vectordb
        print(f"Vectordb module path: {agno.vectordb.__file__}")
        print(f"Vectordb dir: {dir(agno.vectordb)}")
        
        # Check for VectorDb class
        if hasattr(agno.vectordb, 'VectorDb'):
            print("\nVectorDb class found!")
            print(f"Methods: {[m for m in dir(agno.vectordb.VectorDb) if not m.startswith('_')]}")
            
            # Try to create a vector store
            if hasattr(agno.vectordb.VectorDb, 'create'):
                print("\nVectorDb has create method")
                print(f"Create method: {agno.vectordb.VectorDb.create}")
                print(f"Create docstring: {agno.vectordb.VectorDb.create.__doc__}")
            else:
                print("\nVectorDb does not have a create method")
                
            # Check create_knowledge_base method
            if hasattr(agno.vectordb.VectorDb, 'create_knowledge_base'):
                print("\nVectorDb has create_knowledge_base method")
                print(f"Method: {agno.vectordb.VectorDb.create_knowledge_base}")
            
            # Try importing milvus specifically
            print("\nTrying to import milvus:")
            try:
                # Try all possible import paths
                try:
                    from agno.vectordb.milvus import Milvus
                    print(f"Found Milvus at agno.vectordb.milvus")
                except ImportError:
                    try:
                        from agno.vectordb import milvus
                        print(f"Found milvus at agno.vectordb")
                        if hasattr(milvus, 'Milvus'):
                            print(f"Found Milvus class in milvus module")
                    except ImportError:
                        print("Could not import milvus module")
            except Exception as e:
                print(f"Error importing milvus: {e}")
        else:
            print("\nVectorDb class not found in agno.vectordb")
            
    except ImportError as e:
        print(f"Error importing agno.vectordb: {e}")
    
    # Try to create a vector store via factory function
    print("\nAttempting to use VectorDb.create_knowledge_base:")
    try:
        from agno.vectordb import VectorDb
        from agno.knowledge.base import KnowledgeBase
        
        # Try the factory method
        kb = KnowledgeBase.create(
            vector_db=VectorDb.create(
                "milvus",
                uri="./milvus_test.db",
                collection="test_collection",
                dim=1536,
                metric="cosine"
            )
        )
        print(f"Successfully created knowledge base with vector DB")
    except Exception as e:
        print(f"Error creating knowledge base: {e}")
        
except ImportError as e:
    print(f"Could not import agno: {e}")
    sys.exit(1) 