FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt requirements-dev.txt constraints.txt ./
RUN pip install -r requirements.txt -c constraints.txt

COPY . .
RUN sed -i 's/\r$//' start.sh && chmod +x start.sh

# Adds the test tools. Not part of the image that runs the site.
FROM base AS test
RUN pip install -r requirements-dev.txt -c constraints.txt
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

FROM base AS app
RUN useradd --system --no-create-home skilllink
USER skilllink
EXPOSE 8000
CMD ["./start.sh"]
