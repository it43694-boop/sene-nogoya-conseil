# GitHub Setup Guide

## 📌 Before Deployment: You MUST Push Code to GitHub

Render can only deploy from GitHub. Follow these steps exactly.

---

## Step 1: Create GitHub Account (if needed)

Go to https://github.com/signup and create a free account.

---

## Step 2: Initialize Git Locally

Open PowerShell in your project root and run:

```powershell
cd C:\Users\ACHANGER\Documents\shop-agristock

# Initialize git
git init

# Configure git with your name and email
git config --global user.name "Your Name"
git config --global user.email "your-email@gmail.com"

# Check configuration
git config --list
```

---

## Step 3: Create Initial Commit

```powershell
# Add all files
git add .

# Create commit
git commit -m "Initial commit: Agroshop backend + frontend with Supabase integration"

# Verify
git log --oneline
```

Expected output should show 1 commit.

---

## Step 4: Create GitHub Repository

1. Go to https://github.com/new
2. Fill in:
   - **Repository name**: `shop-agristock`
   - **Description**: `Agroshop - Agricultural marketplace for Mali`
   - **Public** or **Private** (choose based on preference)
3. **DO NOT** check "Initialize with README" (you already have files)
4. Click **Create repository**

---

## Step 5: Connect Local Git to GitHub

GitHub will show you instructions. Run these commands in PowerShell:

```powershell
# Add GitHub as remote origin
git remote add origin https://github.com/YOUR_USERNAME/shop-agristock.git

# Rename branch to main (if needed)
git branch -M main

# Push your code
git push -u origin main
```

**Replace `YOUR_USERNAME` with your actual GitHub username.**

---

## Step 6: Verify on GitHub

1. Go to https://github.com/YOUR_USERNAME/shop-agristock
2. You should see:
   - All your files and folders
   - `.gitignore` is active (hiding `.env`, `__pycache__`, etc.)
   - Commit history showing your initial commit

---

## Step 7: Set GitHub Token (Optional but Recommended)

For secure pushes without password:

1. Go to https://github.com/settings/tokens
2. Click **Generate new token** → **Generate new token (classic)**
3. Set:
   - **Token name**: `render-deployment`
   - **Expiration**: 90 days
   - **Scopes**: Check `repo` (full control)
4. Click **Generate token**
5. Copy and save the token safely (you'll never see it again)

---

## Step 8: Configure Git to Use Token

```powershell
# Cache credentials
git config --global credential.helper wincred

# Next push will prompt for username and password (use token as password)
git push origin main
```

---

## 🔄 Subsequent Updates

After the initial setup, to push new changes:

```powershell
# Check what changed
git status

# Add changes
git add .

# Commit
git commit -m "Describe your changes here"

# Push
git push origin main
```

---

## 🆘 Common Issues

### "fatal: remote origin already exists"
```powershell
# Remove old remote
git remote remove origin

# Add correct remote
git remote add origin https://github.com/YOUR_USERNAME/shop-agristock.git
```

### "Authentication failed"
```powershell
# Clear cached credentials and try again
git credential-manager erase https://github.com

# Re-authenticate with token
git push origin main
```

### ".env still appears in git"
```powershell
# Remove .env from git tracking (but keep locally)
git rm --cached backend/.env

# Commit
git commit -m "Remove .env from git tracking"

# Push
git push origin main
```

---

## ✅ Verification Checklist

- [ ] Git initialized locally
- [ ] All files committed
- [ ] GitHub repository created
- [ ] Remote origin added
- [ ] Code pushed to main branch
- [ ] Files visible on GitHub
- [ ] `.env` is NOT pushed (check on GitHub)
- [ ] `__pycache__` is NOT pushed

---

## 🚀 Next Step

Once your code is on GitHub, follow [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) to deploy on Render.

---

## 📚 Useful Git Commands

```powershell
# View remote configuration
git remote -v

# Check git status
git status

# View commit history
git log --oneline -10

# View recent changes
git diff

# Undo last commit (careful!)
git reset --soft HEAD~1

# Stash changes temporarily
git stash

# View current branch
git branch
```

---

**You're ready to deploy! Proceed to [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)**
