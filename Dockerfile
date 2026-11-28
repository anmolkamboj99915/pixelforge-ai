FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=10000
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin libglib2.0-0 libgl1 curl && rm -rf /var/lib/apt/lists/*
COPY web_requirements.txt ./web_requirements.txt
RUN pip install --no-cache-dir -r web_requirements.txt
COPY . .
RUN mkdir -p /app/models && curl -fL --retry 3 --connect-timeout 20 -o /app/models/FSRCNN_x2.pb https://raw.githubusercontent.com/Saafke/FSRCNN_Tensorflow/master/models/FSRCNN_x2.pb && test $(stat -c%s /app/models/FSRCNN_x2.pb) -gt 30000
EXPOSE 10000
CMD ["sh", "-c", "uvicorn web_app:app --host 0.0.0.0 --port $PORT"]
