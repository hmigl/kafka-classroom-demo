FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY observer/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY observer ./observer

EXPOSE 8081

CMD ["uvicorn", "observer.servidor:app", "--host", "0.0.0.0", "--port", "8081"]
