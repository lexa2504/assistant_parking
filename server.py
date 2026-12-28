import hmac, os
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse

KEY = os.environ["PUSH_KEY"]
data = {"spots": {}, "updated": None, "log": [], "map": {}}
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

@app.post("/api/push")
def push(payload: dict, x_key: str = Header("")):
    if not hmac.compare_digest(x_key.encode(), KEY.encode()):
        raise HTTPException(403)
    data.update({k: payload[k] for k in data if k in payload})
    return {"ok": True}

@app.get("/api/status")
def status():
    return {"spots": data["spots"], "updated": data["updated"]}

@app.get("/api/log")
def log():
    return data["log"]

@app.get("/api/map")
def get_map():
    return data["map"]

@app.get("/map.png")
def map_image():
    if not os.path.exists("map.png"):
        raise HTTPException(404)
    return FileResponse("map.png")

@app.get("/")
def index():
    return FileResponse("static/index.html")
