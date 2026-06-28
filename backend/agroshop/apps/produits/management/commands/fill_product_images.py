from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import os

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db.models import Q

from agroshop.apps.produits.image_defaults import get_default_product_image_url
from agroshop.apps.produits.models import Produit


class Command(BaseCommand):
    help = (
        'Télécharge des images de substitution pour les produits sans photo_principale ' 
        'et assigne le fichier téléchargé au produit.'
    )

    def handle(self, *args, **options):
        produits = Produit.objects.filter(Q(photo_principale='') | Q(photo_principale__isnull=True)).order_by('reference')
        if not produits.exists():
            self.stdout.write(self.style.SUCCESS('Aucun produit sans photo_principale.'))
            return

        for produit in produits:
            url = get_default_product_image_url(produit.reference)
            if not url:
                self.stdout.write(self.style.WARNING(
                    f"{produit.reference}: aucune URL de remplacement configurée."
                ))
                continue

            try:
                request = Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                with urlopen(request, timeout=20) as response:
                    content = response.read()
            except URLError as exc:
                self.stdout.write(self.style.ERROR(
                    f"{produit.reference}: échec du téléchargement de l'image ({exc})."
                ))
                continue
            except Exception as exc:
                self.stdout.write(self.style.ERROR(
                    f"{produit.reference}: erreur inattendue ({exc})."
                ))
                continue

            parsed = urlsplit(url)
            ext = os.path.splitext(parsed.path)[1] or '.png'
            filename = f'produits/photos/{produit.reference}{ext}'
            produit.photo_principale.save(filename, ContentFile(content), save=False)
            produit.save(update_fields=['photo_principale'])
            self.stdout.write(self.style.SUCCESS(
                f"{produit.reference}: image assignée à {filename}."
            ))

        self.stdout.write(self.style.SUCCESS('Traitement terminé.'))
