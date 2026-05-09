FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml README.md ./

RUN uv pip install --system \
    "fastapi[standard]>=0.136.1" \
    "uvicorn[standard]>=0.46.0" \
    "python-jose[cryptography]>=3.3.0" \
    "passlib>=1.7.4" \
    "pydantic[email]>=2.11.0" \
    "boto3>=1.34.0"

COPY app ./app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]