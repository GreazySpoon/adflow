# Use Python 3.12 on Alpine Linux
FROM python:3.12-alpine

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set work directory
WORKDIR /app

# Install system dependencies required for Pillow and Google GenAI
# jpeg-dev, zlib-dev: for Pillow (Image processing)
# build-base, libffi-dev: for compiling python extensions
RUN apk add --no-cache \
    jpeg-dev \
    zlib-dev \
    build-base \
    libffi-dev \
    linux-headers

# Install Python dependencies
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Copy project
COPY . /app/

# Create directory for media (generated assets) and static files
RUN mkdir -p /app/media /app/static

# Expose port
EXPOSE 8000

# Run gunicorn
CMD ["gunicorn", "adflow.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "1", "--timeout", "120"]