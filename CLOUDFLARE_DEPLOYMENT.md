# Déploiement Cloudflare pour Agroshop

Ce projet est une application Django + React avec des dépendances backend : PostgreSQL, Redis, Celery, S3, mobile money et webhooks.

## 1. Comprendre l'architecture

- `frontend/` : application React statique.
- `backend/` : application Django + API REST + webhooks de paiement.
- `backend/.env.example` : variables d'environnement nécessaires.
- `backend/requirements.txt` : dépendances Python.

## 2. Ce que Cloudflare peut faire

Cloudflare peut gérer :
- DNS et redirection de domaines.
- HTTPS et certificats SSL.
- CDN / cache pour le frontend statique.
- protection DDoS.
- tunnel si tu veux exposer un backend sans adresse IP publique.

Cloudflare Pages peut déployer uniquement le frontend statique.
Le backend Django **ne peut pas être hébergé directement sur Cloudflare Pages**.

## 3. Architecture recommandée

1. Déployer le backend Django sur un serveur ou service compatible Python.
   - VPS Ubuntu, serveur cloud, ou service de conteneurs.
   - Ce serveur héberge PostgreSQL, Redis, Gunicorn, Celery, Nginx.
2. Déployer le frontend React sur Cloudflare Pages ou via Nginx + CDN.
3. Utiliser Cloudflare DNS pour :
   - `agroshop.ml` / `www.agroshop.ml` → frontend.
   - `api.agroshop.ml` → backend Django.
4. Protéger les endpoints API et webhooks avec Cloudflare, en prenant soin de laisser les webhooks joindre `api.agroshop.ml`.

## 4. Déploiement backend (serveur Ubuntu recommandé)

### A. Préparer le serveur

1. Installer les paquets système :

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3.11 python3-pip python3-venv postgresql postgresql-contrib nginx redis-server certbot python3-certbot-nginx git
```

2. Créer la base PostgreSQL :

```bash
sudo -u postgres psql
CREATE DATABASE agroshop_db;
CREATE USER agroshop_user WITH PASSWORD 'mot_de_passe_fort';
GRANT ALL PRIVILEGES ON DATABASE agroshop_db TO agroshop_user;
\q
```

### B. Installer l'application

```bash
cd /var/www/agroshop
git clone <ton-repo> .
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Éditer `backend/.env` et renseigner :
- `DEBUG=False`
- `ALLOWED_HOSTS=agroshop.ml,www.agroshop.ml,api.agroshop.ml`
- `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`
- `REDIS_URL=redis://localhost:6379/0`
- variables mobile money : `ORANGE_*`, `WAVE_*`, `MOOV_*`
- `WEBHOOK_SECRET`
- SMTP et AWS S3 si utilisés.
- `SITE_URL=https://agroshop.ml`
- `API_URL=https://api.agroshop.ml`

### C. Migrer et construire

```bash
python manage.py migrate
python manage.py collectstatic --noinput
```

### D. Frontend build

```bash
cd ../frontend
npm ci
npm run build
```

### E. Service Gunicorn

Créer un service systemd `/etc/systemd/system/agroshop.service` :

```ini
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
```

Puis :

```bash
sudo systemctl daemon-reload
sudo systemctl enable agroshop
sudo systemctl start agroshop
```

### F. Nginx

Configurer Nginx avec `api.agroshop.ml` et `agroshop.ml` :

- `api.agroshop.ml` → proxy vers Gunicorn socket + `/static/` de Django.
- `agroshop.ml` → servir `/var/www/agroshop/frontend/build` et router vers `index.html`.

### G. HTTPS

```bash
sudo certbot --nginx -d agroshop.ml -d www.agroshop.ml -d api.agroshop.ml
```

## 5. Déploiement frontend sur Cloudflare Pages

Si tu veux utiliser Cloudflare Pages pour le frontend statique :

- connecter ton dépôt GitHub/GitLab à Cloudflare Pages.
- build command : `npm ci && npm run build`
- output directory : `frontend/build`
- configurer `REACT_APP_API_URL=https://api.agroshop.ml/api`
- sur Pages, définir le domaine `agroshop.ml`.

L’API continue à être servie par le backend et le frontend peut être proxifié par Cloudflare.

## 6. Cloudflare DNS et mode proxy

- `A record` pour `agroshop.ml` et `www.agroshop.ml` vers IP du serveur.
- `CNAME` ou `A` pour `api.agroshop.ml` vers serveur.
- Cloudflare peut activer l’orange cloud pour le frontend.
- Pour `api.agroshop.ml`, mieux vaut commencer en `DNS only` si tu as des problèmes de webhook.
- Si le backend est stable, tu peux activer le proxy Cloudflare pour `api.agroshop.ml` aussi.

## 7. Points critiques pour que cela marche

- Le backend doit être accessible publiquement pour les webhooks mobile money.
- `ALLOWED_HOSTS` doit contenir les domaines front et API.
- `DEBUG=False` en production.
- `collectstatic` doit être exécuté.
- `Gunicorn` et `Nginx` doivent tourner.
- `Redis` doit être disponible si Celery est utilisé.
- `SITE_URL` / `API_URL` doivent pointer vers les bons domaines.

## 8. Si tu veux un déploiement Cloudflare complet

Tu as deux options :

1. `frontend` sur Cloudflare Pages + backend sur un serveur séparé.
2. Backend sur serveur + Cloudflare DNS/proxy + Cloudflare Tunnel si tu n’as pas d’IP publique.

### Remarque importante

Cloudflare ne peut pas exécuter Django directement. Le backend doit rester sur un serveur ou un service capable de faire tourner Python.

---

Si tu veux, je peux maintenant te générer la configuration Nginx exacte et les commandes shell prêtes à copier pour ton serveur Ubuntu.