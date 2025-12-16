# query_mongo.py
from rag_retrieval import retrieve_context
import json

def test_query(q):
    results = retrieve_context(q, k=5)
    print(json.dumps(results, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    test_query("What are the hostel rules and fees?")
