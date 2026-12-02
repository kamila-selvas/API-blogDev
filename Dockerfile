# ==============================================================================
# Dockerfile para cms-core-api (API 1)
# Construcción en Python 3.12-slim con usuario no privilegiado para máxima seguridad
# ==============================================================================
FROM python:3.12-slim

# Evitar escritura de bytecode .pyc y habilitar salida estándar sin búfer
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Instalar dependencias del sistema mínimas necesarias para compilación y utilidades de BD
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Crear usuario y grupo sin privilegios
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Copiar manifiesto de dependencias e instalar
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copiar el código fuente completo de la aplicación
COPY --chown=appuser:appuser . /app

# Cambiar al usuario no privilegiado
USER appuser

# Exponer el puerto del servidor HTTP
EXPOSE 8000

# Endpoint de comprobación de salud para contenedores
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1

# Comando de inicio del servidor ASGI Uvicorn
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
