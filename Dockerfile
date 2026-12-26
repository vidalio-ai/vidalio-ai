FROM python:3.12-slim
WORKDIR /app
COPY index.html server.py ./
ENV PORT=10000 NEXORA_DB=/tmp/vidalio.db
EXPOSE 10000
CMD ["python3","server.py"]
