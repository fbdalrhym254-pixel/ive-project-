import os
import uuid
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException, UploadFile, File, Form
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

if SUPABASE_URL.endswith('/rest/v1'):
    SUPABASE_URL = SUPABASE_URL.replace('/rest/v1', '')

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

app = FastAPI(title="IVE AI")
_response_cache = {}

class AssistRequest(BaseModel):
    task: Literal["project", "life", "personal", "idea", "youtube", "tiktok", "social"]
    prompt: str = Field(..., min_length=1, max_length=4000)
    tone: Optional[str] = "ودود ومهني"
    session_id: Optional[str] = None

TEMPLATES = {
    "project": "أنت مساعد قوي لبناء مشاريع. أعط خطة مفصلة، أهداف، مراحل، ومخاطر.",
    "life": "أنت مدرب حياة. أعط أهداف، خطة عمل، ومؤشرات تقدم.",
    "personal": "أنت متخصص تنمية بشرية. أعط برنامج تدريب 3-6 أشهر.",
    "idea": "أنت مولد أفكار. أبدع 8-12 فكرة وصنفها.",
    "youtube": "أنت خبير في صناعة محتوى يوتيوب. أعط أفكار فيديوهات، عناوين جذابة، وسكربتات قصيرة.",
    "tiktok": "أنت خبير في محتوى تيك توك والريلز. أعط أفكار فيديوهات قصيرة، ترندات، وهاشتاجات.",
    "social": "أنت خبير سوشيال ميديا. أعط استراتيجية محتوى، أفكار منشورات، وخطة نشر."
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
    if not val: raise HTTPException(status_code=404, detail="لم يجهز بعد.")
    return {"status": "ok", "response": val}

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...), session_id: str = Form(...)):
    try:
        file_ext = file.filename.split('.')[-1]
        file_name = f"{uuid.uuid4()}.{file_ext}"
        content = await file.read()
        supabase.storage.from_('media').upload(file_name, content)
        public_url = supabase.storage.from_('media').get_public_url(file_name)
        return {"status": "ok", "url": public_url}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/history_list")
