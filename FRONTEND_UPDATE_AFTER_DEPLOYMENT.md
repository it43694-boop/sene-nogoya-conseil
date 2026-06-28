# Frontend Configuration After Backend Deployment

## 🎯 Goal
Once your backend is deployed on Render, update the frontend to use the new API URL.

## Step 1: Verify Backend is Running

Test your Render backend:
```bash
curl https://agroshop-backend.onrender.com/api/
```

Expected response: JSON with available endpoints.

## Step 2: Update Frontend API URL

### Option A: Using Environment Variable (Recommended)

Create a `.env` file in the `frontend/` directory:

```bash
cd frontend
cat > .env.production << 'EOF'
REACT_APP_API_URL=https://agroshop-backend.onrender.com/api
EOF
```

Then rebuild:
```bash
npm run build
```

### Option B: Direct Code Change

Edit `frontend/src/services/api.js`:

**Find this line:**
```javascript
const API_BASE = process.env.REACT_APP_API_URL || (typeof window !== 'undefined' && (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') ? 'http://localhost:8000/api' : 'https://api.agroshop.ml/api');
```

**Replace with:**
```javascript
const API_BASE = process.env.REACT_APP_API_URL || 
  (typeof window !== 'undefined' && (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') 
    ? 'http://localhost:8000/api' 
    : 'https://agroshop-backend.onrender.com/api');
```

Then rebuild:
```bash
npm run build
```

## Step 3: Push to GitHub

```bash
cd shop-agristock
git add frontend/
git commit -m "Update: Frontend API URL points to Render backend"
git push origin main
```

## Step 4: Verify Cloudflare Auto-Redeploy

1. Go to https://dash.cloudflare.com
2. Select your Pages project
3. Check that the latest deployment is running
4. Wait 2-3 minutes for the new build to complete

## Step 5: Test End-to-End

### Test 1: Login Page
1. Go to https://sene-nogoya-conseil.pages.dev/login
2. Try logging in (should make API call to Render)

### Test 2: Check Console for Errors
1. Open browser DevTools (F12)
2. Go to Console tab
3. Look for CORS errors or network issues
4. Check Network tab to verify API calls go to Render backend

### Test 3: Direct API Call
```bash
curl -X GET https://agroshop-backend.onrender.com/api/produits/
```

Should return JSON products from Supabase database.

## Step 6: Monitor for Issues

### In Render Dashboard:
- Go to https://dashboard.render.com
- Click your `agroshop-backend` service
- Watch the **Logs** tab for errors

### In Cloudflare Pages:
- Go to https://dash.cloudflare.com
- Select your Pages project
- Check recent deployments and logs

## 🔗 Connection Flow After Deployment

```
Browser
  ↓
https://sene-nogoya-conseil.pages.dev (Cloudflare Pages - Frontend)
  ↓
CORS request to:
  ↓
https://agroshop-backend.onrender.com/api/ (Render - Backend)
  ↓
PostgreSQL at:
  ↓
db.ocjdkwthyddefcptbyyh.supabase.co (Supabase - Database)
```

## 🆘 Common Issues & Solutions

### CORS Error
**Problem**: `Access to XMLHttpRequest blocked by CORS policy`

**Solution**:
1. Check [backend/agroshop/settings/base.py](../backend/agroshop/settings/base.py) CORS_ALLOWED_ORIGINS
2. Make sure `https://sene-nogoya-conseil.pages.dev` is included
3. Redeploy backend with: Settings → Environment → Redeploy

### Blank Page / API Not Responding
**Problem**: Frontend loads but no data

**Solution**:
1. Check browser Console (F12)
2. Verify API_URL in frontend/src/services/api.js
3. Test backend directly: `curl https://agroshop-backend.onrender.com/api/`

### 403 Authentication Error
**Problem**: API returns 403 Forbidden

**Solution**:
1. Check JWT token handling in frontend
2. Verify authentication endpoint works:
   ```bash
   curl -X POST https://agroshop-backend.onrender.com/api/token/ \
     -H "Content-Type: application/json" \
     -d '{"username":"admin","password":"password"}'
   ```

### 500 Server Error
**Problem**: Backend returns 500 error

**Solution**:
1. Check Render logs: Dashboard → agroshop-backend → Logs
2. Look for database connection errors
3. Verify DATABASE_URL in environment variables

## ✅ Verification Checklist

- [ ] Backend is running on Render
- [ ] Frontend `.env` or `api.js` has correct API URL
- [ ] Frontend rebuilt with `npm run build`
- [ ] Cloudflare Pages redeployed
- [ ] Browser console shows no CORS errors
- [ ] API calls go to Render (check Network tab)
- [ ] Database queries return data
- [ ] Login/registration works end-to-end

## 📞 Support

If issues persist:
1. Check backend logs: https://dashboard.render.com
2. Check frontend build logs: https://dash.cloudflare.com
3. Test API directly with curl
4. Verify environment variables on Render

---

**See also**:
- [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) - Full deployment guide
- [DEPLOYMENT_CHECKLIST.md](DEPLOYMENT_CHECKLIST.md) - Quick reference
- [backend/DEPLOIEMENT.sh](backend/DEPLOIEMENT.sh) - Backend deployment script
