# Quick Deployment Checklist

## ✅ Pre-Deployment Checklist

- [ ] Backend configured with Supabase PostgreSQL
- [ ] Frontend built and deployed on Cloudflare Pages
- [ ] GitHub repository created with all code
- [ ] Environment variables prepared
- [ ] Django migrations ready
- [ ] CORS settings updated

## 📝 Essential Steps

### 1. Generate a secure SECRET_KEY
```python
from django.core.management.utils import get_random_secret_key
print(get_random_secret_key())
```
Copy this value and use it in your Render environment variables.

### 2. Prepare environment variables for Render

```env
DEBUG=False
SECRET_KEY=<your-generated-key-here>
ALLOWED_HOSTS=agroshop-backend.onrender.com,sene-nogoya-conseil.pages.dev
DATABASE_URL=postgresql://postgres:ist200119%40saran@db.ocjdkwthyddefcptbyyh.supabase.co:5432/postgres?sslmode=require
SITE_URL=https://sene-nogoya-conseil.pages.dev
API_URL=https://agroshop-backend.onrender.com/api
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=it43694@gmail.com
EMAIL_HOST_PASSWORD=<your-app-password>
EMAIL_USE_TLS=True
DEFAULT_FROM_EMAIL=it43694@gmail.com
REDIS_URL=redis://localhost:6379/0
```

### 3. Push to GitHub
```bash
cd shop-agristock
git add .
git commit -m "Deployment: Supabase + Render configuration"
git push origin main
```

### 4. Deploy on Render
1. Go to https://render.com
2. Connect your GitHub account
3. Create a new Web Service
4. Select your `shop-agristock` repository
5. Configure:
   - **Build Command**: `pip install -r backend/requirements.txt && python backend/manage.py migrate --noinput && python backend/manage.py collectstatic --noinput`
   - **Start Command**: `gunicorn -w 4 -b 0.0.0.0:$PORT backend/agroshop/wsgi:application`
   - Add all environment variables from step 2
6. Click Deploy and wait 5-10 minutes

### 5. Verify deployment
```bash
# Test API
curl https://agroshop-backend.onrender.com/api/

# Test authentication endpoint
curl -X POST https://agroshop-backend.onrender.com/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"password"}'
```

## 🔗 Architecture Summary

```
┌─────────────────────────────────────────────┐
│  Frontend (Cloudflare Pages)                │
│  https://sene-nogoya-conseil.pages.dev     │
└──────────────────┬──────────────────────────┘
                   │
                   │ HTTP/HTTPS
                   ↓
┌─────────────────────────────────────────────┐
│  Backend API (Render)                       │
│  https://agroshop-backend.onrender.com     │
└──────────────────┬──────────────────────────┘
                   │
                   │ TCP/SSL
                   ↓
┌─────────────────────────────────────────────┐
│  Database (Supabase PostgreSQL)             │
│  db.ocjdkwthyddefcptbyyh.supabase.co       │
└─────────────────────────────────────────────┘
```

## 🆘 Troubleshooting

| Problem | Solution |
|---------|----------|
| "503 Service Unavailable" | Check build logs in Render dashboard |
| "Database connection error" | Verify DATABASE_URL in environment variables |
| "CORS error" | Check CORS_ALLOWED_ORIGINS in Django settings |
| "Static files not found" | Re-run `collectstatic` command |
| "Email not sending" | Verify EMAIL_HOST and EMAIL_HOST_PASSWORD |

## 📊 Cost Analysis

| Service | Tier | Cost | Notes |
|---------|------|------|-------|
| Supabase | Free | $0/mo | 5 GB storage, 2 connections |
| Render | Free | $0/mo | Spins down after 15 min inactivity |
| Cloudflare | Free | $0/mo | DNS, CDN, basic DDoS |
| **Total** | - | **$0/mo** | Excellent for MVP |

## 🚀 Next Steps

1. Deploy backend on Render
2. Update frontend API URL to use Render backend
3. Test end-to-end flow (login → purchase → payment)
4. Monitor logs and errors
5. Scale based on usage (upgrade Render if needed)

---

See `DEPLOYMENT_GUIDE.md` for detailed step-by-step instructions.
