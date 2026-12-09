import sys
import os

# Ensure rag-chatbot directory is in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAG_CHATBOT_DIR = os.path.join(BASE_DIR, "rag-chatbot")

if os.path.exists(RAG_CHATBOT_DIR):
    if RAG_CHATBOT_DIR not in sys.path:
        sys.path.insert(0, RAG_CHATBOT_DIR)
    os.chdir(RAG_CHATBOT_DIR)
    
    # Execute rag-chatbot/app.py in this context
    app_path = os.path.join(RAG_CHATBOT_DIR, "app.py")
    with open(app_path, "r", encoding="utf-8") as f:
        code = compile(f.read(), app_path, "exec")
        exec(code, globals())
else:
    raise FileNotFoundError(f"Could not locate rag-chatbot directory at: {RAG_CHATBOT_DIR}")
