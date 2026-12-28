FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 curl
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN curl -fL -o yolox_m.onnx https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_m.onnx
COPY . .
# ссылки на все библиотеки SDK, кроме OpenSSL
RUN mkdir sdklibs && for f in /app/hcnetsdk/*.so*; do case "${f##*/}" in libssl*|libcrypto*) ;; *) ln -s "$f" sdklibs/ ;; esac; done
ENV HOST=0.0.0.0 PYTHONUNBUFFERED=1 LD_LIBRARY_PATH=/app/sdklibs:/app/hcnetsdk/HCNetSDKCom
CMD ["sh", "-c", "cp /etc/secrets/config.json . && exec python app.py"]
