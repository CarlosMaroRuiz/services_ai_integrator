#!/usr/bin/env python3
"""
Launcher - Plataforma Educativa Inteligente

Gestor central de microservicios. Maneja inicio, parada y monitoreo de todos los servicios.

MODOS DE EJECUCION:
  PRODUCCION (default): Servicios ejecutan como demonios, logs en archivos
  DESARROLLO (--dev):   Servicios abren en terminal visible, --reload habilitado, sin daemonizar

Uso:
    # MODO PRODUCCION (background daemons, logs en archivos)
    python launcher.py start                 # Iniciar todos los servicios
    python launcher.py start ingestion       # Iniciar servicio especifico

    # MODO DESARROLLO (terminal visible, hot reload)
    # ⚠️ IMPORTANTE: --dev debe venir ANTES del comando
    python launcher.py --dev start           # Iniciar todos en DESARROLLO
    python launcher.py --dev start ingestion # Iniciar un servicio en DESARROLLO
    python launcher.py --dev restart         # Reiniciar en DESARROLLO

    # COMUN A AMBOS MODOS
    python launcher.py stop                  # Detener todos los servicios
    python launcher.py restart               # Reiniciar todos los servicios
    python launcher.py status                # Ver estado de servicios
    python launcher.py logs [servicio]       # Ver logs de un servicio
    python launcher.py config                # Ver configuracion
    python launcher.py version               # Ver version

VARIABLES DE ENTORNO:
    DEVELOPMENT_MODE=true   # Fuerza modo DESARROLLO (equivalente a --dev)
"""

import os
import sys
import json
import subprocess
import time
import signal
import platform
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, field
import argparse
import logging
from datetime import datetime

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class Service:
    """Definicion de un microservicio."""
    name: str
    port: int
    enabled: bool = True
    module: str = ""
    host: str = "0.0.0.0"
    workers: int = 1
    description: str = ""
    process: Optional[subprocess.Popen] = field(default=None, repr=False)

    def __post_init__(self):
        """Validaciones despues de inicializar."""
        if not self.module:
            self.module = f"services.{self.name.lower()}.main"

    def get_url(self) -> str:
        """Obtener URL del servicio."""
        return f"http://localhost:{self.port}"

    def get_health_url(self) -> str:
        """Obtener URL del health check."""
        return f"{self.get_url()}/api/v1/health"


