from sentence_transformers import SentenceTransformer
# This downloads and caches all-MiniLM-L6-v2 (~80MB)
model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
print("Model cached successfully.")