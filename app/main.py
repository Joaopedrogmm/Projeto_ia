from pathlib import Path
import shutil
from fastapi import FastAPI, Request, Form, UploadFile, File, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from pydantic import BaseModel
from .config import settings, BASE_DIR, UPLOAD_DIR
from .database import Base, engine, SessionLocal, User, Document, ChatMessage
from .security import hash_password, verify_password, create_token, decode_token
from .rag import extract_text, retrieve, SUPPORTED
from .agent import answer

app = FastAPI(title=settings.app_name)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")
Base.metadata.create_all(bind=engine)

class ChatRequest(BaseModel):
    message: str

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def current_user(request: Request, db: Session) -> User | None:
    token = request.cookies.get("access_token")
    user_id = decode_token(token) if token else None
    return db.get(User, user_id) if user_id else None

@app.on_event("startup")
def seed_admin():
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.username == settings.admin_user).first():
            db.add(User(username=settings.admin_user, password_hash=hash_password(settings.admin_password), full_name="Administrador", is_admin=True))
            db.commit()
    finally:
        db.close()

@app.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        return RedirectResponse("/login", 302)
    return templates.TemplateResponse("index.html", {"request": request, "user": user, "school": settings.school_name})

@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "error": None, "school": settings.school_name})

@app.post("/login", response_class=HTMLResponse)
def login(request: Request, username: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == username).first()
    if not user or not verify_password(password, user.password_hash):
        return templates.TemplateResponse("login.html", {"request": request, "error": "Usuário ou senha inválidos.", "school": settings.school_name}, status_code=401)
    response = RedirectResponse("/", 303)
    response.set_cookie("access_token", create_token(user.id), httponly=True, samesite="lax", max_age=settings.access_token_minutes * 60)
    return response

@app.get("/logout")
def logout():
    response = RedirectResponse("/login", 302)
    response.delete_cookie("access_token")
    return response

@app.post("/api/chat")
def chat(payload: ChatRequest, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user:
        raise HTTPException(401, "Não autenticado")
    message = payload.message.strip()
    if not message:
        raise HTTPException(400, "Mensagem vazia")
    docs = [(d.filename, d.text) for d in db.query(Document).all()]
    context = retrieve(message, docs)
    try:
        response_text = answer(message, context)
    except Exception as exc:
        response_text = f"Não consegui consultar o modelo de IA neste momento. Detalhe técnico: {type(exc).__name__}."
    db.add_all([ChatMessage(user_id=user.id, role="user", content=message), ChatMessage(user_id=user.id, role="assistant", content=response_text)])
    db.commit()
    return {"answer": response_text, "sources": sorted({x['source'] for x in context})}

@app.get("/admin", response_class=HTMLResponse)
def admin(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user or not user.is_admin:
        return RedirectResponse("/", 302)
    return templates.TemplateResponse("admin.html", {"request": request, "user": user, "documents": db.query(Document).order_by(Document.uploaded_at.desc()).all(), "users": db.query(User).all(), "school": settings.school_name})

@app.post("/admin/upload")
def upload_document(request: Request, file: UploadFile = File(...), db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user or not user.is_admin:
        raise HTTPException(403)
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED:
        raise HTTPException(400, "Formato não suportado")
    safe_name = Path(file.filename).name
    path = UPLOAD_DIR / safe_name
    with path.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    text = extract_text(path)
    db.add(Document(filename=safe_name, text=text, uploaded_by=user.id))
    db.commit()
    return RedirectResponse("/admin", 303)

@app.post("/admin/users")
def create_user(request: Request, username: str = Form(...), password: str = Form(...), full_name: str = Form(...), is_admin: bool = Form(False), db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user or not user.is_admin:
        raise HTTPException(403)
    if db.query(User).filter(User.username == username).first():
        raise HTTPException(400, "Usuário já existe")
    db.add(User(username=username.strip(), password_hash=hash_password(password), full_name=full_name.strip(), is_admin=is_admin))
    db.commit()
    return RedirectResponse("/admin", 303)

@app.post("/admin/documents/{document_id}/delete")
def delete_document(document_id: int, request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if not user or not user.is_admin:
        raise HTTPException(403)
    doc = db.get(Document, document_id)
    if doc:
        db.delete(doc)
        db.commit()
    return RedirectResponse("/admin", 303)

@app.get("/health")
def health():
    return {"status": "ok", "app": settings.app_name}
