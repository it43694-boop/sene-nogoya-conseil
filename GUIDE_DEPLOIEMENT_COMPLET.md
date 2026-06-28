# 🚀 GUIDE DE DÉPLOIEMENT COMPLET AGROSHOP

## Architecture finale
```
Frontend (React)
├─ Cloudflare Pages (déjà déployé ✅)
└─ URL: https://sene-nogoya-conseil.pages.dev

Backend (Django)
├─ Hébergeur Python (Render, Railway, Fly.io)
├─ Base PostgreSQL: Supabase (déjà prêt ✅)
└─ URL: https://api.ton-domaine.com
```

---

## ✅ Ce qui est DÉJÀ prêt

### 1. Django configure pour PostgreSQL Supabase
- `backend/.env` contient `DATABASE_URL=postgresql://...@db.ocjdkwthyddefcptbyyh.supabase.co`
- `backend/agroshop/settings/base.py` lit cette URL automatiquement
- Tous les drivers PostgreSQL (`psycopg2`) sont installés

### 2. Configuration production
- `backend/Procfile` pour lancer Gunicorn
- `backend/runtime.txt` spécifie Python 3.11
- `ALLOWED_HOSTS` configuré pour accepter les domaines de production

---

## 🔧 ÉTAPE 1 : Tester la configuration localement

### Avant tout, active le mode DEBUG=True pour les logs:
```bash
cd backend
# Édite .env et mets DEBUG=True temporairement
```

### Lance les migrations:
```bash
cd backend
.venv\Scripts\python.exe manage.py migrate
```

Si ça fonctionne → la connexion à Supabase PostgreSQL est ✅

---

## 🌐 ÉTAPE 2 : Déployer sur Render (le plus simple)

### A. Créer un compte Render
1. Va sur https://render.com
2. Crée un compte avec GitHub
3. Connecte ton dépôt GitHub shop-agristock

### B. Créer un nouveau Web Service
1. Clique sur **+ New** → **Web Service**
2. Sélectionne ton dépôt `shop-agristock`
3. Configure :
   - **Name** : `agroshop-backend`
   - **Branch** : `main` (ou ta branche)
   - **Root Directory** : `backend`
   - **Environment** : `Python 3`
   - **Build Command** : `pip install -r requirements.txt && python manage.py migrate`
   - **Start Command** : `gunicorn agroshop.wsgi:application`

### C. Ajouter les variables d'environnement
Dans Render, va dans **Environment** et ajoute :

```
DEBUG=False
SECRET_KEY=django-insecure-your-very-long-secret-key-here-change-this-in-production-min-50-chars
ALLOWED_HOSTS=agroshop-backend.onrender.com,sene-nogoya-conseil.pages.dev
DATABASE_URL=postgresql://postgres:ist200119%40saran@db.ocjdkwthyddefcptbyyh.supabase.co:5432/postgres?sslmode=require
SITE_URL=https://sene-nogoya-conseil.pages.dev
API_URL=https://agroshop-backend.onrender.com/api
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=it43694@gmail.com
EMAIL_HOST_PASSWORD=your-app-password-here
EMAIL_USE_TLS=True
SUPPORT_EMAIL=it43694@gmail.com
```

### D. Lancer le déploiement
- Clique sur **Deploy**
- Render déploiera automatiquement à chaque push sur GitHub

---

## 🔄 ÉTAPE 3 : Connecter le Frontend au Backend

Dans `frontend/src/services/api.js`, change :
```javascript
const API_BASE = 'https://agroshop-backend.onrender.com/api';
```

Puis redéploie le frontend sur Cloudflare Pages.

---

## 📊 ÉTAPE 4 : Vérifier que tout fonctionne

### Test 1 : Vérifier le backend
```bash
curl https://agroshop-backend.onrender.com/api/health/
```

### Test 2 : Vérifier la base Supabase
Dans Supabase Dashboard → SQL Editor :
```sql
SELECT COUNT(*) FROM django_migrations;
```

Doit retourner le nombre de migrations exécutées.

### Test 3 : Vérifier la connexion frontend-backend
Ouvre https://sene-nogoya-conseil.pages.dev et teste un appel API.

---

## 🆘 Si ça ne marche pas

### Erreur : "could not translate host name"
→ C'est juste sur ton PC local, pas sur le serveur.  
→ Render peut accéder à Supabase sans problème.

### Erreur : "Connection refused"
→ Vérifier que `DATABASE_URL` est bien dans les variables d'environnement Render.

### Erreur : "No module named psycopg2"
→ Les dépendances sont automatiquement installées via `requirements.txt`.

---

## 📌 Résumé final

| Composant | État | Hébergement | URL |
|-----------|------|-------------|-----|
| Frontend (React) | ✅ Prêt | Cloudflare Pages | https://sene-nogoya-conseil.pages.dev |
| Backend (Django) | ✅ Prêt | Render | https://agroshop-backend.onrender.com |
| Base de données (PostgreSQL) | ✅ Prêt | Supabase | db.ocjdkwthyddefcptbyyh.supabase.co |

---

## 🚀 Commande finale pour vérifier le tout

Après le déploiement sur Render :
```bash
# Test de l'API
curl -X GET https://agroshop-backend.onrender.com/api/health/

# Test de la base depuis psql (optionnel)
psql postgresql://postgres:ist200119%40saran@db.ocjdkwthyddefcptbyyh.supabase.co:5432/postgres
```

---

## 📞 Support

Si tu as besoin d'aide pour une étape spécifique, dis-moi le numéro de l'étape ou le service.
