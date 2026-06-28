import urllib.request
import json

try:
    with urllib.request.urlopen('http://localhost:8000/api/produits/') as response:
        data = json.loads(response.read().decode())
        if isinstance(data, dict):
            products = data.get('results', []) if 'results' in data else list(data.values())
        else:
            products = data
        print(f"✓ API response: {len(products)} produits")
        for p in products[:3]:
            photo = p.get('photo_principale', '')[:60] if p.get('photo_principale') else 'VIDE'
            print(f"  {p['reference']}: {photo}...")
except Exception as e:
    print(f"✗ Erreur: {type(e).__name__}: {e}")
