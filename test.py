import subprocess
import os
import sys

# Rango de puertos
START_PORT = 8000
END_PORT = 8006

def obtener_pids_puerto(port):
    """
    Usa netstat para buscar el PID (Process ID) que ocupa un puerto.
    """
    pids = set()
    try:
        # Ejecuta netstat filtrando por el puerto
        # -a: Muestra todas las conexiones
        # -n: Muestra direcciones y puertos en formato numérico
        # -o: Muestra el PID dueño del proceso
        cmd = f'netstat -ano | findstr :{port}'
        
        # Ejecutamos el comando ocultando la ventana
        process = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        stdout, stderr = process.communicate()
        
        salida = stdout.decode('utf-8', errors='ignore').strip()
        
        if not salida:
            return pids

        # Parsear la salida de netstat línea por línea
        # Ejemplo de línea: "  TCP    127.0.0.1:8000    0.0.0.0:0    LISTENING    12345"
        for linea in salida.split('\n'):
            partes = linea.split()
            # El PID es usualmente el último elemento en netstat -ano
            if len(partes) >= 5:
                # Verificamos que el puerto coincida exactamente para evitar falsos positivos
                # (ej: evitar matar puerto 18000 si buscamos 8000)
                direccion_local = partes[1]
                if f":{port}" in direccion_local:
                    pid = partes[-1]
                    if pid.isdigit() and pid != '0': # '0' es System Idle
                        pids.add(pid)
                        
    except Exception as e:
        print(f"❌ Error buscando en puerto {port}: {e}")
        
    return pids

def matar_proceso(pid):
    """
    Usa taskkill para forzar el cierre del proceso por PID.
    """
    try:
        print(f"   🔪 Matando proceso con PID: {pid}...")
        # /F = Forzar, /T = Terminar procesos hijos (Tree)
        cmd = f"taskkill /F /PID {pid} /T"
        subprocess.run(cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"      ✅ PID {pid} eliminado.")
    except Exception as e:
        print(f"      ❌ No se pudo matar PID {pid}: {e}")

def limpiar_puertos():
    print(f"🛡️  Iniciando limpieza de puertos {START_PORT} - {END_PORT} en Windows...\n")
    
    total_liberados = 0
    
    for port in range(START_PORT, END_PORT + 1):
        print(f"🔍 Escaneando puerto {port}...")
        pids = obtener_pids_puerto(port)
        
        if not pids:
            print(f"   🆗 Puerto {port} libre.")
        else:
            for pid in pids:
                matar_proceso(pid)
                total_liberados += 1

    print("-" * 30)
    print(f"✨ Proceso terminado. Total de procesos eliminados: {total_liberados}")

if __name__ == "__main__":
    limpiar_puertos()