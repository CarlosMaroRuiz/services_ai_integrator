# Pre-Commit Checklist

Antes de hacer `git push`, verifica:

## ✅ Archivos Críticos NO Subir
- [ ] `.env` NO debe estar en el repo
- [ ] `.env.example` SÍ debe estar (plantilla sin datos reales)
- [ ] `venv/` y `services/chat/venv_chat/` NO deben subirse
- [ ] `logs/` NO debe subirse
- [ ] `uploads/` NO debe subirse (contenido de usuarios)
- [ ] `__pycache__/` y `*.pyc` NO deben subirse
- [ ] Archivos de prueba (`test_*.py`, `check_*.py`) NO deben subirse

## ✅ Archivos Que SÍ Deben Ir
- [ ] `requirements.txt` (dependencias globales)
- [ ] `services/chat/requirements.txt` (dependencias aisladas del chat)
- [ ] `services/chat/setup_chat.bat` (script de setup)
- [ ] `services/chat/Dockerfile` (para producción)
- [ ] `.gitignore` (actualizado)
- [ ] `DEPLOYMENT.md` (guía de despliegue)
- [ ] `README.md` (documentación)
- [ ] Todo el código fuente (`.py`, `.bat`, `.sh`)

## ✅ Verificaciones Rápidas

```bash
# Ver qué archivos se van a commitear
git status

# Ver cambios específicos
git diff

# Ver archivos ignorados (NO deben aparecer en git status)
git status --ignored

# Verificar que .env NO aparece
git status | grep -i ".env" || echo "✅ .env NO está tracked"
```

## ✅ Commit Seguro

```bash
# Agregar archivos
git add .

# Verificar una vez más
git status

# Commit
git commit -m "feat: descripción del cambio"

# Push
git push origin main
```

## 🚨 Si Accidentalmente Subiste .env

```bash
# Remover del historial (PELIGROSO, solo si es necesario)
git rm --cached .env
git commit -m "fix: remove .env from tracking"
git push origin main

# Regenerar TODAS las credenciales que estaban en .env
# Cambiar passwords de DB, Redis, API keys, etc.
```
