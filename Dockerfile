FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=10000
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin libglib2.0-0 libgl1 curl && rm -rf /var/lib/apt/lists/*
COPY web_requirements.txt ./web_requirements.txt
RUN pip install --no-cache-dir -r web_requirements.txt
COPY . .
RUN mkdir -p /app/models && curl -fL --retry 3 --connect-timeout 20 -o /app/models/FSRCNN_x2.pb https://raw.githubusercontent.com/Saafke/FSRCNN_Tensorflow/master/models/FSRCNN_x2.pb && test $(stat -c%s /app/models/FSRCNN_x2.pb) -gt 30000 && \
    curl -fL --retry 3 --connect-timeout 20 -o /app/models/colorization_deploy_v2.prototxt https://raw.githubusercontent.com/richzhang/colorization/caffe/colorization/models/colorization_deploy_v2.prototxt && \
    curl -fL --retry 3 --connect-timeout 20 -o /app/models/colorization_release_v2.caffemodel https://huggingface.co/spaces/viveknarayan/Image_Colorization/resolve/main/colorization_release_v2.caffemodel && \
    echo "f5af1e602646328c792e1094f9876fe9cd4c09ac46fa886e5708a1abc89137b1  /app/models/colorization_release_v2.caffemodel" | sha256sum -c - && \
    curl -fL --retry 3 --connect-timeout 20 -o /app/models/pts_in_hull.npy https://github.com/richzhang/colorization/raw/caffe/colorization/resources/pts_in_hull.npy && \
    test $(stat -c%s /app/models/colorization_release_v2.caffemodel) -gt 1000000
EXPOSE 10000
CMD ["sh", "-c", "uvicorn web_app:app --host 0.0.0.0 --port $PORT"]
