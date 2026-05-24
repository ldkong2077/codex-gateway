FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV GATEWAY_PORT=8899
ENV GATEWAY_HOST=0.0.0.0

EXPOSE 8899

CMD ["python", "main.py"]
