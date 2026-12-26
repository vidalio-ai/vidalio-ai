FROM python:3.12-slim
WORKDIR /app
COPY index.html server.py ./
ENV PORT=10000 VIDALIO_DB=/tmp/vidalio.db
EXPOSE 10000
CMD ["python3","server.py"]
