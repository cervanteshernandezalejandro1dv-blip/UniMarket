#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt
python config/manage.py collectstatic --no-input
python config/manage.py migrate
python config/manage.py createsuperuser --noinput || true