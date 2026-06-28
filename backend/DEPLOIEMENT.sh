# AGROSHOP MALI — Guide de déploiement complet
# Du développement local à la production

## ═══════════════════════════════════════
## 1. INSTALLATION EN LOCAL (développement)
## ═══════════════════════════════════════

# Prérequis : Python 3.11+, Node.js 18+, PostgreSQL 15+, Redis

# --- BACKEND ---

# 1. Cloner et préparer l'environnement
cd agroshop/backend
python3 -m venv venv
source venv/bin/activate              # Linux/Mac
# venv\Scripts\activate              # Windows

# 2. Installer les dépendances
pip install -r requirements.txt

# 3. Configurer les variables d'environnement
cp .env.example .env
# → Éditer .env avec vos vraies valeurs

# 4. Créer la base de données
createdb agroshop_db                  # PostgreSQL doit être lancé
python manage.py migrate              # Crée toutes les tables

# 5. Créer l'admin
python manage.py createsuperuser

# 6. Charger des données de test (optionnel)
python manage.py loaddata fixtures/produits_mali.json

# 7. Lancer le serveur de développement
python manage.py runserver

# --- CELERY (dans un terminal séparé) ---
redis-server                          # Lancer Redis
celery -A agroshop worker -l INFO    # Worker Celery
celery -A agroshop beat -l INFO      # Scheduler Celery

# --- FRONTEND ---
cd agroshop/frontend
npm install
cp .env.example .env.local
# REACT_APP_API_URL=http://localhost:8000/api
npm start                             # http://localhost:3000


## ═══════════════════════════════════════
## 2. DÉPLOIEMENT EN PRODUCTION (DigitalOcean)
## ═══════════════════════════════════════

# Serveur recommandé : DigitalOcean Droplet Ubuntu 22.04
# Taille : 2 vCPU, 4 GB RAM, 80 GB SSD (25 USD/mois)
# Région : Frankfurt (le plus proche du Mali avec bonne latence)

# --- SERVEUR ---

# Mise à jour et dépendances système
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3.11 python3-pip python3-venv \
    postgresql postgresql-contrib nginx redis-server certbot \
    python3-certbot-nginx git

# --- BASE DE DONNÉES POSTGRESQL ---

sudo -u postgres psql
CREATE DATABASE agroshop_db;
CREATE USER agroshop_user WITH PASSWORD 'mot_de_passe_fort';
GRANT ALL PRIVILEGES ON DATABASE agroshop_db TO agroshop_user;
\q

# --- APPLICATION ---

git clone https://github.com/votre-repo/agroshop.git /var/www/agroshop
cd /var/www/agroshop/backend

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Variables d'environnement de production
cp .env.example .env
nano .env
# → DEBUG=False, vraies clés API, vrai domaine

python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser

# --- GUNICORN (serveur WSGI) ---

# /etc/systemd/system/agroshop.service
cat > /etc/systemd/system/agroshop.service << 'EOF'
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

# --- CELERY ---

cat > /etc/systemd/system/agroshop-celery.service << 'EOF'
[Unit]
Description=AgriShop Mali — Celery Worker
After=network.target

[Service]
User=www-data
WorkingDirectory=/var/www/agroshop/backend
ExecStart=/var/www/agroshop/backend/venv/bin/celery \
    -A agroshop worker -l INFO
Restart=always
EnvironmentFile=/var/www/agroshop/backend/.env

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/agroshop-beat.service << 'EOF'
[Unit]
Description=AgriShop Mali — Celery Beat (tâches planifiées)
After=network.target

[Service]
User=www-data
WorkingDirectory=/var/www/agroshop/backend
ExecStart=/var/www/agroshop/backend/venv/bin/celery \
    -A agroshop beat -l INFO
Restart=always
EnvironmentFile=/var/www/agroshop/backend/.env

[Install]
WantedBy=multi-user.target
EOF

systemctl enable agroshop agroshop-celery agroshop-beat
systemctl start agroshop agroshop-celery agroshop-beat

# --- NGINX ---

