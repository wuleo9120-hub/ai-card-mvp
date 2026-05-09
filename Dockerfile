FROM python:3.11-slim

WORKDIR /app

COPY . .

ENV HOST=0.0.0.0
ENV PORT=10000
ENV DATA_DIR=/data

EXPOSE 10000

CMD ["python", "server.py"]
