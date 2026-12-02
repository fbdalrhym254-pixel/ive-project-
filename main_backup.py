import os
from dotenv import load_dotenv
load_dotenv()
import os
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
import httpx
from typing import Optional, Literal

API_KEY = os.getenv("API_KEY", "")
API_URL = "https://openrouter.ai/api/v1/chat/completions"
API_MODEL = "openrouter/free"

app = FastAPI(title="IVE AI")
_response_cache = {}

class AssistRequest(BaseModel):
    task: Literal["project", "life", "personal", "idea"]
    prompt: str = Field(..., min_length=5, max_length=4000)
    tone: Optional[str] = "ودود ومهني"

TEMPLATES = {
    "project": "أنت مساعد قوي لبناء مشاريع. أعط خطة مفصلة، أهداف، مراحل، ومخاطر.",
    "life": "أنت مدرب حياة. أعط أهداف، خطة عمل، ومؤشرات تقدم.",
    "personal": "أنت متخصص تنمية بشرية. أعط برنامج تدريب 3-6 أشهر.",
    "idea": "أنت مولد أفكار. أبدع 8-12 فكرة وصنفها."
}

async def call_ai(prompt: str):
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": API_MODEL,
        "messages": [{"role": "system", "content": "أنت IVE، مساعد ذكاء اصطناعي مبتكر ومحترف."}, {"role": "user", "content": prompt}],
        "temperature": 0.7
    }
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            resp = await client.post(API_URL, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
        except Exception as e:
            return f"[خطأ]: {repr(e)}"

@app.post("/api/assistant")
async def assistant_endpoint(req: Request, body: AssistRequest, background_tasks: BackgroundTasks):
    template = TEMPLATES.get(body.task, "")
    prompt = f"{template}\n\nنبرة: {body.tone}\n\nطلب المستخدم: {body.prompt}\n\nأجب بصيغة مرتبة (Markdown)."
    key = str(hash(prompt))
    async def bg_call():
        _response_cache[key] = await call_ai(prompt)
    background_tasks.add_task(bg_call)
    return JSONResponse({"status": "processing", "cache_key": key})

@app.get("/api/result/{cache_key}")
async def get_result(cache_key: str):
    val = _response_cache.get(cache_key)
    if not val:
        raise HTTPException(status_code=404, detail="لم يجهز بعد.")
    return {"status": "ok", "response": val}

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
    
    body {
        font-family: 'Cairo', sans-serif;
        background: #09090b;
        color: #f4f4f5;
        min-height: 100vh;
        display: flex;
        flex-direction: column;
        background-image: radial-gradient(circle at 15% 50%, rgba(79, 172, 254, 0.15), transparent 25%), radial-gradient(circle at 85% 30%, rgba(138, 43, 226, 0.15), transparent 25%);
    }

    /* الهيدر */
    .header {
        text-align: center;
        padding: 30px 20px;
    }
    .logo-text {
        font-size: 3rem;
        font-weight: 900;
        background: linear-gradient(90deg, #4facfe 0%, #00f2fe 50%, #8a2be2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        letter-spacing: 2px;
    }
    .subtitle { color: #a1a1aa; font-size: 1rem; margin-top: 5px; }

    /* شاشة التحكم */
    .dashboard {
        max-width: 900px;
        margin: 0 auto;
        padding: 20px;
        width: 100%;
        flex: 1;
    }

    /* الكروت (الأزرار) */
    .cards-grid {
        display: grid;
        grid-template-columns: repeat(2, 1fr);
        gap: 15px;
        margin-bottom: 30px;
    }
    .card-btn {
        background: rgba(255, 255, 255, 0.03);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 16px;
        padding: 20px;
        text-align: center;
        cursor: pointer;
        transition: all 0.3s ease;
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 10px;
    }
    .card-btn:hover { background: rgba(255, 255, 255, 0.08); transform: translateY(-3px); }
    .card-btn.active {
        background: rgba(79, 172, 254, 0.1);
        border-color: #4facfe;
        box-shadow: 0 0 20px rgba(79, 172, 254, 0.2);
    }
    .card-icon { font-size: 2rem; }
    .card-title { font-weight: 700; font-size: 1.1rem; }

    /* مربع الإدخال */
    .input-section {
        background: rgba(255, 255, 255, 0.02);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 20px;
        padding: 20px;
        margin-bottom: 20px;
    }
    textarea {
        width: 100%;
        background: #18181b;
        border: 1px solid #27272a;
        border-radius: 12px;
        padding: 15px;
        color: white;
        font-family: 'Cairo', sans-serif;
        font-size: 16px;
        resize: none;
        height: 100px;
        margin-bottom: 15px;
        transition: 0.3s;
    }
    textarea:focus { outline: none; border-color: #4facfe; }

    .submit-btn {
        width: 100%;
        padding: 15px;
        background: linear-gradient(90deg, #4facfe 0%, #8a2be2 100%);
        color: white;
        border: none;
        border-radius: 12px;
        font-size: 18px;
        font-weight: 700;
        font-family: 'Cairo', sans-serif;
        cursor: pointer;
        transition: 0.3s;
        display: flex;
        justify-content: center;
        align-items: center;
        gap: 10px;
    }
    .submit-btn:hover { opacity: 0.9; transform: scale(1.02); }
    .submit-btn:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }

    /* منطقة النتائج */
    .result-container {
        background: rgba(255, 255, 255, 0.02);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 20px;
        padding: 25px;
        display: none;
        animation: fadeIn 0.5s ease;
    }
    @keyframes fadeIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
    
    .result-container h1, .result-container h2, .result-container h3 { color: #4facfe; margin: 15px 0 10px 0; }
    .result-container p { line-height: 1.8; margin-bottom: 10px; }
    .result-container ul, .result-container ol { padding-right: 20px; margin-bottom: 15px; line-height: 1.8; }
    .result-container table { width: 100%; border-collapse: collapse; margin: 15px 0; }
    .result-container th, .result-container td { border: 1px solid #27272a; padding: 10px; text-align: right; }
    .result-container th { background: rgba(79, 172, 254, 0.1); }
    .result-container code { background: #18181b; padding: 2px 6px; border-radius: 4px; color: #00f2fe; }

    @media (max-width: 600px) {
        .cards-grid { grid-template-columns: 1fr; }
        .logo-text { font-size: 2.5rem; }
    }
</style>
</head>
<body>

<div class="header">
    <div class="logo-text">IVE</div>
    <div class="subtitle">المحرك الابتكاري الذكي</div>
</div>

<div class="dashboard">
    <div class="cards-grid">
        <div class="card-btn active" onclick="selectTask(this, 'project')" id="card-project">
            <div class="card-icon">🚀</div>
            <div class="card-title">بناء مشروع</div>
        </div>
        <div class="card-btn" onclick="selectTask(this, 'life')" id="card-life">
            <div class="card-icon">🧭</div>
            <div class="card-title">تخطيط حياة</div>
        </div>
        <div class="card-btn" onclick="selectTask(this, 'personal')" id="card-personal">
            <div class="card-icon">🌱</div>
            <div class="card-title">تنمية بشرية</div>
        </div>
        <div class="card-btn" onclick="selectTask(this, 'idea')" id="card-idea">
            <div class="card-icon">💡</div>
            <div class="card-title">توليد أفكار</div>
        </div>
    </div>

    <div class="input-section">
        <textarea id="prompt" placeholder="ماذا تريد أن تبتكر اليوم؟ اكتب فكرتك هنا بالتفصيل..."></textarea>
        <button class="submit-btn" id="btn" onclick="send()">
            <span>✨</span> ابدأ الابتكار
        </button>
        <div id="status" style="text-align: center; margin-top: 10px; color: #a1a1aa;"></div>
    </div>

    <div class="result-container" id="result"></div>
</div>

<script>
let currentTask = "project";

function selectTask(element, task) {
    // إزالة التحديد من الكل
    document.querySelectorAll('.card-btn').forEach(btn => btn.classList.remove('active'));
    // تحديد الكارت اللي اتضغط عليه
    element.classList.add('active');
    currentTask = task;
}

async function send(){
    let p = document.getElementById("prompt").value;
    let btn = document.getElementById("btn");
    let resDiv = document.getElementById("result");
    
    if(p.length < 5) return alert("الرجاء كتابة تفاصيل أكثر");
    
    btn.disabled = true;
    document.getElementById("status").innerText = "⏳ جاري معالجة البيانات...";
    resDiv.style.display = "none";
    resDiv.innerHTML = "";
    
    let r = await fetch("/api/assistant", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({task: currentTask, prompt: p, tone: "ودود ومهني"})
    });
    
    let d = await r.json();
    let key = d.cache_key;
    
    let checkResult = setInterval(async () => {
        let r2 = await fetch("/api/result/" + key);
        if (r2.status === 200) {
            let d2 = await r2.json();
            resDiv.innerHTML = marked.parse(d2.response);
            resDiv.style.display = "block";
            document.getElementById("status").innerText = "✅ تم بنجاح";
            btn.disabled = false;
            clearInterval(checkResult);
            resDiv.scrollIntoView({ behavior: 'smooth' });
        }
    }, 2000);
}
</script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
async def index(): return HTMLResponse(INDEX_HTML)
