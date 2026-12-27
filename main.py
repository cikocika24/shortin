from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import json, os, random, string

app = FastAPI()

# Agar bisa diakses dari frontend GitHub Pages / HTML lokal
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_FILE = "links.json"

def load_links():
    if not os.path.exists(DB_FILE):
        return {}
    with open(DB_FILE, "r") as f:
        return json.load(f)

def save_links(data):
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=2)

def generate_slug(length=6):
    chars = string.ascii_lowercase + string.digits
    return "".join(random.choice(chars) for _ in range(length))

class LinkCreate(BaseModel):
    url: str
    title: str
    description: str = ""
    image: str = ""
    slug: str = ""

@app.get("/")
def home():
    return {"status": "Shortlink Bot-Aware API Aktif"}

@app.post("/api/create")
def create_link(item: LinkCreate):
    links = load_links()
    slug = item.slug.strip() if item.slug.strip() else generate_slug()
    if slug in links:
        raise HTTPException(status_code=400, detail="Slug sudah dipakai")

    links[slug] = {
        "url": item.url,
        "title": item.title,
        "description": item.description,
        "image": item.image,
    }
    save_links(links)
    return {"slug": slug, "data": links[slug]}

@app.get("/{slug}")
def redirect_or_preview(slug: str, request: Request):
    links = load_links()
    if slug not in links:
        raise HTTPException(status_code=404, detail="Link tidak ditemukan")

    data = links[slug]
    ua = request.headers.get("user-agent", "").lower()

    # Deteksi bot sosmed
    bots = ["facebookexternalhit", "facebot", "whatsapp", "twitterbot", "telegrambot", "discordbot"]
    if any(bot in ua for bot in bots):
        html = f"""<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <title>{data['title']}</title>
    <meta property="og:type" content="website">
    <meta property="og:title" content="{data['title']}">
    <meta property="og:description" content="{data['description']}">
    <meta property="og:image" content="{data['image']}">
</head>
<body>
    <p>Redirecting...</p>
</body>
</html>"""
        return HTMLResponse(content=html)

    # Pengunjung manusia langsung diarahkan ke tujuan
    return RedirectResponse(url=data["url"], status_code=302)
