FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

WORKDIR /app

ARG TARGETPLATFORM
COPY linux-amd64-cp312.requirements.lock .
RUN test "$TARGETPLATFORM" = linux/amd64 && test "$(dpkg --print-architecture)" = amd64 && \
    python -m pip install --no-cache-dir --require-hashes --only-binary=:all: \
    -r linux-amd64-cp312.requirements.lock

COPY . .

EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