class ServiceLauncher:
    """Gestor central de servicios."""

    VERSION = "1.0.0"
    PLATFORM = platform.system()

    # Definicion de servicios
    SERVICES: List[Service] = [
        Service(
            name="CoreIA",
            port=8000,
            enabled=True,
            module="core_ia.main",
            description="Orquestador central de microservicios (API Gateway)"
        ),
        Service(
            name="Ingestion",
            port=8001,
            enabled=True,
            description="Extraccion de texto, chunking y generacion de embeddings"
        ),
        Service(
            name="Verification",
            port=8002,
            enabled=True,
            description="Deduplicacion y verificacion de documentos"
        ),
        Service(
            name="Classification",
            port=8003,
            enabled=True,
            description="Clasificacion con KMeans, BERTopic y KeyBERT"
        ),
        Service(
            name="Chat",
            port=8004,
            enabled=True,
            module="services.chat.main",  # Se ejecutará con venv_chat aislado
            description="Agente LangGraph ReAct con RAG, Web Search y Generación (env aislado)"
        ),
        Service(
            name="Enrichment",
            port=8005,
            enabled=True,
            description="Enriquecimiento web y busqueda externa (Redis Rate Limiting)"
        ),
        Service(
            name="Generation",
            port=8006,
            enabled=True,
            description="Generacion de materiales educativos (guias, planes de clase)"
        ),
    ]

    def __init__(self, root_dir: Optional[Path] = None, development_mode: bool = False):
        """Inicializar launcher."""
        self.root_dir = root_dir or Path(__file__).parent.absolute()
        self.log_dir = self.root_dir / "logs"
        self.state_file = self.root_dir / ".launcher_state.json"
        self.development_mode = development_mode or os.getenv('DEVELOPMENT_MODE', '').lower() == 'true'

        # Crear directorio de logs
        self.log_dir.mkdir(exist_ok=True)

        logger.info(f"[LAUNCHER] Inicializado")
        logger.info(f"[LAUNCHER] Plataforma: {self.PLATFORM}")
        logger.info(f"[LAUNCHER] Directorio: {self.root_dir}")
        logger.info(f"[LAUNCHER] Modo: {'DESARROLLO' if self.development_mode else 'PRODUCCION'}")

        # Cargar estado previo
        self._load_state()

    def _load_state(self):
        """Cargar estado previo de servicios."""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r') as f:
                    state = json.load(f)
                    logger.debug(f"Estado cargado")
            except Exception as e:
                logger.warning(f"No se pudo cargar estado: {e}")

    def _save_state(self):
        """Guardar estado actual de servicios."""
        try:
            state = {
                "timestamp": datetime.now().isoformat(),
                "services": {
                    s.name: {
                        "enabled": s.enabled,
                        "port": s.port,
                        "running": s.process is not None and s.process.poll() is None
                    }
                    for s in self.SERVICES
                }
            }
            with open(self.state_file, 'w') as f:
                json.dump(state, f, indent=2)
        except Exception as e:
            logger.error(f"Error guardando estado: {e}")

    def start_all(self, services: Optional[List[str]] = None):
        """Iniciar todos los servicios."""
        logger.info("=" * 70)
        logger.info("[START] INICIANDO SERVICIOS")
        logger.info("=" * 70)

        services_to_start = self._filter_services(services)

        if not services_to_start:
            logger.warning("[START] No hay servicios para iniciar")
            return False

        for service in services_to_start:
            if not service.enabled:
                logger.warning(f"[START] {service.name}: DESHABILITADO (omitiendo)")
                continue

            self._start_service(service)
            time.sleep(0.5)

        logger.info("[START] Esperando a que los servicios se inicialicen...")
        time.sleep(3)

        # Verificar status
        self.status(services)

        self._save_state()
        return True

    def stop_all(self, services: Optional[List[str]] = None):
        """Detener todos los servicios."""
        logger.info("=" * 70)
        logger.info("[STOP] DETENIENDO SERVICIOS")
        logger.info("=" * 70)

        services_to_stop = self._filter_services(services)

        for service in services_to_stop:
            self._stop_service(service)

        self._save_state()
        return True

    def restart_all(self, services: Optional[List[str]] = None):
        """Reiniciar servicios."""
        logger.info("[RESTART] REINICIANDO SERVICIOS")
        self.stop_all(services)
        time.sleep(2)
        self.start_all(services)

    def status(self, services: Optional[List[str]] = None):
        """Ver estado de los servicios."""
        services_to_check = self._filter_services(services)

        logger.info("=" * 70)
        logger.info("[STATUS] ESTADO DE SERVICIOS")
        logger.info("=" * 70)

        print("\n{:<20} {:<8} {:<10} {:<25}".format(
            "SERVICIO", "PUERTO", "STATUS", "URL"
        ))
        print("-" * 70)

        for service in services_to_check:
            status = self._check_service_health(service)
            enabled_str = "[OK]" if service.enabled else "[DIS]"
            status_str = "[ON]" if status else "[OFF]"

            print("{:<20} {:<8} {:<10} {:<25}".format(
                f"{enabled_str} {service.name}",
                service.port,
                status_str,
                service.get_url() if status else "N/A"
            ))

        print("\n")

    def logs(self, service_name: Optional[str] = None):
        """Ver logs de un servicio."""
        if not service_name:
            logger.info("[LOGS] Servicios disponibles:")
            for s in self.SERVICES:
                logger.info(f"[LOGS]   - {s.name}")
            return

        log_file = self.log_dir / f"{service_name.lower()}.log"

        if log_file.exists():
            logger.info(f"[LOGS] Ultimos 50 lineas de {service_name}:")
            print("\n" + "=" * 70)
            with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
                for line in lines[-50:]:
                    print(line.rstrip())
            print("=" * 70 + "\n")
        else:
            logger.warning(f"[LOGS] No se encontro log para {service_name}")

    def config(self):
        """Mostrar configuracion de servicios."""
        logger.info("=" * 70)
        logger.info("[CONFIG] CONFIGURACION DE SERVICIOS")
        logger.info("=" * 70)

        print("\n{:<20} {:<8} {:<45} {:<10}".format(
            "SERVICIO", "PUERTO", "DESCRIPCION", "ESTADO"
        ))
        print("-" * 88)

        for service in self.SERVICES:
            status = "[ACTIVO]" if service.enabled else "[INACTIVO]"
            desc = service.description[:42] + "..." if len(service.description) > 45 else service.description

            print("{:<20} {:<8} {:<45} {:<10}".format(
                service.name, service.port, desc, status
            ))

        print("\nInformacion del sistema:")
        print(f"  Plataforma: {self.PLATFORM}")
        print(f"  Directorio: {self.root_dir}")
        print(f"  Logs: {self.log_dir}")
        print(f"  Version Launcher: {self.VERSION}\n")

    def _start_service(self, service: Service):
        """Iniciar un servicio individual."""
        log_file = self.log_dir / f"{service.name.lower()}.log"

        try:
            # Verificar si el puerto ya está en uso
            if self._is_port_in_use(service.port):
                logger.warning(f"[START] {service.name}: Puerto {service.port} ya está en uso")
                logger.warning(f"[START] {service.name}: Omitiendo inicio (servicio probablemente ya corriendo)")
                return

            logger.info(f"[START] Iniciando {service.name} (puerto {service.port})...")

            # Variables de entorno
            env = os.environ.copy()
            env[f"{service.name.upper()}_HOST"] = service.host
            env[f"{service.name.upper()}_PORT"] = str(service.port)
            env[f"{service.name.upper()}_WORKERS"] = str(service.workers)

            if self.development_mode:
                self._start_service_dev(service, log_file, env)
            else:
                self._start_service_production(service, log_file, env)

        except Exception as e:
            logger.error(f"[START] ERROR - {service.name}: {e}")

    def _start_service_dev(self, service: Service, log_file: Path, env: Dict):
        """Iniciar servicio en modo DESARROLLO (terminal visible)."""
        logger.info(f"[DEV] Abriendo terminal para {service.name}...")

        # Configurar Python interpreter
        if service.name == "Chat":
            chat_venv_python = self.root_dir / "services" / "chat" / "venv_chat" / "Scripts" / "python.exe"
            if self.PLATFORM != "Windows":
                chat_venv_python = self.root_dir / "services" / "chat" / "venv_chat" / "bin" / "python"
            
            if chat_venv_python.exists():
                python_exec = str(chat_venv_python)
                logger.info(f"[DEV] Usando Python aislado para Chat: {python_exec}")
            else:
                logger.warning(f"[DEV] venv_chat no encontrado, usando Python global")
                python_exec = sys.executable
        else:
            python_exec = sys.executable

        # Preparar comando uvicorn con --reload
        cmd = [
            python_exec,
            "-m",
            "uvicorn",
            f"{service.module}:app",
            f"--host={service.host}",
            f"--port={service.port}",
            "--reload",
            "--log-level=info"
        ]

        # En Windows, abrir en terminal nueva
        if self.PLATFORM == "Windows":
            # Crear archivo batch temporal para ejecutar en nueva ventana
            batch_file = self.log_dir / f"start_{service.name.lower()}.bat"
            batch_content = f"""@echo off
cd /d "{self.root_dir}"
title {service.name} - Puerto {service.port}
{' '.join(cmd)}
pause
"""
            with open(batch_file, 'w') as f:
                f.write(batch_content)

            # Ejecutar batch en nueva ventana
            # NOTA: start toma el primer argumento entre comillas como titulo
            # Por eso pasamos un titulo explicito antes del comando
            service.process = subprocess.Popen(
                f'start "{service.name}" cmd /k "{batch_file}"',
                shell=True,
                cwd=str(self.root_dir),
                env=env
            )
        else:
            # En Linux/macOS, usar terminal
            if self.PLATFORM == "Darwin":  # macOS
                cmd_str = ' '.join(cmd)
                service.process = subprocess.Popen(
                    f"open -a Terminal --new -- /bin/bash -c 'cd {self.root_dir} && {cmd_str}'",
                    shell=True,
                    env=env
                )
            else:  # Linux
                service.process = subprocess.Popen(
                    ["gnome-terminal", "--"] + cmd,
                    cwd=str(self.root_dir),
                    env=env
                )

        logger.info(f"[DEV] {service.name} abierto en nueva terminal (--reload habilitado)")

    def _start_service_production(self, service: Service, log_file: Path, env: Dict):
        """Iniciar servicio en modo PRODUCCION (background daemon)."""
        logger.info(f"[PROD] Iniciando {service.name} como demonio...")

        # Configurar Python interpreter
        # Chat service usa entorno virtual aislado
        if service.name == "Chat":
            chat_venv_python = self.root_dir / "services" / "chat" / "venv_chat" / "Scripts" / "python.exe"
            if self.PLATFORM != "Windows":
                chat_venv_python = self.root_dir / "services" / "chat" / "venv_chat" / "bin" / "python"
            
            if chat_venv_python.exists():
                python_exec = str(chat_venv_python)
                logger.info(f"[PROD] Usando Python aislado para Chat: {python_exec}")
            else:
                logger.warning(f"[PROD] venv_chat no encontrado, usando Python global")
                logger.warning(f"[PROD] Ejecuta: cd services/chat && setup_chat.bat")
                python_exec = sys.executable
        else:
            python_exec = sys.executable

        # Preparar comando
        cmd = [
            python_exec,
            "-m",
            service.module
        ]

        # Iniciar proceso en background
        with open(log_file, 'a', encoding='utf-8', errors='ignore') as log:
            log.write(f"\n{'='*70}\n")
            log.write(f"Inicio: {datetime.now().isoformat()}\n")
            log.write(f"Python: {python_exec}\n")
            log.write(f"{'='*70}\n\n")

            service.process = subprocess.Popen(
                cmd,
                cwd=str(self.root_dir),
                stdout=log,
                stderr=subprocess.STDOUT,
                env=env,
                text=True
            )

        logger.info(f"[PROD] OK - {service.name} iniciado (PID: {service.process.pid})")

    def _stop_service(self, service: Service):
        """Detener un servicio individual."""
        if service.process is None or service.process.poll() is not None:
            logger.info(f"[STOP] {service.name} no esta corriendo")
            return

        try:
            logger.info(f"[STOP] Deteniendo {service.name} (PID: {service.process.pid})...")

            # Intentar terminar gracefully
            service.process.terminate()

            try:
                service.process.wait(timeout=5)
                logger.info(f"[STOP] OK - {service.name} detenido")
            except subprocess.TimeoutExpired:
                logger.warning(f"[STOP] Forzando cierre de {service.name}...")
                service.process.kill()
                service.process.wait()
                logger.info(f"[STOP] OK - {service.name} cerrado")

            service.process = None

        except Exception as e:
            logger.error(f"[STOP] ERROR - {service.name}: {e}")

    def _is_port_in_use(self, port: int) -> bool:
        """Verificar si un puerto está en uso."""
        try:
            import socket
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex(('localhost', port))
            sock.close()
            return result == 0
        except:
            return False

    def _check_service_health(self, service: Service) -> bool:
        """Verificar si un servicio esta saludable."""
        if service.process is None or service.process.poll() is not None:
            return False

        return self._is_port_in_use(service.port)

    def _filter_services(self, service_names: Optional[List[str]] = None) -> List[Service]:
        """Filtrar servicios por nombre."""
        if service_names is None or len(service_names) == 0:
            return self.SERVICES

        filtered = []
        for name in service_names:
            service = next(
                (s for s in self.SERVICES if s.name.lower() == name.lower()),
                None
            )
            if service:
                filtered.append(service)
            else:
                logger.warning(f"[FILTER] Servicio no encontrado: {name}")

        return filtered

    def handle_signal(self, signum, frame):
        """Manejador de senales (Ctrl+C)."""
        logger.info("\n[SIGNAL] Recibida senal de cierre (Ctrl+C)")
        logger.info("[SIGNAL] Deteniendo todos los servicios...")
        self.stop_all()
        logger.info("[SIGNAL] OK - Todos los servicios detenidos")
        sys.exit(0)


