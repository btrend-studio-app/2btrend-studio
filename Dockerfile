FROM python:3.10-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg fontconfig \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY fonts/ /usr/share/fonts/truetype/noto/
RUN fc-cache -f

COPY . .
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

ENV PORT=7860
EXPOSE 7860
CMD ["python3", "app.py"]
