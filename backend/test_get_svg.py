import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'agroshop.settings.base')
import django
django.setup()
from agroshop.apps.produits.image_defaults import get_default_product_image_url
print(get_default_product_image_url('SEM-MIL-001')[:200])
print(get_default_product_image_url('UNKNOWN')[:200])
