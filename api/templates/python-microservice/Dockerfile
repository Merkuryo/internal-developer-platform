FROM python:{{python_version}}-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE {{port}}

USER nobody
CMD ["python", "main.py"]
