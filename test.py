import httpx
import asyncio
import logging

# Configuración idéntica a tu Orchestrator
URL = "http://127.0.0.1:8004/api/v1/chat/query"

async def test_connection():
    print(f"[*] Probando conexión directa a: {URL}")
    
    # Payload de prueba falso
    payload = {
        "session_id": "test-session-001",
        "query": "Hola mundo",
        "top_k": 3,
        "threshold": 0.5
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            # 1. Probar Health Check primero (para ver si el servidor vive)
            health_url = "http://127.0.0.1:8004/api/v1/health"
            print(f"[*] Verificando Health en {health_url}...")
            health = await client.get(health_url)
            print(f"    Status Health: {health.status_code} {health.text}")

            # 2. Probar el Endpoint problemático
            print(f"[*] Enviando POST a {URL}...")
            resp = await client.post(URL, json=payload)
            
            if resp.status_code == 200:
                print("[SUCCESS] ✅ El endpoint funciona correctamente.")
                print("Respuesta:", resp.json())
            elif resp.status_code == 404:
                print("[ERROR] ❌ 404 Not Found.")
                print("El servidor corre, pero no encuentra la ruta.")
                print("Verifica que 'uvicorn' se haya reiniciado después de guardar main.py.")
            elif resp.status_code == 422:
                print("[INFO] ⚠️ 422 Validation Error.")
                print("¡Buenas noticias! La ruta EXISTE, pero los datos enviados están mal.")
            else:
                print(f"[ERROR] Status inesperado: {resp.status_code}")
                print(resp.text)

        except httpx.ConnectError:
            print("[FATAL] ⛔ No se pudo conectar a 127.0.0.1:8004. ¿El servicio está apagado?")

if __name__ == "__main__":
    asyncio.run(test_connection())