FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Serves the published data files (static). Rebuild needs .cache/*.csv downloaded from Context Flow.
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--directory", "public"]
