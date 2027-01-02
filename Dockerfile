# Une seule image pour l'API, le surveillant et le simulateur.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./

RUN useradd --no-create-home application
USER application

CMD ["fastapi", "run", "api.py", "--host", "0.0.0.0", "--port", "8000"]
