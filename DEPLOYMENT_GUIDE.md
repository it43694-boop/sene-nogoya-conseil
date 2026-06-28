# 🚀 Guide Complet de Déploiement du Backend Agroshop

## Architecture
- **Frontend** : Cloudflare Pages ✅ (déjà déployé)
- **Backend** : Django sur Render + PostgreSQL Supabase
- **Base de données** : Supabase PostgreSQL ✅ (prêt)

---

## Étape 1 : Préparer GitHub

Le backend doit être sur GitHub pour que Render puisse le déployer.

### 1.1 Initialiser Git (si pas encore fait)
```bash
cd shop-agristock
git init
git add .
git commit -m "Initial commit - Agroshop backend + frontend"
git branch -M main
```

### 1.2 Créer un dépôt GitHub
1. Va sur https://github.com/new
2. Crée un repo `shop-agristock`
3. Suis les instructions pour pousser ton code :
```bash
git remote add origin https://github.com/TON_USERNAME/shop-agristock.git
git push -u origin main
```

---

## Étape 2 : Déployer sur Render

### 2.1 Créer un compte Render
1. Va sur https://render.com
2. Clique **Sign Up** → **GitHub**
3. Connecte-toi avec GitHub

### 2.2 Créer un nouveau service Web
1. Va sur https://dashboard.render.com
2. Clique **New +** → **Web Service**
3. Cherche ton repo `shop-agristock` et clique **Connect**

### 2.3 Configuration du service Web

**Name** : `agroshop-backend`

**Environment** : `Python 3`

**Build Command** :
```bash
pip install -r backend/requirements.txt && python backend/manage.py migrate --noinput && python backend/manage.py collectstatic --noinput
```

**Start Command** :
```bash
gunicorn -w 4 -b 0.0.0.0:$PORT backend/agroshop/wsgi:application
```

**Root Directory** : (laisser vide ou laisser par défaut)

### 2.4 Variables d'environnement

Clique sur **Environment** et ajoute ces variables (copy-paste dans le formulaire) :

```
DEBUG=False
ALLOWED_HOSTS=agroshop-backend.onrender.com
SECRET_KEY=django-insecure-generate-a-very-long-random-string-here-at-least-50-chars
DATABASE_URL=postgresql://postgres:ist200119%40saran@db.ocjdkwthyddefcptbyyh.supabase.co:5432/postgres?sslmode=require
REDIS_URL=redis://localhost:6379/0
SITE_URL=https://agroshop-backend.onrender.com
API_URL=https://agroshop-backend.onrender.com/api
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=it43694@gmail.com
EMAIL_HOST_PASSWORD=ton-mot-de-passe-app-gmail
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=it43694@gmail.com
SUPPORT_EMAIL=it43694@gmail.com
```

**Important** :
- Remplace `SECRET_KEY` avec une vraie clé secrète (génère une longue chaîne aléatoire)
- Remplace `EMAIL_HOST_PASSWORD` avec ton mot de passe Gmail ou un mot de passe d'app

### 2.5 Lancer le déploiement
Clique **Deploy** et attends ~5-10 minutes.

Une fois déployé, tu auras une URL comme : `https://agroshop-backend.onrender.com`

---

## Étape 3 : Pointer le frontend vers le backend

### 3.1 Mettre à jour la variable d'environnement du frontend

Dans [frontend/src/services/api.js](frontend/src/services/api.js), change :
```javascript
const API_BASE = process.env.REACT_APP_API_URL || 
  (window.location.hostname === 'localhost' 
    ? 'http://localhost:8000/api' 
    : 'https://agroshop-backend.onrender.com/api');
```

### 3.2 Redéployer le frontend sur Cloudflare Pages
```bash
cd frontend
npm run build
```

Pousse les changements sur GitHub, Cloudflare se redéploiera automatiquement.

---

## Étape 4 : Configurer Cloudflare DNS (optionnel mais recommandé)

Si tu veux un domaine personnalisé :

### 4.1 Ajouter les domaines à Render
1. Va dans ton service Render (`agroshop-backend`)
2. Clique **Settings**
3. Va dans **Custom Domains**
4. Ajoute : `api.agroshop.ml`

### 4.2 Pointer Cloudflare vers Render
1. Va dans Cloudflare DNS
2. Ajoute un enregistrement CNAME :
   - **Name** : `api`
   - **Content** : `agroshop-backend.onrender.com`
   - **Proxy status** : DNS only (important pour éviter les problèmes)

---

## Étape 5 : Test complet

### 5.1 Vérifier que le backend fonctionne
```bash
curl https://agroshop-backend.onrender.com/api/
```

Tu devrais avoir une réponse JSON.

### 5.2 Tester l'authentification
```bash
curl -X POST https://agroshop-backend.onrender.com/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"password"}'
```

### 5.3 Vérifier la base de données
```bash
curl https://agroshop-backend.onrender.com/api/produits/
```

---

## Troubleshooting

### Erreur 500 on Render
- Va dans **Logs** sur le dashboard Render
- Regarde les messages d'erreur
- Vérifie que `DATABASE_URL` est correct

### La base de données ne se connecte pas
- Vérifie que Supabase accepte les connexions externes
- Teste localement : `psql postgresql://postgres:...@db.ocjdkwthyddefcptbyyh.supabase.co:5432/postgres`

### Le frontend n'accède pas à l'API
- Vérifie que `API_URL` dans le frontend pointe vers Render
- Vérifie les CORS dans Django : [backend/agroshop/settings/base.py](backend/agroshop/settings/base.py)

---

## Coûts

| Service | Prix | Notes |
|---------|------|-------|
| Supabase | Gratuit (5 GB) | Base de données PostgreSQL gérée |
| Render | Gratuit ou $7/mois | Hébergement backend Django |
| Cloudflare | Gratuit | DNS + CDN |
| **Total** | **Gratuit** | Pour commencer |

---

## Résumé des fichiers prêts
- ✅ [backend/Procfile](backend/Procfile) - Configuration Render
- ✅ [backend/runtime.txt](backend/runtime.txt) - Python 3.11
- ✅ [backend/requirements.txt](backend/requirements.txt) - Dépendances
- ✅ [backend/.env](backend/.env) - Variables d'environnement local
- ✅ [backend/agroshop/settings/base.py](backend/agroshop/settings/base.py) - Configuration Django

Tout est prêt à être déployé ! 🚀
