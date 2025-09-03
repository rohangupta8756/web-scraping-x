FROM python:3.11-slim

# Install system dependencies (for spacy, nltk, etc.)
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    python3-dev \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements first (layer caching!)
COPY requirements.txt .

# Upgrade pip and install dependencies
RUN pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

RUN python -m spacy download en_core_web_sm
# Copy the rest of the app
COPY . .

# Expose FastAPI port
EXPOSE 8000

# Default command for API container
CMD ["uvicorn", "src.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
