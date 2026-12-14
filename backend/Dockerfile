FROM python:3.11-slim

WORKDIR /app

# Copy requirements first so Docker caches the pip install layer
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

ENV PYTHONUNBUFFERED=1
EXPOSE 5000

# Run as a non-root user
RUN useradd --create-home appuser
USER appuser

# gunicorn is a production WSGI server; Flask's built-in server is for development only
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--access-logfile", "-", "app:app"]
