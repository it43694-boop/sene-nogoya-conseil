#!/usr/bin/env python
"""
Script de vérification pour tester la connexion Django → Supabase PostgreSQL
Avant de déployer sur Render, lance ce script pour valider la configuration.
"""

import os
import sys
import django

# Ajoute le dossier backend au PATH
sys.path.insert(0, os.path.dirname(__file__))

# Configure Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'agroshop.settings.base')
django.setup()

from django.db import connection
from django.core.management import call_command

print("=" * 60)
print("🔍 TEST DE CONFIGURATION DJANGO → SUPABASE POSTGRESQL")
print("=" * 60)

# Test 1: Vérifier la connexion à la base
print("\n1️⃣  Test de connexion à la base PostgreSQL...")
try:
    with connection.cursor() as cursor:
        cursor.execute("SELECT version();")
        pg_version = cursor.fetchone()
    print(f"   ✅ Connecté à: {pg_version[0][:50]}...")
except Exception as e:
    print(f"   ❌ Erreur de connexion: {e}")
    sys.exit(1)

# Test 2: Vérifier les migrations
print("\n2️⃣  Vérification des migrations...")
try:
    call_command('showmigrations', '--plan', verbosity=0)
    print("   ✅ Les migrations sont listées correctement")
except Exception as e:
    print(f"   ⚠️  Attention: {e}")

# Test 3: Lancer les migrations
print("\n3️⃣  Exécution des migrations...")
try:
    call_command('migrate', '--noinput', verbosity=1)
    print("   ✅ Migrations appliquées avec succès")
except Exception as e:
    print(f"   ❌ Erreur lors des migrations: {e}")
    sys.exit(1)

# Test 4: Vérifier les tables Django
print("\n4️⃣  Vérification des tables Django...")
try:
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema='public' 
            ORDER BY table_name;
        """)
        tables = cursor.fetchall()
    print(f"   ✅ {len(tables)} tables trouvées dans la base:")
    for table in tables[:5]:
        print(f"      - {table[0]}")
    if len(tables) > 5:
        print(f"      ... et {len(tables) - 5} autres")
except Exception as e:
    print(f"   ❌ Erreur: {e}")
    sys.exit(1)

# Test 5: Django check
print("\n5️⃣  Django System Checks...")
try:
    call_command('check', verbosity=0)
    print("   ✅ Tous les checks Django sont OK")
except Exception as e:
    print(f"   ⚠️  Attention: {e}")

print("\n" + "=" * 60)
print("✅ CONFIGURATION PRÊTE POUR DÉPLOIEMENT!")
print("=" * 60)
print("\n📌 Prochaine étape:")
print("   1. Push ton code sur GitHub")
print("   2. Va sur render.com")
print("   3. Crée un Web Service avec le dossier 'backend'")
print("   4. Ajoute les variables d'environnement")
print("   5. Déploie!")
print("\n")
