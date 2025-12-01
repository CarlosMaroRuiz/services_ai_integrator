#!/usr/bin/env python3
"""
Setup Script - Configuración centralizada del proyecto
=====================================================

Este script automatiza la instalación de dependencias y configuración
inicial para desplegar TODOS los microservicios en UNA SOLA MÁQUINA.

Uso:
    python setup.py
"""

import os
import sys
import subprocess
from pathlib import Path


def print_header(text):
    """Print formatted header."""
    print("\n" + "=" * 70)
    print(f"  {text}")
    print("=" * 70 + "\n")


def check_python_version():
    """Check Python version."""
    print_header("Verificando versión de Python")

    if sys.version_info < (3, 8):
        print("❌ Python 3.8+ requerido")
        sys.exit(1)

    print(f"✓ Python {sys.version.split()[0]} detectado")


def check_venv():
    """Check if virtual environment exists."""
    print_header("Verificando entorno virtual")

    venv_path = Path("venv")

    if venv_path.exists():
        print(f"✓ Entorno virtual encontrado en: {venv_path.absolute()}")
        return True
    else:
        print(f"⚠ Entorno virtual no encontrado en: {venv_path.absolute()}")
        return False


def create_venv():
    """Create virtual environment."""
    print_header("Creando entorno virtual centralizado")

    try:
        subprocess.run(
            [sys.executable, "-m", "venv", "venv"],
            check=True,
            capture_output=True
        )
        print("✓ Entorno virtual creado exitosamente")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error creando entorno virtual: {e}")
        return False


def get_pip_executable():
    """Get pip executable path."""
    if sys.platform == "win32":
        return Path("venv/Scripts/pip.exe")
    else:
        return Path("venv/bin/pip")


def install_dependencies():
    """Install dependencies from requirements.txt."""
    print_header("Instalando dependencias centralizadas")

    pip_exe = get_pip_executable()
    requirements_file = Path("requirements.txt")

    if not requirements_file.exists():
        print(f"❌ Archivo no encontrado: {requirements_file}")
        return False

    try:
        print(f"Instalando desde: {requirements_file.absolute()}\n")
        subprocess.run(
            [str(pip_exe), "install", "-r", str(requirements_file)],
            check=True
        )
        print("\n✓ Dependencias instaladas exitosamente")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error instalando dependencias: {e}")
        return False


def check_env_file():
    """Check if .env file exists."""
    print_header("Verificando configuración (.env)")

    env_file = Path(".env")
    env_example = Path(".env.example")

    if env_file.exists():
        print(f"✓ Archivo .env encontrado")
        return True
    else:
        print(f"⚠ Archivo .env no encontrado")
        if env_example.exists():
            print(f"\nOpciones:")
            print(f"  1. Copiar .env.example: cp .env.example .env")
            print(f"  2. Editar manualmente los valores en .env")
        return False


def verify_structure():
    """Verify project structure."""
    print_header("Verificando estructura del proyecto")

    required_files = [
        "requirements.txt",
        ".env.example",
        "launcher.py",
    ]

    required_dirs = [
        "services",
        "core",
        "core_ia",
    ]

    all_ok = True

    print("Archivos requeridos:")
    for file in required_files:
        path = Path(file)
        status = "✓" if path.exists() else "❌"
        print(f"  {status} {file}")
        if not path.exists():
            all_ok = False

    print("\nDirectorios requeridos:")
    for dir_name in required_dirs:
        path = Path(dir_name)
        status = "✓" if path.is_dir() else "❌"
        print(f"  {status} {dir_name}/")
        if not path.is_dir():
            all_ok = False

    return all_ok


def print_next_steps():
    """Print next steps for the user."""
    print_header("Próximos pasos")

    print("1. Configurar .env:")
    print("   cp .env.example .env")
    print("   # Editar .env con tus credenciales\n")

    print("2. Activar entorno virtual:")
    if sys.platform == "win32":
        print("   venv\\Scripts\\activate\n")
    else:
        print("   source venv/bin/activate\n")

    print("3. Iniciar servicios en modo desarrollo:")
    print("   python launcher.py --dev start\n")

    print("4. O iniciar servicio específico:")
    print("   python launcher.py --dev start classification\n")


def main():
    """Main setup function."""
    print("\n")
    print("╔" + "=" * 68 + "╗")
    print("║" + " " * 68 + "║")
    print("║" + "  SETUP - Plataforma Educativa Inteligente (Centralizado)".center(68) + "║")
    print("║" + " " * 68 + "║")
    print("╚" + "=" * 68 + "╝")

    # Check Python version
    check_python_version()

    # Verify structure
    if not verify_structure():
        print("\n❌ Estructura del proyecto incompleta")
        sys.exit(1)

    # Create venv if needed
    if not check_venv():
        if not create_venv():
            sys.exit(1)

    # Install dependencies
    if not install_dependencies():
        sys.exit(1)

    # Check .env file
    check_env_file()

    # Print next steps
    print_next_steps()

    print("\n✅ Setup completado exitosamente\n")


if __name__ == "__main__":
    main()
