# ✅ STATUS DÉPLOIEMENT AGROSHOP

## Ce qui est FAIT ✅

### 1. Django est prêt pour PostgreSQL Supabase
```
✅ backend/.env contient DATABASE_URL vers Supabase
✅ backend/agroshop/settings/base.py configure PostgreSQL automatiquement
✅ psycopg2 (driver PostgreSQL) installé
✅ Procfile et runtime.txt prêts pour Render/Heroku
```

### 2. Base Supabase PostgreSQL
```
✅ Projet créé: sene-nogoya-conseil
✅ Host: db.ocjdkwthyddefcptbyyh.supabase.co
✅ Port: 5432
✅ User: postgres
✅ Password: (défini)
✅ Database: postgres
```

### 3. Frontend React
```
✅ Déployé sur Cloudflare Pages
✅ URL: https://sene-nogoya-conseil.pages.dev
```

---

## Ce qui reste à faire (15 min) ⏳

### Option 1 : Déployer sur RENDER (recommandé)
```
1. Va sur render.com
2. Connecte ton GitHub (déjà fait)
3. Crée un Web Service avec:
   - Root Directory: backend
   - Build Command: pip install -r requirements.txt && python manage.py migrate
   - Start Command: gunicorn agroshop.wsgi:application
4. Ajoute les variables d'environnement (voir GUIDE_DEPLOIEMENT_COMPLET.md)
5. Deploy → Attendre 5 min
```

### Option 2 : Tester localement d'abord
```bash
cd backend
# Édite .env et mets DEBUG=False pour tester la config de production
.venv\Scripts\python.exe manage.py migrate  # Test connexion à Supabase
.venv\Scripts\python.exe manage.py collectstatic --noinput
.venv\Scripts\python.exe manage.py runserver  # Lance le serveur local
```

---

## Les URLs finales une fois déployées

```
Frontend:  https://sene-nogoya-conseil.pages.dev
Backend:   https://agroshop-backend.onrender.com (sera généré après deploy)
API:       https://agroshop-backend.onrender.com/api
Base:      db.ocjdkwthyddefcptbyyh.supabase.co (Supabase)
```

---

## ⚡ Déploiement sur Render en 5 étapes

### Étape 1: Va sur render.com → Dashboard

### Étape 2: Clique "+ New" → "Web Service"

### Étape 3: Sélectionne "Connect a repository"
- Cherche "shop-agristock"
- Clique "Connect"

### Étape 4: Configure le service
```
Name: agroshop-backend
Root Directory: backend
Environment: Python 3
Build Command: pip install -r requirements.txt && python manage.py migrate
Start Command: gunicorn agroshop.wsgi:application
Plan: Free (suffisant pour tester)
```

### Étape 5: Ajoute les variables d'environnement (Environmental Variables)
```
DEBUG=False
SECRET_KEY=your-secret-key-min-50-chars
ALLOWED_HOSTS=agroshop-backend.onrender.com,sene-nogoya-conseil.pages.dev
DATABASE_URL=postgresql://postgres:ist200119%40saran@db.ocjdkwthyddefcptbyyh.supabase.co:5432/postgres?sslmode=require
SITE_URL=https://sene-nogoya-conseil.pages.dev
API_URL=https://agroshop-backend.onrender.com/api
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=it43694@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
EMAIL_USE_TLS=True
```

### Étape 6: Clique "Deploy"
```
⏳ Render téléchargera le code
⏳ Installera les dépendances (requirements.txt)
⏳ Exécutera les migrations (python manage.py migrate)
⏳ Lancera l'app avec Gunicorn
✅ L'API sera live en ~5-10 min
```

---

## 🎯 URL de ton backend une fois déployé

```
https://agroshop-backend.onrender.com/api
```

---

## Test rapide après déploiement

```bash
# Depuis n'importe quel terminal:
curl https://agroshop-backend.onrender.com/api/health/

# Ou depuis le navigateur:
https://agroshop-backend.onrender.com/admin/
```

---

## 💡 Résumé ultra-court

✅ Django = PostgreSQL Supabase (PRÊT)
✅ Frontend = Cloudflare Pages (PRÊT)
⏳ Backend = À déployer sur Render (5 min)

Clique sur render.com, connecte GitHub, ajoute les variables, c'est bon!
