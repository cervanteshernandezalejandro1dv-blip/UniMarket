#!/usr/bin/env bash
# ============================================================
# UniMarket · script de build para Render
# ============================================================
# manage.py vive en config/, por eso los comandos de Django se
# ejecutan después de entrar a esa carpeta.
# En Render configura el Build Command como: bash build.sh
# ============================================================

set -o errexit

echo "==> Instalando dependencias"
pip install -r requirements.txt

echo "==> Recolectando archivos estáticos"
cd config
python manage.py collectstatic --no-input

echo "==> Aplicando migraciones"
python manage.py migrate

echo "==> Build terminado"
