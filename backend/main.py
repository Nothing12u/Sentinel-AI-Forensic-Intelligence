# backend/main.py - Google Gemini (Auto-Detect Models)
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
import io
import google.generativeai as genai

app = FastAPI()

# 🔥 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Storage
store = {"api_key": None, "data_context": None, "available_model": None}

class ApiKeyRequest(BaseModel):
    api_key: str

class ChatRequest(BaseModel):
    message: str
    api_key: str = None

@app.get("/")
def health():
    return {"status": "healthy", "message": "Sentinel AI Backend Running!"}

@app.post("/set-api-key")
async def set_key(req: ApiKeyRequest):
    if not req.api_key.startswith("AIza"):
        raise HTTPException(status_code=400, detail="Invalid Gemini key. Must start with 'AIza'")
    
    store["api_key"] = req.api_key
    
    # ✅ Auto-detect available model
    try:
        genai.configure(api_key=req.api_key)
        models = genai.list_models()
        for m in models:
            if 'generateContent' in m.supported_generation_methods:
                model_name = m.name.replace("models/", "")
                if 'flash' in model_name.lower():
                    store["available_model"] = model_name
                    break
        if not store["available_model"]:
            store["available_model"] = "gemini-1.5-flash"  # Default fallback
    except Exception as e:
        store["available_model"] = "gemini-1.5-flash"
    
    return {
        "status": "success", 
        "message": "API key saved",
        "detected_model": store["available_model"]
    }

@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        if file.filename.endswith('.csv'):
            df = pd.read_csv(io.BytesIO(contents))
        else:
            df = pd.read_excel(io.BytesIO(contents), engine='openpyxl')
        
        store["data_context"] = {
            "filename": file.filename,
            "rows": len(df),
            "columns": list(df.columns),
            "preview": df.head(5).to_dict('records')
        }
        return {"status": "ok", "filename": file.filename, "row_count": len(df)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/chat")
async def chat(req: ChatRequest):
    key = req.api_key or store["api_key"]
    if not key:
        raise HTTPException(status_code=400, detail="API key required")
    
    ctx = store["data_context"]
    data_summary = ""
    if ctx:
        data_summary = f"""
[DATA CONTEXT]
File: {ctx['filename']} | Rows: {ctx['rows']} | Columns: {', '.join(ctx['columns'])}
Preview: {str(ctx['preview'][:2])}
[/DATA CONTEXT]
"""
    
    system_prompt = """
You are SENTINEL, a forensic data analyst.
Analyze the data and answer concisely with investigative insights.
Use markdown formatting.
"""
    
    try:
        genai.configure(api_key=key)
        
        # ✅ Try multiple models in order
        model_names = [
            store["available_model"],  # Auto-detected
            "gemini-1.5-flash",
            "gemini-1.5-pro", 
            "gemini-pro",
            "models/gemini-1.5-flash",
            "models/gemini-1.5-pro"
        ]
        
        model = None
        for name in model_names:
            try:
                model = genai.GenerativeModel(name)
                # Test if model works
                model.generate_content("test", generation_config=genai.types.GenerationConfig(max_output_tokens=10))
                print(f"✅ Using model: {name}")
                break
            except:
                continue
        
        if not model:
            raise HTTPException(status_code=500, detail="No Gemini models available. Check your API key.")
        
        full_prompt = f"{system_prompt}\n\n{data_summary}\n\nQUERY: {req.message}"
        
        response = model.generate_content(
            full_prompt,
            generation_config=genai.types.GenerationConfig(
                temperature=0.3,
                max_output_tokens=1000
            )
        )
        
        return {
            "response": response.text.strip(),
            "debug": {
                "model_used": model.model_name,
                "data_loaded": bool(ctx)
            }
        }
        
    except Exception as e:
        error = str(e)
        if "400" in error or "API_KEY" in error:
            raise HTTPException(status_code=401, detail=f"Invalid API key: {error}")
        elif "429" in error or "quota" in error.lower():
            raise HTTPException(status_code=429, detail="Rate limit exceeded. Wait 1 minute.")
        elif "404" in error:
            raise HTTPException(status_code=400, detail=f"Model not available. Key may need activation.")
        else:
            raise HTTPException(status_code=500, detail=f"Gemini error: {error}")

@app.get("/check-models")
async def check_models(api_key: str = None):
    """Check which models are available for your API key"""
    key = api_key or store["api_key"]
    if not key:
        return {"error": "No API key configured"}
    
    try:
        genai.configure(api_key=key)
        models = genai.list_models()
        available = []
        for m in models:
            if 'generateContent' in m.supported_generation_methods:
                available.append(m.name.replace("models/", ""))
        return {
            "status": "success",
            "available_models": available[:10],
            "total": len(available)
        }
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)