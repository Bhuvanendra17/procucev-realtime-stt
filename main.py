import os
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from database import get_conn, init_db, is_postgres

init_db()
app = FastAPI(title="Procucev Real-Time Multilingual STT")

class TranscriptionCreate(BaseModel):
    text: str
    language: str = "multilingual"

class TranscriptionUpdate(BaseModel):
    text: str
    language: str | None = None

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def serve_home():
    return FileResponse("static/index.html")

@app.get("/api/transcriptions")
def list_transcriptions():
    conn = get_conn()
    try:
        if is_postgres():
            rows = conn.run("SELECT id, text, language, created_at FROM transcriptions ORDER BY created_at DESC")
            return [{"id": r[0], "text": r[1], "language": r[2], "created_at": str(r[3])} for r in rows]
        rows = conn.execute("SELECT id, text, language, created_at FROM transcriptions ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()

@app.post("/api/transcriptions", status_code=201)
def create_transcription(payload: TranscriptionCreate):
    if not payload.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")
    conn = get_conn()
    try:
        if is_postgres():
            rows = conn.run(
                "INSERT INTO transcriptions (text, language) VALUES (:t, :l) RETURNING id, text, language, created_at",
                t=payload.text.strip(), l=payload.language
            )
            r = rows[0]
            return {"id": r[0], "text": r[1], "language": r[2], "created_at": str(r[3])}
        cur = conn.execute(
            "INSERT INTO transcriptions (text, language) VALUES (?, ?)",
            (payload.text.strip(), payload.language)
        )
        conn.commit()
        row = conn.execute("SELECT id, text, language, created_at FROM transcriptions WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)
    finally:
        conn.close()

@app.put("/api/transcriptions/{item_id}")
def update_transcription(item_id: int, payload: TranscriptionUpdate):
    if not payload.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")
    conn = get_conn()
    try:
        if is_postgres():
            rows = conn.run(
                "UPDATE transcriptions SET text = :t, updated_at = CURRENT_TIMESTAMP WHERE id = :id RETURNING id, text, language, created_at",
                t=payload.text.strip(), id=item_id
            )
            if not rows:
                raise HTTPException(status_code=404, detail="Not found")
            r = rows[0]
            return {"id": r[0], "text": r[1], "language": r[2], "created_at": str(r[3])}
        cur = conn.execute(
            "UPDATE transcriptions SET text = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (payload.text.strip(), item_id)
        )
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Not found")
        row = conn.execute("SELECT id, text, language, created_at FROM transcriptions WHERE id = ?", (item_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()

@app.delete("/api/transcriptions/{item_id}")
def delete_transcription(item_id: int):
    conn = get_conn()
    try:
        if is_postgres():
            rows = conn.run("DELETE FROM transcriptions WHERE id = :id RETURNING id", id=item_id)
            if not rows:
                raise HTTPException(status_code=404, detail="Not found")
            return {"message": "Deleted", "id": item_id}
        cur = conn.execute("DELETE FROM transcriptions WHERE id = ?", (item_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Not found")
        return {"message": "Deleted", "id": item_id}
    finally:
        conn.close()
