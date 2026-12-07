# Image de MaintAI : le code et ses bibliothèques, sans les données ni le modèle.
# Construire : docker build -t maintai:0.4.0 .

# 1. Image de départ : Linux + Python 3.11 (la même version que sur nos PC), en version légère
FROM python:3.11-slim

# 2. Dossier de travail dans l'image
WORKDIR /app

# 3. Les bibliothèques AVANT le code : cette étape lente reste en cache tant que la liste ne change pas
COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt

# 4. Le code, qui change souvent : en dernier
COPY maintai ./maintai
COPY ui ./ui

# 5. Où chercher le modèle et les données : des dossiers montés au lancement (volumes), pas dans l'image
ENV MAINTAI_MODELS_DIR=/app/models \
    MAINTAI_DATA_PATH=/app/data/sensors.csv

# 6. Le port de l'API ; 0.0.0.0 = toutes les interfaces (127.0.0.1 serait injoignable depuis le PC)
EXPOSE 8000
CMD ["uvicorn", "maintai.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
