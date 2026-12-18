FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY portal.py store.py manage.py schema.sql ./
COPY templates templates
COPY static static
RUN useradd --system portal
USER portal
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "portal:create_app()"]
