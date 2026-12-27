FROM python:3.12-slim
RUN groupadd -g 10001 codecompass && useradd --no-log-init -u 10001 -g 10001 -M codecompass && mkdir -p /data /app && chown 10001:10001 /data /app
WORKDIR /app
COPY gateway.py web.py admin.html index.html /app/
USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python3","/app/gateway.py"]
