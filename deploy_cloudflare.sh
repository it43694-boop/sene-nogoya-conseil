#!/bin/bash
# Déploiement Agroshop sur Ubuntu + Cloudflare (backend Django + frontend React)
# À exécuter sur le serveur de production.

set -e

PROJECT_DIR=/var/www/agroshop
BACKEND_DIR="$PROJECT_DIR/backend"
FRONTEND_DIR="$PROJECT_DIR/frontend"
VENV_DIR="$BACKEND_DIR/venv"
NGINX_SITE=/etc/nginx/sites-available/agroshop
SYSTEMD_SERVICE=/etc/systemd/system/agroshop.service
SYSTEMD_CELERY=/etc/systemd/system/agroshop-celery.service
SYSTEMD_BEAT=/etc/systemd/system/agroshop-beat.service

if [[ $EUID -ne 0 ]]; then
  echo "Ce script doit être lancé en root ou avec sudo."
  exit 1
fi

echo "1) Installer les dépendances système"
apt update
apt upgrade -y
apt install -y python3.11 python3.11-venv python3-pip postgresql postgresql-contrib nginx redis-server certbot python3-certbot-nginx git nodejs npm

mkdir -p "$PROJECT_DIR"
cd "$PROJECT_DIR"

if [ ! -d "$PROJECT_DIR/.git" ]; then
  echo "Cloner le dépôt dans $PROJECT_DIR"
  git clone <VOTRE_REPO_GIT> "$PROJECT_DIR"
else
  echo "Dépôt déjà présent ; mise à jour"
  git pull origin main
fi

cd "$BACKEND_DIR"

if [ ! -d "$VENV_DIR" ]; then
  python3.11 -m venv "$VENV_DIR"
fi
source "$VENV_DIR/bin/activate"
pip install --upgrade pip
pip install -r requirements.txt

if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "Fichier .env généré. Édite $BACKEND_DIR/.env avant de continuer."
  exit 0
fi

echo "2) Vérifier les variables d'environnement dans .env"

echo "3) Appliquer les migrations et collecter les statiques"
python manage.py migrate --noinput
python manage.py collectstatic --noinput

cd "$FRONTEND_DIR"
npm ci
REACT_APP_API_URL=https://api.agroshop.ml/api npm run build

cd "$BACKEND_DIR"

cat > "$SYSTEMD_SERVICE" <<'EOF'
[Unit]
Description=AgriShop Mali — Django via Gunicorn
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/agroshop/backend
ExecStart=/var/www/agroshop/backend/venv/bin/gunicorn \
    --workers 4 \
    --bind unix:/run/agroshop.sock \
    --timeout 120 \
    agroshop.wsgi:application
Restart=always
EnvironmentFile=/var/www/agroshop/backend/.env

[Install]
WantedBy=multi-user.target
EOF

cat > "$SYSTEMD_CELERY" <<'EOF'
[Unit]
Description=AgriShop Mali — Celery Worker
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/agroshop/backend
ExecStart=/var/www/agroshop/backend/venv/bin/celery -A agroshop worker -l INFO
Restart=always
EnvironmentFile=/var/www/agroshop/backend/.env

[Install]
WantedBy=multi-user.target
EOF

cat > "$SYSTEMD_BEAT" <<'EOF'
[Unit]
Description=AgriShop Mali — Celery Beat
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/agroshop/backend
ExecStart=/var/www/agroshop/backend/venv/bin/celery -A agroshop beat -l INFO
Restart=always
EnvironmentFile=/var/www/agroshop/backend/.env

[Install]
WantedBy=multi-user.target
EOF

cat > "$NGINX_SITE" <<'EOF'
server {
    listen 80;
    server_name agroshop.ml www.agroshop.ml api.agroshop.ml;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name api.agroshop.ml;

    ssl_certificate /etc/letsencrypt/live/api.agroshop.ml/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.agroshop.ml/privkey.pem;

    add_header X-Frame-Options "SAMEORIGIN";
    add_header X-Content-Type-Options "nosniff";
    add_header Strict-Transport-Security "max-age=31536000";

    client_max_body_size 10M;

    location /static/ {
        alias /var/www/agroshop/backend/staticfiles/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    location / {
        proxy_pass http://unix:/run/agroshop.sock;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
    }
}

server {
    listen 443 ssl;
    server_name agroshop.ml www.agroshop.ml;

    ssl_certificate /etc/letsencrypt/live/agroshop.ml/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/agroshop.ml/privkey.pem;

    root /var/www/agroshop/frontend/build;
    index index.html;

    location /service-worker.js {
        expires off;
        add_header Cache-Control "no-cache, no-store";
    }

    location / {
        try_files $uri $uri/ /index.html;
        expires 1h;
    }

    location /static/ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
EOF

ln -sf "$NGINX_SITE" /etc/nginx/sites-enabled/agroshop
rm -f /etc/nginx/sites-enabled/default

systemctl daemon-reload
systemctl enable agroshop agroshop-celery agroshop-beat
systemctl restart agroshop agroshop-celery agroshop-beat nginx || true

if [ -x "$(command -v certbot)" ]; then
  echo "Lancer certbot manuellement si nécessaire :"
  echo "sudo certbot --nginx -d agroshop.ml -d www.agroshop.ml -d api.agroshop.ml"
fi

echo "---"
echo "Déploiement préparé. Vérifie le .env puis démarre les services."
echo "Vérification : systemctl status agroshop nginx"
echo "API : curl https://api.agroshop.ml/api/"
