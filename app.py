import json, logging, os, threading, time
from collections import deque
import cv2, numpy as np, requests, uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from detector import detect, occupied

CONFIG = json.load(open("config.json", encoding="utf-8-sig"))
INTERVAL = CONFIG.get("interval", 60)
CFG = CONFIG["cameras"]  # порядок камер = приоритет
spots = json.load(open("spots.json")) if os.path.exists("spots.json") else {}
frames, state, pending = {}, {}, {}
updated = None
wake = threading.Event()
known = {}  # последний известный статус места
log = logging.getLogger("parking")
log.setLevel(logging.INFO)
for handler in (logging.FileHandler("parking.log", encoding="utf-8"), logging.StreamHandler()):
    handler.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%d.%m.%Y %H:%M:%S"))
    log.addHandler(handler)

def grab(cam):
    if "sdk" in cam:
        import sdk
        return sdk.grab(cam["sdk"])
    if "hik" in cam:
        import hik
        return hik.grab(cam["hik"])
    src = cam["source"]
    if src.startswith("http"):
        r = requests.get(src, auth=requests.auth.HTTPDigestAuth(cam["user"], cam["password"]), timeout=10)
        r.raise_for_status()
        return cv2.imdecode(np.frombuffer(r.content, np.uint8), 1)
    if src.startswith("rtsp"):
        cap = cv2.VideoCapture(src)
        ok, img = cap.read()
        cap.release()
        return img if ok else None
    return cv2.imread(src)

def publish():
    """Отправка статусов на внешний сайт (раздел "publish" в config.json)."""
    target = CONFIG.get("publish")
    if not target:
        return
    try:
        requests.post(target["url"].rstrip("/") + "/api/push", timeout=60,
                      headers={"X-Key": target["key"]},
                      json={"spots": state, "updated": updated,
                            "log": get_log(), "map": load_map()}).raise_for_status()
    except Exception as e:
        print("Не удалось отправить на сайт:", e)

def loop():
    global updated
    while True:
        seen = {}
        for name, cam in CFG.items():
            try:
                img = grab(cam)
                if img is None:
                    raise ValueError("нет кадра")
                frames[name] = img
                boxes = detect(img)
                H, W = img.shape[:2]
                for sid, poly in spots.get(name, {}).items():
                    seen.setdefault(sid, occupied(poly, boxes, W, H))
            except Exception as e:
                print(name, "ошибка:", e if type(e) is RuntimeError else type(e).__name__)
        for sid in {s for cam in spots.values() for s in cam}:
            new = seen.get(sid)
            # смена статуса только после двух одинаковых проверок подряд
            if new is None or sid not in state or state[sid] is None or pending.get(sid) == new:
                state[sid] = new
            pending[sid] = new
            now = state[sid]
            if now is not None:
                if sid in known and known[sid] != now:
                    log.info("Место %s %s", sid, "занято (машина приехала)" if now else "освободилось (машина уехала)")
                known[sid] = now
        busy = [v for v in state.values() if v is not None]
        total = (busy.count(False), len(busy))
        if busy and total != known.get(None):  # пишем итог только при изменении
            log.info("Свободно %d из %d", *total)
            known[None] = total
        updated = time.time()
        publish()
        wake.wait(INTERVAL)
        wake.clear()

app = FastAPI()

def local_only(req: Request):
    if os.getenv("RENDER") or req.client.host not in ("127.0.0.1", "::1"):
        raise HTTPException(403)

@app.get("/")
def index():
    return FileResponse("static/index.html")

@app.get("/api/status")
def status():
    return {"spots": state, "updated": updated}

def load_map():
    if not os.path.exists("map.json"):
        return {}
    with open("map.json", encoding="utf-8") as f:
        return json.load(f)

@app.get("/api/log")
def get_log():
    if not os.path.exists("parking.log"):
        return []
    with open("parking.log", encoding="utf-8", errors="replace") as f:
        events = [line.strip() for line in deque(f, 500) if "Место" in line]
    return events[::-1][:50]  # новые сверху

@app.get("/api/map")
def get_map():
    return load_map()

@app.post("/api/map")
def save_map(data: dict, req: Request):
    local_only(req)
    with open("map.json", "w", encoding="utf-8") as f:
        json.dump(data, f)
    return {"ok": True}

@app.get("/map.png")
def map_image():
    if not os.path.exists("map.png"):
        raise HTTPException(404)
    return FileResponse("map.png")

@app.get("/map_edit")
def map_edit(req: Request):
    local_only(req)
    return FileResponse("static/map_edit.html")

@app.get("/markup")
def markup(req: Request):
    local_only(req)
    return FileResponse("static/markup.html")

@app.get("/api/cameras")
def cameras(req: Request):
    local_only(req)
    return {n: spots.get(n, {}) for n in CFG}

@app.get("/api/frame/{name}")
def frame(name: str, req: Request):
    local_only(req)
    if name not in frames:
        raise HTTPException(404)
    return Response(cv2.imencode(".jpg", frames[name])[1].tobytes(), media_type="image/jpeg")

@app.post("/api/spots/{name}")
def save(name: str, data: dict, req: Request):
    local_only(req)
    spots[name] = data
    with open("spots.json", "w") as f:
        json.dump(spots, f)
    for sid in list(state):
        if not any(sid in c for c in spots.values()):
            del state[sid]
    wake.set()
    return {"ok": True}

if __name__ == "__main__":
    if any("hik" in c for c in CFG.values()):
        import hik
        hik.ask()  # пароль спрашиваем до запуска сервера
    if any("sdk" in c for c in CFG.values()):
        import sdk
        sdk.ask()  # берёт настройки из config.json
    threading.Thread(target=loop, daemon=True).start()
    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", 8000)))
