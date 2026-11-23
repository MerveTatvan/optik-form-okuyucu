# Web arayüzünü tek komutla çalıştırmak için:
#   docker build -t optik-form .
#   docker run -p 5000:5000 optik-form
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN sed -i 's/^opencv-python/opencv-python-headless/' requirements.txt && pip install --no-cache-dir -r requirements.txt gunicorn
COPY . .
ENV OMR_DATA_DIR=/app/web_data
EXPOSE 5000
CMD ["gunicorn", "-b", "0.0.0.0:5000", "-w", "2", "--timeout", "300", "webapp:create_app()"]
