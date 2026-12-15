FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY transferencias/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY common ./common
COPY transferencias ./transferencias
EXPOSE 8000
CMD ["uvicorn", "transferencias.app:app", "--host", "0.0.0.0", "--port", "8000"]
