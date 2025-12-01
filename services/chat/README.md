# Chat Service - Isolated Dependencies

El servicio de chat tiene dependencias aisladas para evitar conflictos con otros servicios, especialmente debido a LangChain/LangGraph.

## Desarrollo Local (Windows)

### Primera vez - Instalación

```batch
cd services\chat
setup_chat.bat
```

Esto creará un entorno virtual en `services\chat\venv_chat\` con las dependencias específicas del chat.

### Ejecutar el servicio

```batch
cd services\chat
run_chat.bat
```

El servicio estará disponible en `http://localhost:8004`

## Desarrollo Local (Linux/Mac)

### Primera vez - Instalación

```bash
cd services/chat
python -m venv venv_chat
source venv_chat/bin/activate
pip install -r requirements.txt
```

### Ejecutar el servicio

```bash
cd services/chat
source venv_chat/bin/activate
cd ../..
python -m services.chat.main
```

## Despliegue en Servidor (Docker)

### Construir imagen

```bash
docker build -f services/chat/Dockerfile -t chat-service:latest .
```

### Ejecutar contenedor

```bash
docker run -d \
  --name chat-service \
  -p 8004:8004 \
  --env-file .env \
  chat-service:latest
```

### Con Docker Compose

Agregar a `docker-compose.yml`:

```yaml
services:
  chat:
    build:
      context: .
      dockerfile: services/chat/Dockerfile
    ports:
      - "8004:8004"
    env_file:
      - .env
    depends_on:
      - postgres
    restart: unless-stopped
```

## Dependencias Clave

- **LangChain**: 0.3.13
- **LangGraph**: 0.2.59
- **sentence-transformers**: 3.3.1
- **transformers**: 4.47.1 (versión específica para compatibilidad)
- **tokenizers**: 0.21.0 (versión específica)

## Notas

- El entorno virtual está en `.gitignore`
- Solo el servicio de chat necesita estas versiones específicas
- Otros servicios usan `requirements.txt` global
- En producción, usar Docker para máximo aislamiento
