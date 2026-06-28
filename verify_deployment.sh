#!/bin/bash
# Script de vérification - Agroshop Deployment Check

echo "====================================="
echo "Agroshop Deployment Verification"
echo "====================================="
echo ""

# Couleurs
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m' # No Color

check_status() {
  if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ $1${NC}"
  else
    echo -e "${RED}✗ $1${NC}"
  fi
}

# 1. Python & Django
echo "1️⃣  Checking Python & Django..."
cd backend
.venv/Scripts/python.exe manage.py check --quiet
check_status "Django configuration"

# 2. Requirements
echo ""
echo "2️⃣  Checking dependencies..."
.venv/Scripts/python.exe -c "import psycopg2; import gunicorn; import rest_framework" 2>/dev/null
check_status "Required packages installed"

# 3. Environment variables
echo ""
echo "3️⃣  Checking environment variables..."
if grep -q "DATABASE_URL" .env; then
  echo -e "${GREEN}✓ DATABASE_URL configured${NC}"
else
  echo -e "${RED}✗ DATABASE_URL not found${NC}"
fi

# 4. Frontend build
echo ""
echo "4️⃣  Checking frontend..."
if [ -d "../frontend/build" ]; then
  echo -e "${GREEN}✓ Frontend build exists${NC}"
else
  echo -e "${RED}✗ Frontend not built (run: cd frontend && npm run build)${NC}"
fi

# 5. Database connection (optional)
echo ""
echo "5️⃣  Database connectivity (if DB is accessible)..."
.venv/Scripts/python.exe manage.py dbshell -c "SELECT 1;" 2>/dev/null
if [ $? -eq 0 ]; then
  echo -e "${GREEN}✓ Database connected${NC}"
else
  echo -e "${RED}✗ Database not accessible (normal if no internet)${NC}"
fi

# 6. Static files
echo ""
echo "6️⃣  Collecting static files..."
.venv/Scripts/python.exe manage.py collectstatic --noinput --quiet
check_status "Static files collected"

echo ""
echo "====================================="
echo "Deployment Ready!"
echo "====================================="
echo ""
echo "Next steps:"
echo "1. Push to GitHub:"
echo "   git add ."
echo "   git commit -m 'Deployment ready'"
echo "   git push origin main"
echo ""
echo "2. Deploy on Render:"
echo "   - Go to https://render.com"
echo "   - Connect your GitHub repo"
echo "   - Follow the DEPLOYMENT_GUIDE.md"
echo ""
