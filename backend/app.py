import os
import json
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import uvicorn

from agent import run_agent_loop

app = FastAPI(title="DeepSeek Database ReAct Agent API")

# Enable CORS so the React frontend can talk to the backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure static directories exist
STATIC_BASE_DIR = "/home/erpnext/frappe-bench/apps/ai_assistant/backend/static"
STATIC_PLOTS_DIR = os.path.join(STATIC_BASE_DIR, "plots")
os.makedirs(STATIC_PLOTS_DIR, exist_ok=True)

# Mount the static files directory
app.mount("/static", StaticFiles(directory=STATIC_BASE_DIR), name="static")

@app.post("/api/chat")
async def chat(request: Request):
    """
    Endpoint for streaming the ReAct loop events to the frontend.
    Accepts:
    - prompt: str
    - history: list
    - api_key: str (optional)
    """
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")
        
    prompt = body.get("prompt")
    history = body.get("history", [])
    api_key = body.get("api_key")
    
    if not prompt:
        raise HTTPException(status_code=400, detail="Prompt is required")
        
    def stream_generator():
        for event in run_agent_loop(prompt, history, api_key):
            yield f"data: {json.dumps(event)}\n\n"
            
    return StreamingResponse(stream_generator(), media_type="text/event-stream")

if __name__ == "__main__":
    # Start uvicorn server on port 8000
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
