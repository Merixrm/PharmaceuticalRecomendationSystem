# ======================================================================
# Pharmacy Recommendation System - Python image
#
# Runs the command-line tools (main.py, src/evaluation.py and the tests).
# The private input data is not baked into the image: mount Data/ at
# /app/Data at run time (docker-compose.yml does this).
# ======================================================================
FROM python:3.12-slim

# MPLBACKEND=Agg: no display in a container; charts are rendered off-screen
#   instead of opening windows that would block execution.
# TZ: live reorder reminders compare naive sales timestamps with the local
#   clock, so the container time zone must match the sales data.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MPLBACKEND=Agg \
    TZ=UTC

# tzdata makes any TZ value (for example Asia/Tehran) resolvable.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY main.py .
COPY src/ src/
COPY tests/ tests/

CMD ["python", "main.py"]
