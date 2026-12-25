FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN adduser --disabled-password --no-create-home --gecos "" django-user \
    && mkdir -p /vol/media \
    && chown django-user:django-user /vol/media

USER django-user

EXPOSE 8000
