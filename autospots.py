"""Автоматическая разметка: python autospots.py 24   (сколько часов наблюдать)
app.py на это время остановите. Ctrl+C - закончить раньше и построить места.
"""
import json, os, shutil, sys, time
from app import CFG, grab
from detector import detect

STEP = 300      # снимок раз в 5 минут
MIN_SEEN = 6    # машина простояла на месте около 30 минут

def add(clusters, box, W, H, turn):
    x, y, w, h = box[:4]
    px, py = (x + w / 2) / W, (y + h * 0.7) / H
    rect = [x / W, y / H, w / W, h / H]
    for c in clusters:
        cx, cy, cw, ch = c["rect"]
        if abs(px - c["p"][0]) < 0.3 * cw and abs(py - c["p"][1]) < 0.3 * ch:
            if c["last"] != turn:
                n = c["n"]
                c["p"] = [(c["p"][0] * n + px) / (n + 1), (c["p"][1] * n + py) / (n + 1)]
                c["rect"] = [(a * n + b) / (n + 1) for a, b in zip(c["rect"], rect)]
                c["n"], c["last"] = n + 1, turn
            return
    clusters.append({"p": [px, py], "rect": rect, "n": 1, "last": turn})

def build(name, clusters, min_seen):
    result = {}
    good = sorted((c for c in clusters if c["n"] >= min_seen),
                  key=lambda c: (round(c["p"][1], 1), c["p"][0]))
    for i, c in enumerate(good, 1):
        (px, py), (_, _, w, h) = c["p"], c["rect"]
        dx, dy = 0.3 * w, 0.18 * h
        result[f"{name}-{i}"] = [[px - dx, py - dy], [px + dx, py - dy],
                                 [px + dx, py + dy], [px - dx, py + dy]]
    return result

def main():
    hours = float(sys.argv[1]) if len(sys.argv) > 1 else 24
    if any("sdk" in c for c in CFG.values()):
        import sdk
        sdk.ask()
    found = {name: [] for name in CFG}
    end, turn = time.time() + hours * 3600, 0
    try:
        while time.time() < end:
            turn += 1
            for name, cam in CFG.items():
                try:
                    img = grab(cam)
                    for box in detect(img):
                        add(found[name], box, img.shape[1], img.shape[0], turn)
                except Exception as e:
                    print(name, "ошибка:", e)
            print(f"проход {turn}:", {n: sum(c['n'] >= MIN_SEEN for c in v) for n, v in found.items()})
            time.sleep(STEP)
    except KeyboardInterrupt:
        pass
    if os.path.exists("spots.json"):
        shutil.copy("spots.json", f"spots_backup_{int(time.time())}.json")
    spots = {n: build(n, v, min(MIN_SEEN, turn)) for n, v in found.items()}
    with open("spots.json", "w") as f:
        json.dump(spots, f)
    print("Сохранено в spots.json:", {n: len(v) for n, v in spots.items()})

if __name__ == "__main__":
    main()
