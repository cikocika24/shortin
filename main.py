from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os, random, string, html, httpx

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")

def sb_headers():
    return {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
    }

def generate_slug(length=6):
    chars = string.ascii_lowercase + string.digits
    return "".join(random.choice(chars) for _ in range(length))

class LinkCreate(BaseModel):
    url: str
    title: str
    description: str = ""
    image: str = ""
    video: str = ""
    slug: str = ""

@app.get("/")
def home():
    return {"status": "Shortlink Bot-Aware API Aktif (Supabase)"}

@app.post("/api/create")
async def create_link(item: LinkCreate):
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise HTTPException(status_code=500, detail="SUPABASE_URL atau SUPABASE_KEY belum diatur di Render")

    slug = item.slug.strip().lower() if item.slug.strip() else generate_slug()

    async with httpx.AsyncClient(timeout=15) as client:
        # Cek apakah slug sudah ada
        check = await client.get(
            f"{SUPABASE_URL}/rest/v1/links",
            params={"slug": f"eq.{slug}", "select": "slug"},
            headers=sb_headers(),
        )
        if check.status_code == 200 and check.json():
            raise HTTPException(status_code=400, detail="Slug sudah dipakai")

        payload = {
            "slug": slug,
            "url": item.url.strip(),
            "title": item.title.strip(),
            "description": item.description.strip(),
            "image": item.image.strip(),
            "video": item.video.strip(),
        }
        headers = {**sb_headers(), "Prefer": "return=representation"}
        res = await client.post(
            f"{SUPABASE_URL}/rest/v1/links",
            json=payload,
            headers=headers,
        )
        if res.status_code not in (200, 201):
            raise HTTPException(status_code=500, detail=f"Gagal simpan ke Supabase: {res.text}")

        saved = res.json()[0] if res.json() else payload
        return {"slug": slug, "data": saved}

@app.get("/{slug}")
async def redirect_or_preview(slug: str, request: Request):
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise HTTPException(status_code=500, detail="SUPABASE_URL atau SUPABASE_KEY belum diatur")

    async with httpx.AsyncClient(timeout=15) as client:
        res = await client.get(
            f"{SUPABASE_URL}/rest/v1/links",
            params={"slug": f"eq.{slug}", "select": "*"},
            headers=sb_headers(),
        )
        if res.status_code != 200:
            raise HTTPException(status_code=500, detail="Gagal membaca database")
        rows = res.json()
        if not rows:
            raise HTTPException(status_code=404, detail="Link tidak ditemukan")

    data = rows[0]
    ua = request.headers.get("user-agent", "").lower()
    bots = ["facebookexternalhit", "facebot", "whatsapp", "twitterbot", "telegrambot", "discordbot"]

    if any(bot in ua for bot in bots):
        title = html.escape(data.get("title") or "")
        desc = html.escape(data.get("description") or "")
        image = html.escape(data.get("image") or "")
        video = html.escape(data.get("video") or "")
        target_url = html.escape(data.get("url") or "")

        video_meta = f'<meta property="og:video" content="{video}">' if video else ""
        content = f"""<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <title>{title}</title>
    <meta property="og:type" content="website">
    <meta property="og:title" content="{title}">
    <meta property="og:description" content="{desc}">
    <meta property="og:image" content="{image}">
    {video_meta}
</head>
<body>
    <a href="{target_url}">Redirecting...</a>
</body>
</html>"""
        return HTMLResponse(content=content)

    return RedirectResponse(url=data["url"], status_code=302)
