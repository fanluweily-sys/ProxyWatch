FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=1000:1001 *.py ./
COPY --chown=1000:1001 static static
USER 1000:1001
CMD ["python","serve.py"]
