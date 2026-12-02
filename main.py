import os
import uuid
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
import httpx
from typing import Optional, Literal
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()
API_KEY = os.getenv("API_KEY", "")
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")

# تنظيف الرابط عشان نضمن إنه يشتغل مع مكتبة Supabase
if SUPABASE_URL.endswith('/rest/v1'):
    SUPABASE_URL = SUPABASE_URL.replace('/rest/v1', '')

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

app = FastAPI(title="IVE AI")
_response_cache = {}

class AssistRequest(BaseModel):
    task: Literal["project", "life", "personal", "idea"]
    prompt: str = Field(..., min_length=1, max_length=4000)
    tone: Optional[str] = "ودود ومهني"
    session_id: Optional[str] = None

TEMPLATES = {
    "project": "أنت مساعد قوي لبناء مشاريع. أعط خطة مفصلة، أهداف، مراحل، ومخاطر.",
    "life": "أنت مدرب حياة. أعط أهداف، خطة عمل، ومؤشرات تقدم.",
    "personal": "أنت متخصص تنمية بشرية. أعط برنامج تدريب 3-6 أشهر.",
    "idea": "أنت مولد أفكار. أبدع 8-12 فكرة وصنفها."
}

async def call_ai(prompt: str, session_id: str):
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": "openrouter/free",
        "messages": [{"role": "system", "content": "أنت IVE، مساعد ذكاء اصطناعي مبتكر ومحترف."}, {"role": "user", "content": prompt}],
        "temperature": 0.7
    }
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            resp = await client.post("https://openrouter.ai/api/v1/chat/completions", json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            reply = data["choices"][0]["message"]["content"]
            
            # حفظ المحادثة في قاعدة البيانات
            try:
                supabase.table('conversations').insert([
                    {'session_id': session_id, 'role': 'user', 'content': prompt},
                    {'session_id': session_id, 'role': 'assistant', 'content': reply}
                ]).execute()
            except Exception as e:
                print(f"DB Error: {e}")
                
            return reply
        except Exception as e:
            return f"[خطأ]: {repr(e)}"

@app.post("/api/assistant")
async def assistant_endpoint(req: Request, body: AssistRequest, background_tasks: BackgroundTasks):
    template = TEMPLATES.get(body.task, "")
    prompt = f"{template}\n\nنبرة: {body.tone}\n\nطلب المستخدم: {body.prompt}\n\nأجب بصيغة مرتبة (Markdown)."
    key = str(uuid.uuid4())
    session_id = body.session_id or str(uuid.uuid4())
    
    async def bg_call():
        _response_cache[key] = await call_ai(prompt, session_id)
    
    background_tasks.add_task(bg_call)
    return JSONResponse({"status": "processing", "cache_key": key, "session_id": session_id})

@app.get("/api/result/{cache_key}")
async def get_result(cache_key: str):
    val = _response_cache.get(cache_key)
    if not val:
        raise HTTPException(status_code=404, detail="لم يجهز بعد.")
    return {"status": "ok", "response": val}

@app.get("/api/history/{session_id}")
async def get_history(session_id: str):
    try:
        res = supabase.table('conversations').select('*').eq('session_id', session_id).order('created_at').execute()
        return {"status": "ok", "data": res.data}
    except Exception as e:
        return {"status": "error", "message": str(e)}

INDEX_HTML = """
<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>IVE - المبتكر الذكي</title>
<script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
<style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;700;900&display=swap');
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: 'Cairo', sans-serif; background: #09090b; color: #f4f4f5; min-height: 100vh; background-image: radial-gradient(circle at 15% 50%, rgba(79, 172, 254, 0.15), transparent 25%), radial-gradient(circle at 85% 30%, rgba(138, 43, 226, 0.15), transparent 25%); }
    .header { text-align: center; padding: 30px 20px; }
    .logo-text { font-size: 3rem; font-weight: 900; background: linear-gradient(90deg, #4facfe 0%, #00f2fe 50%, #8a2be2 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent; letter-spacing: 2px; }
    .dashboard { max-width: 900px; margin: 0 auto; padding: 20px; width: 100%; }
    .cards-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 15px; margin-bottom: 30px; }
    .card-btn { background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 16px; padding: 20px; text-align: center; cursor: pointer; transition: all 0.3s ease; display: flex; flex-direction: column; align-items: center; gap: 10px; }
    .card-btn:hover { background: rgba(255, 255, 255, 0.08); transform: translateY(-3px); }
    .card-btn.active { background: rgba(79, 172, 254, 0.1); border-color: #4facfe; box-shadow: 0 0 20px rgba(79, 172, 254, 0.2); }
    .card-icon { font-size: 2rem; }
    .card-title { font-weight: 700; font-size: 1.1rem; }
    .input-section { background: rgba(255, 255, 255, 0.02); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 20px; padding: 20px; margin-bottom: 20px; }
    textarea { width: 100%; background: #18181b; border: 1px solid #27272a; border-radius: 12px; padding: 15px; color: white; font-family: 'Cairo', sans-serif; font-size: 16px; resize: none; height: 100px; margin-bottom: 15px; transition: 0.3s; }
    textarea:focus { outline: none; border-color: #4facfe; }
    .submit-btn { width: 100%; padding: 15px; background: linear-gradient(90deg, #4facfe 0%, #8a2be2 100%); color: white; border: none; border-radius: 12px; font-size: 18px; font-weight: 700; font-family: 'Cairo', sans-serif; cursor: pointer; transition: 0.3s; display: flex; justify-content: center; align-items: center; gap: 10px; }
    .submit-btn:hover { opacity: 0.9; transform: scale(1.02); }
    .submit-btn:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }
    
    .chat-container { display: none; flex-direction: column; gap: 15px; margin-top: 20px; }
    .message { padding: 15px; border-radius: 12px; max-width: 80%; animation: fadeIn 0.3s ease; }
    @keyframes fadeIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
    .msg-user { background: rgba(79, 172, 254, 0.2); align-self: flex-end; border-bottom-right-radius: 2px; }
    .msg-bot { background: rgba(255, 255, 255, 0.05); align-self: flex-start; border-bottom-left-radius: 2px; width: 100%; }
    
    .msg-bot h1, .msg-bot h2, .msg-bot h3 { color: #4facfe; margin: 10px 0; font-size: 1.2rem; }
    .msg-bot p { line-height: 1.8; margin-bottom: 10px; }
    .msg-bot ul, .msg-bot ol { padding-right: 20px; margin-bottom: 10px; line-height: 1.8; }
    .msg-bot table { width: 100%; border-collapse: collapse; margin: 10px 0; font-size: 0.9rem; }
    .msg-bot th, .msg-bot td { border: 1px solid #27272a; padding: 8px; text-align: right; }
    .msg-bot th { background: rgba(79, 172, 254, 0.1); }

    @media (max-width: 600px) { .cards-grid { grid-template-columns: 1fr; } .logo-text { font-size: 2.5rem; } }
</style>
</head>
<body>
<div class="header">
    <div class="logo-text">IVE</div>
</div>
<div class="dashboard">
    <div class="cards-grid" id="task-cards">
        <div class="card-btn active" onclick="selectTask(this, 'project')"><div class="card-icon">🚀</div><div class="card-title">بناء مشروع</div></div>
        <div class="card-btn" onclick="selectTask(this, 'life')"><div class="card-icon">🧭</div><div class="card-title">تخطيط حياة</div></div>
        <div class="card-btn" onclick="selectTask(this, 'personal')"><div class="card-icon">🌱</div><div class="card-title">تنمية بشرية</div></div>
        <div class="card-btn" onclick="selectTask(this, 'idea')"><div class="card-icon">💡</div><div class="card-title">توليد أفكار</div></div>
    </div>

    <div class="input-section" id="input-area">
        <textarea id="prompt" placeholder="ماذا تريد أن تبتكر اليوم؟ اكتب رسالتك هنا..."></textarea>
        <button class="submit-btn" id="btn" onclick="send()"><span>✨</span> إرسال</button>
    </div>

    <div class="chat-container" id="chat-area"></div>
</div>

<script>
let currentTask = "project";
let currentSession = null;

function selectTask(element, task) {
    document.querySelectorAll('.card-btn').forEach(btn => btn.classList.remove('active'));
    element.classList.add('active');
    currentTask = task;
    // إذا غير المستخدم المهمة، نبدأ محادثة جديدة
    currentSession = null;
    document.getElementById('chat-area').innerHTML = '';
    document.getElementById('chat-area').style.display = 'none';
}

async function send(){
    let p = document.getElementById("prompt").value;
    let btn = document.getElementById("btn");
    let chatArea = document.getElementById("chat-area");
    
    if(p.trim().length < 1) return;
    
    // إضافة رسالة المستخدم للشاشة فوراً
    chatArea.style.display = "flex";
    chatArea.innerHTML += `<div class="message msg-user">${p}</div>`;
    document.getElementById("prompt").value = '';
    btn.disabled = true;
    
    let loadingMsg = document.createElement("div");
    loadingMsg.className = "message msg-bot";
    loadingMsg.innerHTML = "⏳ جاري التفكير...";
    chatArea.appendChild(loadingMsg);
    chatArea.scrollTop = chatArea.scrollHeight;

    let r = await fetch("/api/assistant", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({task: currentTask, prompt: p, tone: "ودود ومهني", session_id: currentSession})
    });
    
    let d = await r.json();
    currentSession = d.session_id;
    let key = d.cache_key;
    
    let checkResult = setInterval(async () => {
        let r2 = await fetch("/api/result/" + key);
        if (r2.status === 200) {
            let d2 = await r2.json();
            chatArea.removeChild(loadingMsg);
            chatArea.innerHTML += `<div class="message msg-bot">${marked.parse(d2.response)}</div>`;
            btn.disabled = false;
            clearInterval(checkResult);
            chatArea.scrollTop = chatArea.scrollHeight;
        }
    }, 1500);
}
</script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
async def index(): return HTMLResponse(INDEX_HTML)