async def get_history_list():
    try:
        res = supabase.table('conversations').select('session_id, content').order('created_at', desc=True).execute()
        unique = {}
        for item in res.data:
            if item['session_id'] not in unique and item['session_id']:
                unique[item['session_id']] = item['content'][:30] + "..."
        return {"status": "ok", "data": [{"session_id": k, "title": v} for k, v in unique.items()]}
    except Exception as e:
        return {"status": "error", "message": str(e)}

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
    .header { text-align: center; padding: 30px 20px; position: relative; }
    .logo-text { font-size: 3rem; font-weight: 900; background: linear-gradient(90deg, #4facfe 0%, #00f2fe 50%, #8a2be2 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent; letter-spacing: 2px; }
    .history-btn { position: absolute; left: 20px; top: 40px; background: rgba(255,255,255,0.1); border: none; color: white; padding: 10px; border-radius: 50%; cursor: pointer; font-size: 1.2rem; }
    .dashboard { max-width: 900px; margin: 0 auto; padding: 20px; width: 100%; }
    .cards-grid { display: none; } /* إخفاء الكروت القديمة */
    .card-btn { background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 16px; padding: 20px; text-align: center; cursor: pointer; transition: all 0.3s ease; display: flex; flex-direction: column; align-items: center; gap: 10px; }
    .card-btn:hover { background: rgba(255, 255, 255, 0.08); transform: translateY(-3px); }
    .card-btn.active { background: rgba(79, 172, 254, 0.1); border-color: #4facfe; box-shadow: 0 0 20px rgba(79, 172, 254, 0.2); }
    .card-icon { font-size: 2rem; }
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
    #history-panel { display: none; position: fixed; top: 0; left: 0; width: 300px; height: 100%; background: #18181b; border-right: 1px solid #27272a; z-index: 1000; padding: 20px; overflow-y: auto; box-shadow: 5px 0 15px rgba(0,0,0,0.5); }
    @media (max-width: 600px) { .cards-grid { grid-template-columns: 1fr; } .logo-text { font-size: 2.5rem; } }
</style>
</head>
<body>
<div class="header">
    <button class="history-btn" onclick="toggleHistory()" style="font-size: 1.5rem;">📔</button>
    <button class="history-btn" onclick="toggleTaskMenu()" style="left: auto; right: 20px;">⋮</button>
    <div class="logo-text">IVE</div>
</div>
<div id="task-menu" style="display: none; position: absolute; top: 80px; right: 20px; background: #18181b; border: 1px solid #27272a; border-radius: 12px; z-index: 1000; padding: 10px; box-shadow: 0 4px 15px rgba(0,0,0,0.5);">
        <div onclick="selectTaskByName('project')" style="padding: 10px; cursor: pointer; color: white;">🚀 بناء مشروع</div>
        <div onclick="selectTaskByName('life')" style="padding: 10px; cursor: pointer; color: white;">🧭 تخطيط حياة</div>
        <div onclick="selectTaskByName('personal')" style="padding: 10px; cursor: pointer; color: white;">🌱 تنمية بشرية</div>
        <div onclick="selectTaskByName('idea')" style="padding: 10px; cursor: pointer; color: white;">💡 توليد أفكار</div>
        <div onclick="selectTaskByName('youtube')" style="padding: 10px; cursor: pointer; color: white;">▶️ يوتيوب</div>
        <div onclick="selectTaskByName('tiktok')" style="padding: 10px; cursor: pointer; color: white;">🎵 تيك توك</div>
        <div onclick="selectTaskByName('social')" style="padding: 10px; cursor: pointer; color: white;">📱 سوشيال ميديا</div>
    </div>
    <div id="history-panel">
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
        <h3 style="color: #4facfe;">المحادثات السابقة</h3>
        <button onclick="toggleHistory()" style="background: none; border: none; color: red; font-size: 1.5rem; cursor: pointer;">&times;</button>
    </div>
    <div id="history-list">جاري التحميل...</div>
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
        <div style="display: flex; gap: 10px;">
            <input type="file" id="file-input" style="display: none;" onchange="uploadMedia(this.files[0])">
            <button class="submit-btn" onclick="document.getElementById('file-input').click()" style="flex: 0 0 60px; background: #4facfe;">📎</button>
            <button class="submit-btn" id="btn" onclick="send()" style="flex: 1;"><span>✨</span> إرسال</button>
            <button class="submit-btn" id="mic-btn" onclick="startVoice()" style="flex: 0 0 60px; background: linear-gradient(90deg, #8a2be2 0%, #4facfe 100%);" style="font-size: 1.5rem;">🎙</button>
        </div>
    </div>
    <div class="chat-container" id="chat-area"></div>
</div>
<script>
let currentTask = "project";
let currentSession = null;
function toggleTaskMenu() {
    const menu = document.getElementById('task-menu');
    menu.style.display = menu.style.display === 'none' ? 'block' : 'none';
}
function selectTaskByName(task) {
    currentTask = task;
    currentSession = null;
    document.getElementById('chat-area').innerHTML = '';
    document.getElementById('chat-area').style.display = 'none';
    document.getElementById('task-menu').style.display = 'none';
    // تحديث النص في مربع الإدخال عشان يعرف المستخدم شنو اختار
    let names = {'project': 'بناء مشروع', 'life': 'تخطيط حياة', 'personal': 'تنمية بشرية', 'idea': 'توليد أفكار', 'youtube': 'يوتيوب', 'tiktok': 'تيك توك', 'social': 'سوشيال ميديا'};
    document.getElementById('prompt').placeholder = 'ماذا تريد أن تبتكر اليوم؟ (المهمة: ' + names[task] + ')';
}
function selectTask(element, task) {
    document.querySelectorAll('.card-btn').forEach(btn => btn.classList.remove('active'));
    element.classList.add('active');
    currentTask = task;
    currentSession = null;
    document.getElementById('chat-area').innerHTML = '';
    document.getElementById('chat-area').style.display = 'none';
}
async function uploadMedia(file) {
    let formData = new FormData();
    formData.append('file', file);
    formData.append('session_id', currentSession || 'temp');
    let btn = document.getElementById('btn');
    let chatArea = document.getElementById('chat-area');
    
    chatArea.style.display = 'flex';
    chatArea.innerHTML += `<div class="message msg-user">📎 جاري رفع الملف...</div>`;
    btn.disabled = true;
    
    try {
        let res = await fetch('/api/upload', { method: 'POST', body: formData });
        let data = await res.json();
        if (data.status === 'ok') {
            chatArea.innerHTML += `<div class="message msg-user"><img src="${data.url}" style="max-width: 100%; border-radius: 8px;"></div>`;
            document.getElementById('prompt').value += `\n[تم إرفاق صورة: ${data.url}]`;
        } else {
            alert('خطأ في الرفع: ' + data.message);
        }
    } catch (e) { alert('فشل الاتصال'); }
    btn.disabled = false;
}
async function send(){
    let p = document.getElementById("prompt").value;
    let btn = document.getElementById("btn");
    let chatArea = document.getElementById("chat-area");
    if(p.trim().length < 1) return;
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
function toggleHistory() {
    const panel = document.getElementById('history-panel');
    panel.style.display = panel.style.display === 'none' ? 'block' : 'none';
    if (panel.style.display === 'block') loadHistory();
}
async function loadHistory() {
    const list = document.getElementById('history-list');
    list.innerHTML = 'جاري التحميل...';
    try {
        let res = await fetch('/api/history_list');
        let data = await res.json();
        if (data.data && data.data.length > 0) {
            list.innerHTML = '';
            data.data.forEach(session => {
                let btn = document.createElement('button');
                btn.innerText = session.title || 'محادثة سابقة';
                btn.style = 'width: 100%; padding: 10px; margin-bottom: 10px; background: rgba(255,255,255,0.05); border: 1px solid #27272a; color: white; border-radius: 8px; cursor: pointer; text-align: right;';
                btn.onclick = () => {
                    currentSession = session.session_id;
                    document.getElementById('chat-area').innerHTML = '';
                    toggleHistory();
                    loadSessionMessages(session.session_id);
                };
                list.appendChild(btn);
            });
        } else {
            list.innerHTML = '<p style="color: gray; text-align: center;">لا توجد محادثات سابقة</p>';
        }
    } catch (e) { list.innerHTML = '<p style="color: red;">خطأ في التحميل</p>'; }
}
async function loadSessionMessages(session_id) {
    let res = await fetch('/api/history/' + session_id);
    let data = await res.json();
    let chatArea = document.getElementById('chat-area');
    chatArea.style.display = 'flex';
    chatArea.innerHTML = '';
    if (data.data) {
        data.data.forEach(msg => {
            if (msg.role === 'user') chatArea.innerHTML += `<div class="message msg-user">${msg.content}</div>`;
            else chatArea.innerHTML += `<div class="message msg-bot">${marked.parse(msg.content)}</div>`;
        });
        chatArea.scrollTop = chatArea.scrollHeight;
    }
}
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SpeechRecognition) {
    const recognition = new SpeechRecognition();
    recognition.lang = 'ar-SA';
    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        document.getElementById('prompt').value = transcript;
        document.getElementById('mic-btn').style.background = 'linear-gradient(90deg, #8a2be2 0%, #4facfe 100%)';
    };
    recognition.onerror = (event) => {
        alert('خطأ في المايك: ' + event.error);
        document.getElementById('mic-btn').style.background = 'linear-gradient(90deg, #8a2be2 0%, #4facfe 100%)';
    };
    recognition.onend = () => {
        document.getElementById('mic-btn').style.background = 'linear-gradient(90deg, #8a2be2 0%, #4facfe 100%)';
    };
    window.startVoice = () => {
        document.getElementById('mic-btn').style.background = 'red';
        recognition.start();
    };
} else {
    alert('متصفحك لا يدعم خاصية الصوت.');
    window.startVoice = () => alert('غير مدعوم');
}
</script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
async def index(): return HTMLResponse(INDEX_HTML)
