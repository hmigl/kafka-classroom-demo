FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY antifraude/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY common ./common
COPY antifraude ./antifraude

CMD ["python", "-m", "antifraude.app"]
