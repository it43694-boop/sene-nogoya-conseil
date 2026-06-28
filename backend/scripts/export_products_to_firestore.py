"""
Script d'export des produits Django vers Google Firestore.
Usage (depuis backend/):

1. Installer la dépendance:
   pip install google-cloud-firestore
2. Créer une clé de compte de service Firebase et placer le JSON en `credentials/firebase-admin.json`
3. Exécuter:
   python scripts/export_products_to_firestore.py

Le script lit le modèle `Produit` et écrit un document Firestore par produit.
"""
import os
import django
import json
from google.cloud import firestore

# --- Configurer Django
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'agroshop.settings.base')

django.setup()

from agroshop.apps.produits.models import Produit

# --- Initialiser Firestore (compte de service)
CRED_PATH = os.path.join(BASE_DIR, 'credentials', 'firebase-admin.json')
if not os.path.exists(CRED_PATH):
    raise SystemExit(f"Fichier de credentials manquant: {CRED_PATH}")

os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = CRED_PATH

db = firestore.Client()
COLLECTION = 'produits'

def produit_to_dict(p):
    return {
        'id': p.id,
        'slug': getattr(p, 'slug', None),
        'titre': getattr(p, 'titre', None) or getattr(p, 'nom', None),
        'description': getattr(p, 'description', ''),
        'prix': float(p.prix) if getattr(p, 'prix', None) is not None else None,
        'stock': int(p.stock) if getattr(p, 'stock', None) is not None else None,
        'categorie': getattr(p.categorie, 'titre', None) if getattr(p, 'categorie', None) else None,
        'images': [],
        'meta': {},
    }


def main():
    qs = Produit.objects.all()
    total = qs.count()
    print(f"Export {total} produits vers Firestore collection '{COLLECTION}'")
    batch = db.batch()
    count = 0
    for p in qs:
        doc_ref = db.collection(COLLECTION).document(str(p.id))
        data = produit_to_dict(p)
        # images: tenter de récupérer champs image ou image_set
        imgs = []
        if hasattr(p, 'image') and getattr(p, 'image'):
            imgs.append(p.image.url)
        # si relation image_set
        try:
            related = getattr(p, 'images')
            for img in related.all():
                if hasattr(img, 'url'):
                    imgs.append(img.url)
        except Exception:
            pass
        data['images'] = imgs
        batch.set(doc_ref, data)
        count += 1
        # Commit par 500 (limite Firestore batch)
        if count % 500 == 0:
            batch.commit()
            batch = db.batch()
            print(f"  {count}/{total} produits exportés...")
    if count % 500 != 0:
        batch.commit()
    print(f"Export terminé: {count} produits.")

if __name__ == '__main__':
    main()