def main():
    """Funcion principal."""
    parser = argparse.ArgumentParser(
        description="Launcher - Plataforma Educativa Inteligente",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
EJEMPLOS:
  python launcher.py start                    # Iniciar todos (modo produccion)
  python launcher.py start --dev              # Iniciar todos (modo desarrollo)
  python launcher.py start --dev ingestion    # Iniciar un servicio en desarrollo
  python launcher.py stop                     # Detener todos
  python launcher.py restart ingestion        # Reiniciar uno
  python launcher.py status                   # Ver estado
  python launcher.py logs classification      # Ver logs
  python launcher.py config                   # Ver configuracion
  python launcher.py version                  # Ver version

MODOS:
  PRODUCCION (default): Servicios ejecutan como demonios, logs en archivos
  DESARROLLO (--dev): Servicios abren en terminal visible, --reload habilitado
        """
    )

    # Flag global para modo desarrollo
    parser.add_argument(
        '--dev',
        action='store_true',
        help='Ejecutar en modo DESARROLLO (terminal visible, --reload habilitado)'
    )

    subparsers = parser.add_subparsers(dest='command', help='Comando')

    # Comando: start
    start_parser = subparsers.add_parser('start', help='Iniciar servicios')
    start_parser.add_argument(
        'services',
        nargs='*',
        help='Servicios a iniciar'
    )

    # Comando: stop
    stop_parser = subparsers.add_parser('stop', help='Detener servicios')
    stop_parser.add_argument(
        'services',
        nargs='*',
        help='Servicios a detener'
    )

    # Comando: restart
    restart_parser = subparsers.add_parser('restart', help='Reiniciar servicios')
    restart_parser.add_argument(
        'services',
        nargs='*',
        help='Servicios a reiniciar'
    )

    # Comando: status
    status_parser = subparsers.add_parser('status', help='Ver estado')
    status_parser.add_argument(
        'services',
        nargs='*',
        help='Servicios a verificar'
    )

    # Comando: logs
    logs_parser = subparsers.add_parser('logs', help='Ver logs')
    logs_parser.add_argument(
        'service',
        nargs='?',
        help='Nombre del servicio'
    )

    # Comando: config
    subparsers.add_parser('config', help='Ver configuracion')

    # Comando: version
    subparsers.add_parser('version', help='Ver version')

    args = parser.parse_args()

    # Crear launcher con modo desarrollo
    launcher = ServiceLauncher(development_mode=args.dev)

    # Registrar manejador de senales
    signal.signal(signal.SIGINT, launcher.handle_signal)

    # Ejecutar comando
    if args.command == 'start':
        launcher.start_all(args.services if args.services else None)
    elif args.command == 'stop':
        launcher.stop_all(args.services if args.services else None)
    elif args.command == 'restart':
        launcher.restart_all(args.services if args.services else None)
    elif args.command == 'status':
        launcher.status(args.services if args.services else None)
    elif args.command == 'logs':
        launcher.logs(args.service)
    elif args.command == 'config':
        launcher.config()
    elif args.command == 'version':
        print(f"Launcher version: {launcher.VERSION}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
