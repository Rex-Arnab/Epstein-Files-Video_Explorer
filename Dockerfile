FROM python:3.13-slim

WORKDIR /app

# Copy only what's needed for the server
COPY server.py .
COPY index.html .
COPY media_files.json .

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/proxy-status')" || exit 1

CMD ["python", "server.py", "8000"]
