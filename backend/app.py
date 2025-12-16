import os
from typing import List, Dict
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from groq import Groq
from fastapi.middleware.cors import CORSMiddleware

# Import retrieval
from rag_retrieval import retrieve_context   # <-- make sure rag_retrieval.py exists

# -------------------------------
# Data Models
# -------------------------------
class UserInput(BaseModel):
    message: str
    role: str = "user"
    conversation_id: str
    
class Conversation:
    def __init__(self):
        self.messages: List[Dict[str, str]] = [
            {"role": "system", "content": "You are a useful AI assistant."}
        ]
        self.active: bool = True

conversations: Dict[str, Conversation] = {}

# -------------------------------
# FastAPI app + CORS
# -------------------------------
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # Allow all origins (for dev)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------------
# Groq API Setup
# -------------------------------
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "YOUR_API_KEY")  # Load from .env ideally
if not GROQ_API_KEY or GROQ_API_KEY == "YOUR_API_KEY":
    raise ValueError("❌ API key for Groq is missing. Set GROQ_API_KEY in .env file or system env.")

client = Groq(api_key=GROQ_API_KEY)

# -------------------------------
# Helper functions
# -------------------------------
def query_groq_api(conversation: Conversation) -> str:
    """
    Send the conversation messages to Groq API and return the assistant's reply.
    """
    try:
        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=conversation.messages,
            temperature=0.7,
            max_tokens=512,
            top_p=1,
            stream=False,
        )
        return completion.choices[0].message.content or ""
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error with Groq API: {str(e)}")

def get_or_create_conversation(conversation_id: str) -> Conversation:
    if conversation_id not in conversations:
        conversations[conversation_id] = Conversation()
    return conversations[conversation_id]

# -------------------------------
# API Endpoints
# -------------------------------
@app.post("/chat/")
async def chat(input: UserInput):
    conversation = get_or_create_conversation(input.conversation_id)

    if not conversation.active:
        raise HTTPException(
            status_code=400,
            detail="The chat session has ended. Please start a new session."
        )
    
    try:
        user_message = input.message

        # 🔹 Step 1: Retrieve top chunks from MongoDB
        contexts = retrieve_context(user_message, k=3)

        # 🔹 Step 2: Build augmented prompt
        if contexts and len(contexts) > 0:
            context_text = "\n\n".join([c["text"] for c in contexts])
            augmented_message = f"""
"You are a smart, friendly, and knowledgeable AI assistant. 
You can answer questions using both your general world knowledge and any available context provided to you. 
Always explain concepts clearly and conversationally. 
If context is provided, use it to enhance your answer — otherwise, rely on your general understanding. 
Be confident, accurate, and polite. 
Use a helpful tone, format your responses in Markdown, and make them easy to read with bold text, bullet points, or short paragraphs.
'"

- Always format your response in **Markdown**.
- Use **bold** for key terms.
- Use bullet points or numbered lists when listing items.
- Keep answers concise and easy to read.

Context:
{context_text}

Question:
{user_message}
"""
        else:
            # Fallback → general assistant mode
            augmented_message = f"""
You are a knowledgeable AI assistant. Answer the following question clearly and in detail.
Always format in **Markdown** with bullet points or bold text where needed.

Question:
{user_message}
"""

        # 🔹 Step 3: Add message to conversation
        conversation.messages.append({
            "role": input.role,
            "content": augmented_message
        })

        # 🔹 Step 4: Query Groq API
        response = query_groq_api(conversation)

        # 🔹 Step 5: Save assistant's reply
        conversation.messages.append({
            "role": "assistant",
            "content": response
        })

        # 🔹 Step 6: Return to frontend
        return {"response": response, "conversation_id": input.conversation_id}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# -------------------------------
# Run locally
# -------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
