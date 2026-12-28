Установка (Windows)
1. pip install -r requirements.txt
2. Рядом с app.py положите yolox_m.onnx:
   https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_m.onnx
3. В папку hcnetsdk скопируйте всё из lib Hikvision Device Network SDK (Win64).
4. Если config.json ещё нет, скопируйте config.example.json в config.json и впишите логин и пароль.

Запуск
python sdk.py 12 2 5 6    проверка камер
python autospots.py 10    авторазметка (app.py остановить; Ctrl+C - закончить раньше)
python app.py             сервис

Страницы
http://127.0.0.1:8000            карта, места и события
http://127.0.0.1:8000/markup     разметка на камерах (Shift+клик удалить, Ctrl+клик переименовать)
http://127.0.0.1:8000/map_edit   расстановка мест на карте (фон: map.png)

Свои файлы, их не удалять: config.json, spots.json, map.json, map.png, parking.log

Linux (Ubuntu, x86-64)
1. sudo apt install python3-venv
2. python3 -m venv venv && . venv/bin/activate
3. pip install -r requirements.txt
4. Скачайте Device Network SDK для Linux 64-bit и скопируйте всё из lib в папку hcnetsdk.
5. LD_LIBRARY_PATH=$PWD/hcnetsdk:$PWD/hcnetsdk/HCNetSDKCom python sdk.py 12 2 5 6
6. LD_LIBRARY_PATH=$PWD/hcnetsdk:$PWD/hcnetsdk/HCNetSDKCom python app.py
Переносите свои config.json, spots.json, map.json, map.png и yolox_m.onnx.
