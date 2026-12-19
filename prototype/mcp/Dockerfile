# The artefacts are mounted read-only at run time; only the server is in the image.
FROM python:3.12-slim
WORKDIR /app/mcp
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY *.py ./
RUN useradd --no-create-home gov
USER gov
CMD ["python", "server.py"]
