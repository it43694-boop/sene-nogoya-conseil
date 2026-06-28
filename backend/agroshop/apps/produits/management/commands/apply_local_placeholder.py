from pathlib import Path
import os

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db.models import Q

from agroshop.apps.produits.models import Produit


class Command(BaseCommand):
    help = 'Assigne un placeholder local aux produits sans `photo_principale` en copiant `frontend/public/default-product.svg` dans MEDIA.'

    def handle(self, *args, **options):
        project_root = Path(settings.BASE_DIR).parent
        local_svg = project_root / 'frontend' / 'public' / 'default-product.svg'

        if not local_svg.exists():
            self.stdout.write(self.style.ERROR(f'Fallback local introuvable: {local_svg}'))
            return

        content = local_svg.read_bytes()

        produits = Produit.objects.filter(Q(photo_principale='') | Q(photo_principale__isnull=True)).order_by('reference')
        if not produits.exists():
            self.stdout.write(self.style.SUCCESS('Aucun produit sans photo_principale.'))
            return

        for produit in produits:
            safe_ref = (produit.reference or f'prod-{produit.id}').replace('/', '_')
            filename = f'produits/photos/{safe_ref}.svg'
            produit.photo_principale.save(filename, ContentFile(content), save=False)
            produit.save(update_fields=['photo_principale'])
            self.stdout.write(self.style.SUCCESS(f'{produit.reference or produit.id}: placeholder appliqué -> {filename}'))

        self.stdout.write(self.style.SUCCESS('Traitement terminé.'))
