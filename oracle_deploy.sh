#!/bin/bash
# Script utile pour préparer une VM Oracle Cloud Free Tier (Ubuntu) et déployer Agroshop backend
# À exécuter sur la VM Oracle (user avec sudo)

set -e

if [[ $EUID -ne 0 ]]; then
  echo "Exécutez avec sudo"
  exit 1
fi

# Mise à jour
apt update && apt upgrade -y

# Installer dépendances
apt install -y python3.11 python3.11-venv python3-pip postgresql postgresql-contrib nginx redis-server git build-essential libpq-dev

# Créer utilisateur www-data si nécessaire
id -u www-data >/dev/null 2>&1 || useradd -m -s /bin/bash www-data

PROJECT_DIR=/var/www/agroshop
mkdir -p $PROJECT_DIR
chown www-data:www-data $PROJECT_DIR

# Cloner le repo
if [ ! -d "$PROJECT_DIR/.git" ]; then
  sudo -u www-data git clone <VOTRE_REPO_GIT> $PROJECT_DIR
else
  cd $PROJECT_DIR
  sudo -u www-data git pull origin main
fi

# Virtualenv et dépendances Python
cd $PROJECT_DIR/backend
python3.11 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Préparer .env
if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "Édite $PROJECT_DIR/backend/.env puis relance ce script pour terminer l'installation.";
  exit 0
fi

# DB migrations
python manage.py migrate --noinput
python manage.py collectstatic --noinput

# Créer systemd service (Gunicorn) — similaire à deploy_cloudflare.sh
cat > /etc/systemd/system/agroshop.service <<'EOF'
[Unit]
Description=AgriShop Django via Gunicorn
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/agroshop/backend
ExecStart=/var/www/agroshop/backend/venv/bin/gunicorn --workers 3 --bind unix:/run/agroshop.sock agroshop.wsgi:application
Restart=always
EnvironmentFile=/var/www/agroshop/backend/.env

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now agroshop

# Nginx configuration
cat > /etc/nginx/sites-available/agroshop <<'EOF'
server {
    listen 80;
    server_name api.agroshop.ml agroshop.ml www.agroshop.ml;
    location /static/ { alias /var/www/agroshop/backend/staticfiles/; }
    location / { proxy_pass http://unix:/run/agroshop.sock; proxy_set_header Host $host; proxy_set_header X-Real-IP $remote_addr; proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for; }
}
EOF

ln -sf /etc/nginx/sites-available/agroshop /etc/nginx/sites-enabled/agroshop
rm -f /etc/nginx/sites-enabled/default
systemctl restart nginx || true

echo "Déploiement initial terminé. Configure certbot pour HTTPS et remplis .env si nécessaire."

