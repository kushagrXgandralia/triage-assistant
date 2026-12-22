FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Only the app. No sample data, expected outcomes or secrets go into the image.
COPY triage ./triage
RUN useradd --uid 1000 app && mkdir runs && chown app runs
USER app
ENTRYPOINT ["python", "-m", "triage"]
