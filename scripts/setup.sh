#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -e .env ]]; then
    echo '.env ya existe; se conserva.'
    exit 0
fi
cp .env.example .env
echo 'Configuración de red creada en .env. Acceso sin contraseña.'
