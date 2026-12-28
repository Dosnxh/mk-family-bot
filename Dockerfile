FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bot.py server.py semantic.py services.py menu.json index.html ./
RUN useradd --create-home appuser && mkdir /data && chown appuser /data
USER appuser
ENV HOST=0.0.0.0 PORT=8080 PUBLIC_MODE=1 AI_REQUIRED=1 DATA_DIR=/data
EXPOSE 8080
CMD ["python", "server.py"]