cat > /etc/nginx/sites-available/agroshop << 'EOF'
# Redirection HTTP → HTTPS
server {
    listen 80;
    server_name agroshop.ml www.agroshop.ml api.agroshop.ml;
    return 301 https://$host$request_uri;
}

# API Django
server {
    listen 443 ssl;
    server_name api.agroshop.ml;

    ssl_certificate /etc/letsencrypt/live/api.agroshop.ml/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.agroshop.ml/privkey.pem;

    # Sécurité
    add_header X-Frame-Options "SAMEORIGIN";
    add_header X-Content-Type-Options "nosniff";
    add_header Strict-Transport-Security "max-age=31536000";

    client_max_body_size 10M;    # Pour les photos produits

    location / {
        proxy_pass http://unix:/run/agroshop.sock;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
    }

    location /static/ {
        alias /var/www/agroshop/backend/staticfiles/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}

# Frontend React (fichiers statiques)
server {
    listen 443 ssl;
    server_name agroshop.ml www.agroshop.ml;

    ssl_certificate /etc/letsencrypt/live/agroshop.ml/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/agroshop.ml/privkey.pem;

    root /var/www/agroshop/frontend/build;
    index index.html;

    # PWA — Service Worker
    location /service-worker.js {
        expires off;
        add_header Cache-Control "no-cache, no-store";
    }

    # React Router — toutes les routes vers index.html
    location / {
        try_files $uri $uri/ /index.html;
        expires 1h;
    }

    # Assets (JS, CSS, images) — cache long
    location /static/ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
EOF

ln -s /etc/nginx/sites-available/agroshop /etc/nginx/sites-enabled/
nginx -t && systemctl reload nginx

# --- HTTPS avec Let's Encrypt (gratuit) ---
certbot --nginx -d agroshop.ml -d www.agroshop.ml
certbot --nginx -d api.agroshop.ml

# --- BUILD FRONTEND ---
cd /var/www/agroshop/frontend
npm ci
REACT_APP_API_URL=https://api.agroshop.ml/api npm run build

# --- VÉRIFICATION ---
systemctl status agroshop
systemctl status agroshop-celery
curl https://api.agroshop.ml/api/categories/   # Doit retourner du JSON


## ═══════════════════════════════════════
## 3. SAUVEGARDES AUTOMATIQUES (CRITIQUE)
## ═══════════════════════════════════════

# Script de sauvegarde quotidienne
cat > /usr/local/bin/backup-agroshop.sh << 'EOF'
#!/bin/bash
DATE=$(date +%Y-%m-%d)
BACKUP_DIR="/var/backups/agroshop"
mkdir -p $BACKUP_DIR

# Sauvegarde PostgreSQL
pg_dump -U agroshop_user agroshop_db | gzip > $BACKUP_DIR/db-$DATE.sql.gz

# Garder seulement les 30 derniers jours
find $BACKUP_DIR -name "db-*.sql.gz" -mtime +30 -delete

echo "Backup agroshop effectué: $DATE"
EOF

chmod +x /usr/local/bin/backup-agroshop.sh

# Planifier dans cron
echo "0 3 * * * /usr/local/bin/backup-agroshop.sh" | crontab -


## ═══════════════════════════════════════
## 4. MONITORING
## ═══════════════════════════════════════

# Vérifier les logs en temps réel
journalctl -u agroshop -f          # Logs Django
journalctl -u agroshop-celery -f   # Logs Celery
tail -f /var/log/nginx/error.log   # Logs Nginx

# Statut des services
systemctl status agroshop agroshop-celery agroshop-beat nginx redis


## ═══════════════════════════════════════
## 5. MISE À JOUR DE L'APPLICATION
## ═══════════════════════════════════════

cd /var/www/agroshop
git pull origin main

# Backend
source backend/venv/bin/activate
pip install -r backend/requirements.txt
python backend/manage.py migrate
python backend/manage.py collectstatic --noinput
systemctl restart agroshop agroshop-celery

# Frontend
cd frontend
npm ci
REACT_APP_API_URL=https://api.agroshop.ml/api npm run build

echo "✅ Mise à jour terminée"
