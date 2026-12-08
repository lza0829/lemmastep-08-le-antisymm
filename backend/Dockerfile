FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
ENV 证明目录=/proofs
ENV 收口耗时上限毫秒=8000
EXPOSE 13010
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "13010"]
