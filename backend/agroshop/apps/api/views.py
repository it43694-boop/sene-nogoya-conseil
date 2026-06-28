"""
AGROSHOP MALI — Vues API complètes
Tous les endpoints REST pour la boutique, les commandes, les paiements
"""
from rest_framework import viewsets, status, generics, serializers
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle, AnonRateThrottle
from rest_framework.parsers import MultiPartParser
from django.db.models import Sum, Count, Q, F, Avg
from django.db.models.functions import TruncDay
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from datetime import timedelta
from decimal import Decimal
import csv
import io
import logging
import uuid
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.core.exceptions import ObjectDoesNotExist
from rest_framework_simplejwt.tokens import RefreshToken, TokenError

from agroshop.apps.produits.models import Produit, Categorie, MouvementStock, ProduitAvis, Offre
from agroshop.apps.clients.models import Client, Adresse, TransactionFidelite, Vendeur
from agroshop.apps.commandes.models import Commande, LigneCommande, CodePromo
from agroshop.apps.paiements.models import Paiement, Payout
from agroshop.apps.paiements.service import PaiementService
from django.core.cache import cache
from .metrics import RequestMetrics
from .serializers import (
    ProduitListSerializer, ProduitDetailSerializer, CategorieSerializer,
    ClientSerializer, AdresseSerializer, TransactionFideliteSerializer,
    CommandeSerializer, CreerCommandeSerializer, LigneCommandeSerializer,
    InitierPaiementSerializer, PaiementSerializer, PayoutSerializer,
    MouvementStockSerializer, UserSerializer, OffreSerializer,
)

logger = logging.getLogger(__name__)


class SupportRequestSerializer(serializers.Serializer):
    nom = serializers.CharField(max_length=120, allow_blank=True, required=False)
    email = serializers.EmailField(required=False, allow_blank=True)
    telephone = serializers.CharField(max_length=50, allow_blank=True, required=False)
    support_type = serializers.ChoiceField(
        choices=[('conseil', 'Conseil agronome'), ('commande', 'Commande'), ('autre', 'Autre')],
        default='autre', required=False
    )
    sujet = serializers.CharField(max_length=140, required=False, default='Demande de support AgroShop')
    message = serializers.CharField()
    contexte = serializers.CharField(max_length=512, allow_blank=True, required=False)


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([AnonRateThrottle, UserRateThrottle])
def support_contact(request):
    serializer = SupportRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    if request.user and request.user.is_authenticated:
        if not data.get('email') and getattr(request.user, 'email', None):
            data['email'] = request.user.email

    from agroshop.apps.notifications.service import envoyer_support_request

    if not envoyer_support_request(data):
        return Response(
            {'erreur': 'Impossible d’envoyer votre demande de support pour le moment. Réessayez plus tard.'},
            status=status.HTTP_503_SERVICE_UNAVAILABLE
        )

    return Response({'message': 'Votre demande de support a bien été envoyée. Nous revenons vers vous rapidement.'})


def get_vendor_profile(user):
    """Return the linked Vendeur profile or None when the relation is absent.

    If a vendor profile exists we temporarily hide the `is_staff` flag on the
    in-memory user object so existing checks that rely on `is_staff` do not
    mistakenly treat a vendor as an admin.
    """
    try:
        vendor = user.vendor_profile
        try:
            if getattr(user, 'is_staff', False):
                user.is_staff = False
        except Exception:
            # Defensive: do not fail when user object is unusual
            pass
        return vendor
    except (ObjectDoesNotExist, AttributeError):
        return None


@api_view(['GET'])
@permission_classes([AllowAny])
def sitemap(request):
    """Génère un sitemap XML pour les produits publics (simple, limité).
    Utile pour améliorer l'indexation SEO des pages produits côté front-end SPA.
    """
    produits = Produit.objects.filter(actif=True).order_by('-date_modification')[:10000]
    host = request.build_absolute_uri('/')[:-1].rstrip('/')
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    ]
    for p in produits:
        loc = f"{host}/seo/produits/{p.slug}/"
        lastmod = p.date_modification.strftime('%Y-%m-%d') if getattr(p, 'date_modification', None) else ''
        lines.append('  <url>')
        lines.append(f'    <loc>{loc}</loc>')
        if lastmod:
            lines.append(f'    <lastmod>{lastmod}</lastmod>')
        lines.append('  </url>')
    lines.append('</urlset>')
    xml = '\n'.join(lines)
    return HttpResponse(xml, content_type='application/xml')


@api_view(['GET'])
@permission_classes([AllowAny])
def product_seo_page(request, slug):
    produit = get_object_or_404(Produit, slug=slug, actif=True)
    host = request.build_absolute_uri('/')[:-1].rstrip('/')
    title = f"{produit.nom} - {produit.reference} | Sènè Nogoya Conseil (SNC)"
    description = produit.description_courte or produit.description[:160]
    image = produit.photo_principale.url if produit.photo_principale else f"{host}/static/default-product.png"
    canonical = f"{host}/seo/produits/{produit.slug}/"
    html = f"""<!doctype html>
<html lang='fr'>
<head>
  <meta charset='utf-8'>
  <title>{title}</title>
  <meta name='description' content='{description}' />
  <meta property='og:type' content='product' />
  <meta property='og:title' content='{title}' />
  <meta property='og:description' content='{description}' />
  <meta property='og:image' content='{image}' />
  <meta property='og:url' content='{canonical}' />
  <link rel='canonical' href='{canonical}' />
  <script type='application/ld+json'>
  {{
    "@context": "https://schema.org",
    "@type": "Product",
    "name": "{produit.nom}",
    "image": ["{image}"],
    "description": "{description}",
    "sku": "{produit.reference}",
    "offers": {{
      "@type": "Offer",
      "priceCurrency": "XOF",
      "price": "{produit.prix_unitaire}",
      "availability": "{('https://schema.org/InStock' if produit.stock_disponible > 0 else 'https://schema.org/OutOfStock')}",
      "url": "{canonical}"
    }}
  }}
  </script>
</head>
<body>
  <h1>{title}</h1>
  <p>{description}</p>
  <p>Prix : {produit.prix_unitaire} FCFA</p>
  <p><a href='{host}/produits/{produit.slug}'>Voir la fiche complète</a></p>
</body>
</html>"""
    return HttpResponse(html, content_type='text/html')


# ============================================================
# THROTTLE PERSONNALISÉ — Anti-fraude paiements
# ============================================================
class PaiementThrottle(UserRateThrottle):
    rate = '10/minute'
    scope = 'paiement'


class LoginThrottle(AnonRateThrottle):
    scope = 'login'
    rate = '5/minute'


# ============================================================
# CATALOGUE PRODUITS
# ============================================================

class CategorieViewSet(viewsets.ReadOnlyModelViewSet):
    """Liste des catégories — public, pas d'auth requise"""
    queryset = Categorie.objects.filter(actif=True).order_by('ordre')
    serializer_class = CategorieSerializer
    permission_classes = [AllowAny]


class ProduitViewSet(viewsets.ModelViewSet):
    """
    CRUD complet des produits.
    Liste et détail : public. Création/modification : admin seulement.
    """
    queryset = Produit.objects.select_related('categorie').filter(actif=True)
    search_fields = ['nom', 'description', 'variete', 'reference']
    filterset_fields = ['categorie', 'saison', 'en_vedette', 'nouveau', 'variete', 'actif']
    ordering_fields = ['prix_unitaire', 'nom', 'date_creation', 'quantite_stock']

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        disponible = self.request.query_params.get('disponible')
        if disponible is None:
            return queryset
        valeur = str(disponible).strip().lower()
        if valeur in ['1', 'true', 'oui', 'yes', 'on']:
            return queryset.filter(actif=True, quantite_stock__gt=F('stock_reserve'))
        if valeur in ['0', 'false', 'non', 'no']:
            return queryset.exclude(actif=True, quantite_stock__gt=F('stock_reserve'))
        return queryset

    def get_serializer_class(self):
        if self.action in ['list']:
            return ProduitListSerializer
        return ProduitDetailSerializer

    def get_permissions(self):
        if self.action in [
            'list', 'retrieve', 'vedette', 'populaires', 'offres_du_jour',
            'packs_conseils', 'complementaires', 'avis', 'achetes_ensemble'
        ]:
            return [AllowAny()]
        if self.action in [
            'poster_avis', 'create', 'update', 'partial_update', 'destroy',
            'stock_faible', 'ajuster_stock', 'historique_stock'
        ]:
            return [IsAuthenticated()]
        return [IsAdminUser()]

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response['Cache-Control'] = 'public, max-age=120, stale-while-revalidate=60'
        return response

    def retrieve(self, request, *args, **kwargs):
        response = super().retrieve(request, *args, **kwargs)
        response['Cache-Control'] = 'public, max-age=120, stale-while-revalidate=60'
        return response

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.is_staff:
            return Produit.objects.select_related('categorie', 'vendeur')
        vendor_profile = get_vendor_profile(user)
        if vendor_profile is not None:
            return Produit.objects.select_related('categorie', 'vendeur').filter(vendeur=vendor_profile)
        return Produit.objects.select_related('categorie', 'vendeur').filter(actif=True)

    def perform_create(self, serializer):
        user = self.request.user
        if user.is_superuser or user.is_staff:
            serializer.save()
            return
        vendor_profile = get_vendor_profile(user)
        if vendor_profile is None:
            raise PermissionDenied('Accès refusé: profil vendeur requis.')
        serializer.save(vendeur=vendor_profile)

    @action(detail=False, methods=['get'], permission_classes=[AllowAny])
    @method_decorator(cache_page(60 * 5))
    def vedette(self, request):
        """Produits en vedette pour la page d'accueil"""
        produits = self.get_queryset().filter(en_vedette=True, quantite_stock__gt=0)[:8]
        response = Response(ProduitListSerializer(produits, many=True).data)
        response['Cache-Control'] = 'public, max-age=300, stale-while-revalidate=60'
        return response

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def stock_faible(self, request):
        """Produits sous le seuil d'alerte — pour le vendeur"""
        self.check_permissions(request)
        produits = self.get_queryset().filter(
            quantite_stock__lte=F('seuil_alerte')
        ).order_by('quantite_stock')
        return Response(ProduitListSerializer(produits, many=True).data)

    @action(detail=False, methods=['get'], permission_classes=[AllowAny])
    @method_decorator(cache_page(60 * 5))
    def populaires(self, request):
        top = LigneCommande.objects.filter(
            produit__actif=True
        ).values('produit').annotate(
            quantite_vendue=Sum('quantite')
        ).order_by('-quantite_vendue')[:8]
        produit_ids = [item['produit'] for item in top]
        produits = list(Produit.objects.filter(id__in=produit_ids, actif=True))
        produits.sort(key=lambda prod: produit_ids.index(prod.id))
        response = Response(ProduitListSerializer(produits, many=True).data)
        response['Cache-Control'] = 'public, max-age=300, stale-while-revalidate=60'
        return response

    @action(detail=False, methods=['get'], permission_classes=[AllowAny])
    @method_decorator(cache_page(60 * 5))
    def offres_du_jour(self, request):
        """Retourne les offres du jour actuellement valides (créées par l'admin)"""
        from django.utils import timezone
        now = timezone.now()
        
        # Récupérer les offres actuellement valides
        offres_actuelles = Offre.objects.filter(
            actif=True,
            date_debut__lte=now,
            date_fin__gte=now,
            produit__actif=True
        ).select_related('produit').order_by('-date_creation')[:10]
        
        if not offres_actuelles.exists():
            # Fallback: si pas d'offres, utiliser l'ancienne logique (produits en vedette/nouveaux)
            produits = list(self.get_queryset().filter(Q(en_vedette=True) | Q(nouveau=True)).order_by('-en_vedette', '-date_creation')[:4])
            resultats = ProduitListSerializer(produits, many=True).data
            for item in resultats:
                try:
                    prix = float(item.get('prix_unitaire') or 0)
                except (TypeError, ValueError):
                    prix = 0
                item['prix_promotion'] = round(prix * 0.90) if prix else 0
                item['promotion_label'] = 'Offre du jour'
            response = Response(resultats)
            response['Cache-Control'] = 'public, max-age=300, stale-while-revalidate=60'
            return response
        
        response = Response(OffreSerializer(offres_actuelles, many=True).data)
        response['Cache-Control'] = 'public, max-age=300, stale-while-revalidate=60'
        return response

    @action(detail=False, methods=['get'], permission_classes=[AllowAny])
    @method_decorator(cache_page(60 * 5))
    def packs_conseils(self, request):
        """Suggestions de packs conseils pour les clients."""
        packs = [
            {
                'id': 'pack-semis',
                'titre': 'Pack démarrage semis',
                'description': 'Semence, fertilisant starter et conseils d’utilisation pour un meilleur établissement de votre culture.',
                'lien': '/client/espace',
            },
            {
                'id': 'pack-protection',
                'titre': 'Pack protection intégrée',
                'description': 'Choix d’intrants sécurisés et support technique pour la protection des plantes en saison des pluies.',
                'lien': '/client/espace',
            },
            {
                'id': 'pack-rendement',
                'titre': 'Pack retour sur investissement',
                'description': 'Combinaison d’engrais et d’outil de suivi pour limiter les pertes et améliorer le rendement.',
                'lien': '/client/espace',
            },
        ]
        response = Response(packs)
        response['Cache-Control'] = 'public, max-age=300, stale-while-revalidate=60'
        return response

    @action(detail=True, methods=['get'], permission_classes=[AllowAny])
    @method_decorator(cache_page(60 * 5))
    def complementaires(self, request, pk=None):
        produit = self.get_object()
        complementaires = Produit.objects.filter(
            actif=True
        ).exclude(pk=produit.pk).filter(
            Q(categorie=produit.categorie) | Q(variete__iexact=produit.variete)
        ).order_by('-en_vedette', '-quantite_stock')[:8]
        response = Response(ProduitListSerializer(complementaires, many=True).data)
        response['Cache-Control'] = 'public, max-age=300, stale-while-revalidate=60'
        return response

    @action(detail=True, methods=['get'], permission_classes=[AllowAny])
    @method_decorator(cache_page(60 * 5))
    def avis(self, request, pk=None):
        produit = self.get_object()
        avis = produit.avis.filter(est_publie=True)[:6]
        response = Response({
            'note_moyenne': produit.note_moyenne,
            'avis_count': produit.avis_count,
            'avis_recents': [
                {
                    'id': a.id,
                    'auteur_nom': a.auteur_nom or (a.client.nom_complet if a.client else 'Client anonyme'),
                    'note': a.note,
                    'commentaire': a.commentaire,
                    'date_creation': a.date_creation,
                }
                for a in avis
            ]
        })
        response['Cache-Control'] = 'public, max-age=300, stale-while-revalidate=60'
        return response

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def poster_avis(self, request, pk=None):
        produit = self.get_object()
        note = int(request.data.get('note', 5))
        commentaire = request.data.get('commentaire', '').strip()
        auteur_nom = request.data.get('auteur_nom', '')
        if note < 1 or note > 5:
            return Response({'erreur': 'La note doit être entre 1 et 5.'}, status=400)

        client = None
        if hasattr(request.user, 'client'):
            client = request.user.client
            auteur_nom = auteur_nom or client.nom_complet

        avis = ProduitAvis.objects.create(
            produit=produit,
            client=client,
            auteur_nom=auteur_nom,
            note=note,
            commentaire=commentaire,
            est_publie=True,
        )
        return Response({
            'id': avis.id,
            'auteur_nom': avis.auteur_nom or 'Client anonyme',
            'note': avis.note,
            'commentaire': avis.commentaire,
            'date_creation': avis.date_creation,
        }, status=201)

    @action(detail=True, methods=['get'], permission_classes=[AllowAny])
    def achetes_ensemble(self, request, pk=None):
        produit = self.get_object()
        commandes_ids = LigneCommande.objects.filter(
            produit=produit,
            commande__statut__in=[Commande.Statut.PAYEE, Commande.Statut.PREPARATION, Commande.Statut.EXPEDITION, Commande.Statut.LIVREE]
        ).values_list('commande_id', flat=True)
        co_produits = LigneCommande.objects.filter(
            commande_id__in=commandes_ids
        ).exclude(produit=produit).values('produit').annotate(
            total_quantite=Sum('quantite')
        ).order_by('-total_quantite')[:8]
        produit_ids = [item['produit'] for item in co_produits]
        produits = list(Produit.objects.filter(id__in=produit_ids, actif=True))
        produits.sort(key=lambda p: produit_ids.index(p.id) if p.id in produit_ids else 0)
        return Response(ProduitListSerializer(produits, many=True).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def ajuster_stock(self, request, pk=None):
        """Ajustement manuel du stock (inventaire)"""
        produit = self.get_object()
        if not request.user.is_superuser and not request.user.is_staff:
            vendor_profile = get_vendor_profile(request.user)
            if vendor_profile is None or produit.vendeur_id != vendor_profile.id:
                raise PermissionDenied('Accès refusé')

        quantite = request.data.get('quantite')
        motif = request.data.get('motif', 'Ajustement inventaire')
        type_mouvement = request.data.get('type', MouvementStock.TypeMouvement.AJUSTEMENT)

        if quantite is None:
            return Response({'erreur': 'quantite est requis'}, status=400)

        stock_avant = produit.quantite_stock
        produit.quantite_stock += int(quantite)
        if produit.quantite_stock < 0:
            return Response({'erreur': 'Le stock ne peut pas être négatif'}, status=400)
        produit.save()

        MouvementStock.objects.create(
            produit=produit,
            type=type_mouvement,
            quantite=int(quantite),
            stock_avant=stock_avant,
            stock_apres=produit.quantite_stock,
            motif=motif,
            cree_par=request.user
        )

        return Response({
            'message': f"Stock ajusté : {stock_avant} → {produit.quantite_stock}",
            'stock_actuel': produit.quantite_stock
        })

    @action(detail=True, methods=['get'], permission_classes=[IsAuthenticated])
    def historique_stock(self, request, pk=None):
        """Historique des mouvements de stock d'un produit"""
        produit = self.get_object()
        if not request.user.is_superuser and not request.user.is_staff:
            vendor_profile = get_vendor_profile(request.user)
            if vendor_profile is None or produit.vendeur_id != vendor_profile.id:
                raise PermissionDenied('Accès refusé')
        mouvements = produit.mouvements.all()[:50]
        return Response(MouvementStockSerializer(mouvements, many=True).data)

    @action(detail=False, methods=['get'], permission_classes=[IsAdminUser])
    def export_csv(self, request):
        """Exporter les produits vers un CSV pour mise à jour en masse"""
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="produits_export.csv"'
        writer = csv.writer(response)
        writer.writerow([
            'id', 'reference', 'nom', 'prix_unitaire', 'quantite_stock',
            'seuil_alerte', 'en_vedette', 'nouveau', 'stock_limite', 'actif', 'emplacement_stock'
        ])
        for produit in Produit.objects.all().order_by('reference'):
            writer.writerow([
                produit.id,
                produit.reference,
                produit.nom,
                int(produit.prix_unitaire),
                produit.quantite_stock,
                produit.seuil_alerte,
                produit.en_vedette,
                produit.nouveau,
                produit.stock_limite,
                produit.actif,
                produit.emplacement_stock,
            ])
        return response

    @action(detail=False, methods=['post'], permission_classes=[IsAdminUser], parser_classes=[MultiPartParser])
    def import_csv(self, request):
        """Importer un CSV de mise à jour des prix et stocks"""
        fichier = request.FILES.get('file')
        if not fichier:
            return Response({'erreur': 'Fichier CSV requis.'}, status=400)

        try:
            contenu = fichier.read().decode('utf-8')
        except Exception:
            return Response({'erreur': 'Impossible de lire le fichier CSV.'}, status=400)

        lecteur = csv.DictReader(io.StringIO(contenu))
        erreurs = []
        mis_a_jour = 0

        def parse_int(val, field_name):
            if val is None or str(val).strip() == '':
                return None
            cleaned = str(val).strip().replace(' ', '').replace('.', '').replace(',', '')
            return int(cleaned)

        def parse_decimal(val, field_name):
            if val is None or str(val).strip() == '':
                return None
            text = str(val).strip().replace(' ', '').replace(',', '.')
            return Decimal(text)

        with transaction.atomic():
            for numero_ligne, ligne in enumerate(lecteur, start=2):
                reference = (ligne.get('reference') or ligne.get('id') or '').strip()
                if not reference:
                    erreurs.append(f'Ligne {numero_ligne}: reference ou id manquant.')
                    continue

                produit_query = Q(reference__iexact=reference)
                try:
                    produit_uuid = uuid.UUID(reference)
                    produit_query |= Q(id=produit_uuid)
                except (ValueError, TypeError, AttributeError):
                    produit_uuid = None

                produit = Produit.objects.select_for_update().filter(produit_query).first()
                if not produit:
                    erreurs.append(f'Ligne {numero_ligne}: produit {reference} introuvable.')
                    continue

                try:
                    if 'prix_unitaire' in ligne:
                        prix_val = parse_decimal(ligne['prix_unitaire'], 'prix_unitaire')
                        if prix_val is not None:
                            if prix_val < 0:
                                raise ValueError('Le prix unitaire doit être positif.')
                            produit.prix_unitaire = prix_val
                    if 'quantite_stock' in ligne:
                        q_val = parse_int(ligne['quantite_stock'], 'quantite_stock')
                        if q_val is not None:
                            if q_val < 0:
                                raise ValueError('La quantité en stock ne peut pas être négative.')
                            produit.quantite_stock = q_val
                    if 'seuil_alerte' in ligne:
                        s_val = parse_int(ligne['seuil_alerte'], 'seuil_alerte')
                        if s_val is not None:
                            produit.seuil_alerte = s_val
                    if 'emplacement_stock' in ligne and ligne['emplacement_stock'] is not None:
                        produit.emplacement_stock = ligne['emplacement_stock'].strip()
                    if 'en_vedette' in ligne and ligne['en_vedette'] is not None:
                        produit.en_vedette = str(ligne['en_vedette']).strip().lower() in ['1', 'true', 'oui', 'yes']
                    if 'nouveau' in ligne and ligne['nouveau'] is not None:
                        produit.nouveau = str(ligne['nouveau']).strip().lower() in ['1', 'true', 'oui', 'yes']
                    if 'actif' in ligne and ligne['actif'] is not None:
                        produit.actif = str(ligne['actif']).strip().lower() in ['1', 'true', 'oui', 'yes']
                    produit.save()
                    mis_a_jour += 1
                except Exception as e:
                    erreurs.append(f'Ligne {numero_ligne}: erreur {str(e)}')

        return Response({
            'mis_a_jour': mis_a_jour,
            'erreurs': erreurs,
        })

    def perform_update(self, serializer):
        user = self.request.user
        instance = self.get_object()
        if not user.is_superuser and not user.is_staff:
            vendor_profile = get_vendor_profile(user)
            if vendor_profile is None or instance.vendeur_id != vendor_profile.id:
                raise PermissionDenied('Accès refusé.')

        # Audit minimal : consigner les champs modifiés par l'utilisateur
        before = {
            'prix_unitaire': getattr(instance, 'prix_unitaire', None),
            'quantite_stock': getattr(instance, 'quantite_stock', None),
            'nom': getattr(instance, 'nom', None),
            'actif': getattr(instance, 'actif', None),
        }
        updated = serializer.save(vendeur=instance.vendeur)
        after = {
            'prix_unitaire': getattr(updated, 'prix_unitaire', None),
            'quantite_stock': getattr(updated, 'quantite_stock', None),
            'nom': getattr(updated, 'nom', None),
            'actif': getattr(updated, 'actif', None),
        }
        changes = {k: {'before': before[k], 'after': after[k]} for k in before if before[k] != after[k]}
        if changes:
            logger.info("Produit modifié par %s (id=%s) : %s", getattr(self.request.user, 'username', 'anonymous'), updated.id, changes)

    def perform_destroy(self, instance):
        user = self.request.user
        if not user.is_superuser and not user.is_staff:
            vendor_profile = get_vendor_profile(user)
            if vendor_profile is None or instance.vendeur_id != vendor_profile.id:
                raise PermissionDenied('Accès refusé.')
        # Soft-delete pour éviter suppression accidentelle et perte de données
        instance.actif = False
        instance.save()
        logger.info("Produit désactivé (soft-delete) par %s (id=%s)", getattr(self.request.user, 'username', 'anonymous'), instance.id)


class OffreViewSet(viewsets.ModelViewSet):
    """Gestion des promotions / offres pour les vendeurs et les admins"""
    queryset = Offre.objects.select_related('produit', 'cree_par')
    serializer_class = OffreSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['produit', 'actif']
    ordering_fields = ['date_debut', 'date_fin', 'date_creation']

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.is_staff:
            return Offre.objects.select_related('produit', 'cree_par').all()
        vendor_profile = get_vendor_profile(user)
        if vendor_profile is None:
            return Offre.objects.none()
        return Offre.objects.select_related('produit', 'cree_par').filter(produit__vendeur=vendor_profile)

    def perform_create(self, serializer):
        user = self.request.user
        vendor_profile = get_vendor_profile(user)
        if user.is_superuser or user.is_staff:
            serializer.save(cree_par=user)
            return
        if vendor_profile is None:
            raise PermissionDenied('Accès refusé: profil vendeur requis.')
        produit = serializer.validated_data.get('produit')
        if produit.vendeur_id != vendor_profile.id:
            raise PermissionDenied('Vous ne pouvez créer une offre que pour vos propres produits.')
        serializer.save(cree_par=user)

    def perform_update(self, serializer):
        user = self.request.user
        offre = self.get_object()
        if not user.is_superuser and not user.is_staff:
            vendor_profile = get_vendor_profile(user)
            if vendor_profile is None or offre.produit.vendeur_id != vendor_profile.id:
                raise PermissionDenied('Accès refusé.')
        serializer.save()

    def perform_destroy(self, instance):
        user = self.request.user
        if not user.is_superuser and not user.is_staff:
            vendor_profile = get_vendor_profile(user)
            if vendor_profile is None or instance.produit.vendeur_id != vendor_profile.id:
                raise PermissionDenied('Accès refusé.')
        instance.actif = False
        instance.save()


# ============================================================
# CLIENTS (CRM)
# ============================================================

class ClientViewSet(viewsets.ModelViewSet):
    """Gestion CRM des clients"""
    queryset = Client.objects.prefetch_related('adresses').all()
    serializer_class = ClientSerializer
    permission_classes = [IsAuthenticated]
    search_fields = ['nom_complet', 'telephone', 'code_client', 'email']
    filterset_fields = ['region', 'statut', 'cotonculteur', 'zone_office_niger']
    ordering_fields = ['date_inscription', 'dernier_achat', 'points_fidelite']

    def get_permissions(self):
        if self.action == 'create':
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.is_staff:
            return Client.objects.prefetch_related('adresses').all()
        try:
            client = Client.objects.get(user=user)
            return Client.objects.filter(pk=client.pk).prefetch_related('adresses')
        except Client.DoesNotExist:
            return Client.objects.none()

    def perform_create(self, serializer):
        client = serializer.save()
        # Envoyer SMS et e-mail de bienvenue
        from agroshop.apps.notifications.service import envoyer_bienvenue, envoyer_onboarding_email
        envoyer_bienvenue(client)
        envoyer_onboarding_email(client)

    @action(detail=True, methods=['get'])
    def historique_commandes(self, request, pk=None):
        """Historique complet des commandes d'un client"""
        client = self.get_object()
        commandes = client.commandes.exclude(statut='panier').order_by('-date_creation')
        return Response(CommandeSerializer(commandes, many=True).data)

    @action(detail=True, methods=['get'])
    def recommandations(self, request, pk=None):
        client = self.get_object()
        try:
            from .recommender import get_recommendations_for_client
            produits = get_recommendations_for_client(client, limit=8)
            if not produits:
                # fallback to previous simple category-based logic
                deja_achetes = LigneCommande.objects.filter(
                    commande__client=client,
                    commande__statut__in=[Commande.Statut.PAYEE, Commande.Statut.PREPARATION, Commande.Statut.EXPEDITION, Commande.Statut.LIVREE]
                ).values_list('produit_id', flat=True)
                categories = LigneCommande.objects.filter(
                    commande__client=client,
                    commande__statut__in=[Commande.Statut.PAYEE, Commande.Statut.PREPARATION, Commande.Statut.EXPEDITION, Commande.Statut.LIVREE]
                ).values('produit__categorie').annotate(
                    count=Count('id')
                ).order_by('-count')[:3]
                categories_ids = [item['produit__categorie'] for item in categories]
                produits = list(Produit.objects.filter(
                    actif=True,
                    categorie_id__in=categories_ids
                ).exclude(id__in=deja_achetes).order_by('-en_vedette', '-nouveau', '-quantite_stock')[:8])
                if not produits:
                    produits = list(Produit.objects.filter(actif=True).exclude(id__in=deja_achetes).order_by('-en_vedette', '-nouveau', '-quantite_stock')[:8])
            return Response(ProduitListSerializer(produits, many=True).data)
        except Exception as e:
            logger.exception("Erreur recommandations client: %s", e)
            return Response([], status=200)

    @action(detail=True, methods=['get'])
    def historique_fidelite(self, request, pk=None):
        """Historique des points de fidélité"""
        client = self.get_object()
        transactions = client.transactions_fidelite.all()[:50]
        return Response(TransactionFideliteSerializer(transactions, many=True).data)

    @action(detail=True, methods=['get'])
    def resume(self, request, pk=None):
        """Résumé complet du client pour la fiche CRM"""
        client = self.get_object()
        commandes = client.commandes.filter(
            statut__in=['livree', 'payee', 'preparation', 'expedition']
        )
        return Response({
            'client': ClientSerializer(client).data,
            'stats': {
                'nb_commandes': commandes.count(),
                'total_achats': int(commandes.aggregate(t=Sum('montant_total'))['t'] or 0),
                'panier_moyen': int(commandes.aggregate(t=Sum('montant_total'))['t'] or 0)
                                 // max(commandes.count(), 1),
                'points_fidelite': client.points_fidelite,
                'statut': client.statut,
            }
        })


class AdresseViewSet(viewsets.ModelViewSet):
    """Adresses de livraison d'un client"""
    serializer_class = AdresseSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        client_pk = self.kwargs['client_pk']
        user = self.request.user
        if user.is_superuser or user.is_staff:
            return Adresse.objects.filter(client_id=client_pk)

        try:
            client = Client.objects.get(user=user)
        except Client.DoesNotExist:
            raise PermissionDenied('Profil client introuvable')

        if str(client.pk) != str(client_pk):
            raise PermissionDenied('Accès refusé')

        return Adresse.objects.filter(client_id=client_pk)

    def perform_create(self, serializer):
        client = Client.objects.get(pk=self.kwargs['client_pk'])
        user = self.request.user
        if not (user.is_superuser or user.is_staff) and client.user != user:
            raise PermissionDenied('Accès refusé')
        serializer.save(client=client)


# ============================================================
# COMMANDES
# ============================================================

class CommandeViewSet(viewsets.ModelViewSet):
    """Gestion complète des commandes"""
    queryset = Commande.objects.select_related('client').prefetch_related('lignes__produit').all()
    serializer_class = CommandeSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['statut', 'client', 'mode_retrait']
    ordering_fields = ['date_creation', 'montant_total']

    def get_permissions(self):
        if self.action in ['changer_statut', 'par_statut', 'update', 'partial_update', 'destroy']:
            return [IsAdminUser()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.is_staff:
            return Commande.objects.select_related('client').prefetch_related('lignes__produit').all()
        try:
            client = Client.objects.get(user=user)
            return Commande.objects.select_related('client').prefetch_related('lignes__produit').filter(client=client)
        except Client.DoesNotExist:
            return Commande.objects.none()

    @action(detail=False, methods=['get'], permission_classes=[AllowAny])
    def numero(self, request):
        """Recherche publique d'une commande par numéro."""
        numero = request.query_params.get('numero', '').strip()
        if not numero:
            return Response({'erreur': 'Le numéro de commande est requis.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            commande = Commande.objects.select_related('client').prefetch_related('lignes__produit').get(numero__iexact=numero)
        except Commande.DoesNotExist:
            return Response({'erreur': f'Commande {numero} introuvable.'}, status=status.HTTP_404_NOT_FOUND)

        return Response(CommandeSerializer(commande).data)

    def _get_client(self, request):
        try:
            return Client.objects.get(user=request.user)
        except Client.DoesNotExist:
            raise PermissionDenied('Profil client introuvable')

    def _get_panier(self, client):
        return Commande.objects.filter(client=client, statut=Commande.Statut.PANIER).order_by('-date_creation').first()

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def panier(self, request):
        """Panier persistant côté serveur pour le client connecté"""
        client = self._get_client(request)
        panier = self._get_panier(client)
        if not panier:
            return Response({'panier': None, 'lignes': []})
        return Response(CommandeSerializer(panier).data)

    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated], throttle_classes=[UserRateThrottle])
    def sauvegarder_panier(self, request):
        """Sauvegarde ou met à jour le panier du client sans le confirmer"""
        serializer = CreerCommandeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        client = self._get_client(request)
        panier = self._get_panier(client)
        if panier is None:
            panier = Commande(client=client, statut=Commande.Statut.PANIER)

        panier.mode_retrait = data['mode_retrait']
        panier.region_livraison = data.get('region_livraison', client.region)
        panier.instructions_livraison = data.get('instructions_livraison', '')
        panier.date_livraison_souhaitee = data.get('date_livraison_souhaitee')
        panier.notes_client = data.get('notes_client', '')

        if data.get('adresse_id'):
            try:
                adresse = Adresse.objects.get(id=data['adresse_id'], client=client)
                panier.adresse_livraison = adresse
                panier.region_livraison = adresse.region
            except Adresse.DoesNotExist:
                panier.adresse_livraison = None

        panier.save()
        panier.lignes.all().delete()

        for ligne_data in data['lignes']:
            LigneCommande.objects.create(
                commande=panier,
                produit=ligne_data['produit'],
                quantite=ligne_data['quantite'],
                prix_unitaire=ligne_data['produit'].prix_unitaire,
                notes=ligne_data.get('notes', ''),
            )

        panier.calculer_totaux()
        return Response(CommandeSerializer(panier).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated], throttle_classes=[UserRateThrottle])
    def checkout(self, request, pk=None):
        """Confirme le panier côté serveur et réserve le stock"""
        commande = self.get_object()
        client = self._get_client(request)
        if commande.client != client:
            raise PermissionDenied('Commande non autorisée')
        if commande.statut != Commande.Statut.PANIER:
            return Response({'erreur': 'Seule une commande en statut PANIER peut être confirmée.'}, status=400)

        serializer = CreerCommandeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if data.get('adresse_id'):
            try:
                adresse = Adresse.objects.get(id=data['adresse_id'], client=client)
                commande.adresse_livraison = adresse
                commande.region_livraison = adresse.region
            except Adresse.DoesNotExist:
                pass

        commande.mode_retrait = data['mode_retrait']
        commande.instructions_livraison = data.get('instructions_livraison', '')
        commande.date_livraison_souhaitee = data.get('date_livraison_souhaitee')
        commande.notes_client = data.get('notes_client', '')
        commande.calculer_totaux()

        try:
            with transaction.atomic():
                commande.confirmer()
        except Exception as e:
            return Response({'erreur': str(e)}, status=400)

        return Response(CommandeSerializer(commande).data)

    @action(detail=False, methods=['delete'], permission_classes=[IsAuthenticated])
    def vider_panier(self, request):
        client = self._get_client(request)
        panier = self._get_panier(client)
        if panier:
            panier.lignes.all().delete()
            panier.delete()
        return Response({'status': 'panier_vide'})

    def create(self, request):
        """Créer une commande depuis le panier"""
        try:
            serializer = CreerCommandeSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            data = serializer.validated_data
        except Exception as e:
            logger.warning(f"Erreur validation créer commande: {e}")
            return Response({'erreur': str(e)}, status=400)

        # Récupérer le client
        try:
            client = Client.objects.get(user=request.user)
        except Client.DoesNotExist:
            logger.warning(f"Client introuvable pour user {request.user}")
            return Response(
                {'erreur': 'Profil client introuvable. Complétez votre inscription.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Valider que le panier n'est pas vide
        if not data.get('lignes'):
            logger.warning(f"Tentative création commande avec panier vide pour {client.nom_complet}")
            return Response(
                {'erreur': 'Votre panier est vide. Ajoutez des produits avant de commander.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Création de la commande + réservation de stock de manière atomique
        try:
            with transaction.atomic():
                # Créer la commande
                commande = Commande.objects.create(
                    client=client,
                    mode_retrait=data['mode_retrait'],
                    region_livraison=data.get('region_livraison', client.region),
                    instructions_livraison=data.get('instructions_livraison', ''),
                    date_livraison_souhaitee=data.get('date_livraison_souhaitee'),
                    notes_client=data.get('notes_client', ''),
                )

                # Ajouter l'adresse si fournie
                if data.get('adresse_id'):
                    try:
                        adresse = Adresse.objects.get(id=data['adresse_id'], client=client)
                        commande.adresse_livraison = adresse
                        commande.region_livraison = adresse.region
                    except Adresse.DoesNotExist:
                        logger.warning(f"Adresse {data['adresse_id']} introuvable pour {client.nom_complet}")

                # Créer les lignes en verrouillant chaque produit pour éviter la sur-vente
                for idx, ligne_data in enumerate(data['lignes']):
                    try:
                        # Verrouiller la ligne produit
                        produit_locked = Produit.objects.select_for_update().get(pk=ligne_data['produit'].id)
                        LigneCommande.objects.create(
                            commande=commande,
                            produit=produit_locked,
                            quantite=ligne_data['quantite'],
                            prix_unitaire=produit_locked.prix_unitaire,
                            notes=ligne_data.get('notes', '')
                        )
                    except Produit.DoesNotExist:
                        logger.error(f"Produit {ligne_data['produit'].id} introuvable à la ligne {idx}")
                        raise ValueError(f"Produit '{ligne_data.get('produit_nom', 'inconnu')}' n'existe plus")

                # Appliquer points fidélité
                points = data.get('points_a_utiliser', 0)
                if points > 0:
                    try:
                        reduction = client.utiliser_points(points)
                        commande.reduction_points = reduction
                        commande.points_utilises = points
                    except ValueError as e:
                        logger.warning(f"Points invalides pour {client.nom_complet}: {e}")
                        raise

                # Appliquer code promo
                code_promo_str = data.get('code_promo', '').strip().upper()
                if code_promo_str:
                    try:
                        promo = CodePromo.objects.get(
                            code=code_promo_str, actif=True,
                            date_debut__lte=timezone.now(), date_fin__gte=timezone.now()
                        )
                        commande.code_promo = promo
                    except CodePromo.DoesNotExist:
                        logger.warning(f"Code promo '{code_promo_str}' invalide ou expiré")
                        raise ValueError(f"Code promo '{code_promo_str}' est invalide ou a expiré")

                commande.calculer_totaux()

                # Confirmer la commande (vérifie et réserve le stock)
                try:
                    commande.confirmer()
                except Exception as confirm_err:
                    logger.error(f"Erreur confirmation commande: {confirm_err}")
                    raise ValueError(str(confirm_err))
                    
        except ValueError as e:
            # En cas d'erreur métier (ex: points insuffisants, promo invalide)
            logger.warning(f"Erreur métier création commande: {e}")
            return Response({'erreur': str(e)}, status=400)
        except Exception as e:
            # Toute autre erreur provoque rollback automatique
            logger.error(f"Erreur création commande: {type(e).__name__}: {e}", exc_info=True)
            return Response(
                {'erreur': 'Erreur lors de la création de la commande. Veuillez réessayer ou contactez le support.'},
                status=500
            )

        logger.info(f"Commande créée: {commande.numero} | Client: {client.nom_complet} | Montant: {commande.montant_total}")
        return Response(CommandeSerializer(commande).data, status=status.HTTP_201_CREATED)


    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def reorder(self, request, pk=None):
        commande = self.get_object()
        client = self._get_client(request)
        if commande.client != client:
            raise PermissionDenied('Commande non autorisée')
        if commande.statut == Commande.Statut.PANIER:
            return Response({'erreur': 'Impossible de reprendre un panier en cours.'}, status=400)

        panier = self._get_panier(client)
        if panier is None:
            panier = Commande(client=client, statut=Commande.Statut.PANIER)

        panier.mode_retrait = commande.mode_retrait
        panier.region_livraison = commande.region_livraison
        panier.instructions_livraison = commande.instructions_livraison
        panier.date_livraison_souhaitee = commande.date_livraison_souhaitee
        panier.notes_client = f"Reprise de commande {commande.numero}"
        panier.adresse_livraison = commande.adresse_livraison
        panier.save()

        panier.lignes.all().delete()
        warnings = []

        for ligne in commande.lignes.all():
            produit = ligne.produit
            if not produit.actif:
                warnings.append(f"Produit retiré du catalogue : {produit.nom}")
                continue

            quantite = ligne.quantite
            if produit.stock_disponible < quantite:
                if produit.stock_disponible <= 0:
                    warnings.append(f"Produit hors stock : {produit.nom}")
                    continue
                warnings.append(
                    f"Stock réduit pour {produit.nom} : {produit.stock_disponible} disponible"
                )
                quantite = produit.stock_disponible

            LigneCommande.objects.create(
                commande=panier,
                produit=produit,
                quantite=quantite,
                prix_unitaire=produit.prix_unitaire,
                notes=ligne.notes,
            )

        panier.calculer_totaux()
        response_data = CommandeSerializer(panier).data
        if warnings:
            response_data['warnings'] = warnings
        return Response(response_data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def annuler(self, request, pk=None):
        """Annule une commande confirmée en attente de paiement (client propriétaire)."""
        commande = self.get_object()
        user = request.user

        if not (user.is_superuser or user.is_staff):
            if commande.client.user != user:
                raise PermissionDenied('Accès refusé')

        if commande.statut != Commande.Statut.CONFIRMEE:
            return Response(
                {'erreur': 'Seule une commande confirmée en attente de paiement peut être annulée.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        for ligne in commande.lignes.all():
            try:
                produit = ligne.produit
                produit.stock_reserve = max(0, produit.stock_reserve - ligne.quantite)
                produit.save()
            except Exception:
                continue

        commande.statut = Commande.Statut.ANNULEE
        commande.save()

        try:
            from agroshop.apps.notifications.service import envoyer_annulation_commande
            envoyer_annulation_commande(commande)
        except Exception:
            logger.exception(f"Impossible d'envoyer la notification d'annulation pour {commande.numero}")

        return Response(CommandeSerializer(commande).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def changer_statut(self, request, pk=None):
        """Change le statut d'une commande (pour le vendeur ou admin)"""
        commande = self.get_object()
        user = request.user
        if not (user.is_superuser or user.is_staff):
            vendor_profile = get_vendor_profile(user)
            if not vendor_profile:
                raise PermissionDenied('Accès refusé')
            lignes_vendeur = commande.lignes.filter(produit__vendeur=vendor_profile)
            if not lignes_vendeur.exists():
                raise PermissionDenied('Accès refusé: vous n\'êtes pas vendeur sur cette commande')

        nouveau_statut = request.data.get('statut')
        notes = request.data.get('notes', '')

        statuts_valides = [s[0] for s in Commande.Statut.choices]
        if nouveau_statut not in statuts_valides:
            return Response({'erreur': f"Statut invalide. Valeurs possibles: {statuts_valides}"}, status=400)

        ancien_statut = commande.statut
        commande.statut = nouveau_statut
        if notes:
            commande.notes_vendeur += f"\n[{timezone.now().strftime('%d/%m/%Y %H:%M')}] {notes}"

        if nouveau_statut == Commande.Statut.EXPEDITION:
            commande.date_expedition = timezone.now()
            from agroshop.apps.notifications.service import envoyer_expedition
            envoyer_expedition(commande, timezone.now() + timedelta(days=2))

        elif nouveau_statut == Commande.Statut.LIVREE:
            commande.date_livraison_effective = timezone.now()
            from agroshop.apps.notifications.service import envoyer_livraison
            envoyer_livraison(commande)

        commande.save()
        logger.info(f"Statut commande {commande.numero}: {ancien_statut} → {nouveau_statut}")
        return Response(CommandeSerializer(commande).data)

    @action(detail=False, methods=['get'], permission_classes=[IsAdminUser])
    def par_statut(self, request):
        """Compte les commandes par statut — pour le dashboard"""
        stats = Commande.objects.values('statut').annotate(
            count=Count('id'), total=Sum('montant_total')
        )
        return Response(stats)


# ============================================================
# PAIEMENTS
# ============================================================

@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([PaiementThrottle])
def initier_paiement(request):
    """
    Initie un paiement Mobile Money.
    Le client choisit son opérateur, on retourne l'URL ou le message.
    """
    serializer = InitierPaiementSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    try:
        # Verrouiller la commande pour éviter les races lors de l'initiation du paiement
        with transaction.atomic():
            commande = Commande.objects.select_for_update(nowait=False).get(
                id=data['commande_id'],
                statut=Commande.Statut.CONFIRMEE
            )
            # Idempotence: support d'une clé fournie en header 'Idempotency-Key' ou body 'idempotency_key'
            idemp_key = request.headers.get('Idempotency-Key') or request.data.get('idempotency_key')
            cache_key = None
            if idemp_key:
                cache_key = f"init_paiement:{commande.id}:{data.get('operateur') or ''}:{idemp_key}"
                cached = cache.get(cache_key)
                if cached:
                    try:
                        existing = Paiement.objects.get(id=cached)
                        return Response({
                            'success': True,
                            'operateur': existing.operateur,
                            'commande': commande.numero,
                            'url_paiement': existing.url_paiement,
                            'reference': existing.reference_interne,
                            'paiement_id': str(existing.id),
                            'note': 'idempotent_return',
                        })
                    except Paiement.DoesNotExist:
                        cache.delete(cache_key)

            # Vérifier s'il existe déjà un paiement en cours pour cette commande
            existing = Paiement.objects.filter(
                commande=commande,
                statut__in=[Paiement.Statut.INITIE, Paiement.Statut.EN_ATTENTE]
            ).order_by('-date_initiation').first()
            if existing:
                return Response({
                    'success': True,
                    'note': 'paiement_deja_initie',
                    'paiement_id': str(existing.id),
                    'operateur': existing.operateur,
                    'url_paiement': existing.url_paiement,
                    'reference': existing.reference_interne,
                })
    except Commande.DoesNotExist:
        return Response(
            {'erreur': 'Commande introuvable ou déjà payée'},
            status=status.HTTP_404_NOT_FOUND
        )

    # Vérifier que la commande appartient bien au client
    try:
        client = Client.objects.get(user=request.user)
        if commande.client != client:
            return Response({'erreur': 'Commande non autorisée'}, status=403)
    except Client.DoesNotExist:
        return Response({'erreur': 'Client introuvable'}, status=400)

    operateur = data['operateur']
    telephone = data['telephone']

    # Idempotence: support d'une clé fournie en header 'Idempotency-Key' ou body 'idempotency_key'
    idemp_key = request.headers.get('Idempotency-Key') or request.data.get('idempotency_key')
    cache_key = None
    if idemp_key:
        cache_key = f"init_paiement:{commande.id}:{operateur}:{idemp_key}"
        cached = cache.get(cache_key)
        if cached:
            # Retourner l'enregistrement existant (prévenu contre duplication)
            try:
                existing = Paiement.objects.get(id=cached)
                return Response({
                    'success': True,
                    'operateur': existing.operateur,
                    'commande': commande.numero,
                    'url_paiement': existing.url_paiement,
                    'reference': existing.reference_interne,
                    'paiement_id': str(existing.id),
                    'note': 'idempotent_return',
                })
            except Paiement.DoesNotExist:
                # cache stale, continuer
                cache.delete(cache_key)

    try:
        if operateur == Paiement.Operateur.ORANGE_MONEY:
            resultat = PaiementService.initier_orange_money(commande, telephone)
        elif operateur == Paiement.Operateur.WAVE:
            resultat = PaiementService.initier_wave(commande, telephone)
        elif operateur == Paiement.Operateur.MOOV_MONEY:
            resultat = PaiementService.initier_moov_money(commande, telephone)
        else:
            return Response({'erreur': 'Opérateur non supporté'}, status=400)
        # Enregistrer la clé d'idempotence si fournie
        if cache_key and resultat.get('paiement_id'):
            try:
                cache.set(cache_key, resultat.get('paiement_id'), timeout=60 * 5)  # 5 minutes
            except Exception:
                logger.exception('Impossible de stocker la clé d\'idempotence dans le cache')

        return Response({
            'success': True,
            'operateur': operateur,
            'commande': commande.numero,
            **resultat
        })

    except Exception as e:
        logger.error(f"Erreur paiement {operateur}: {e}")
        return Response(
            {'erreur': f"Erreur lors de l'initiation du paiement: {str(e)}"},
            status=status.HTTP_503_SERVICE_UNAVAILABLE
        )


@api_view(['POST'])
@permission_classes([AllowAny])  # Webhooks viennent des opérateurs, pas d'auth JWT
def webhook_orange(request):
    """Webhook Orange Money — appelé automatiquement après paiement client"""
    try:
        signature = request.headers.get('X-Orange-Signature', '')
        PaiementService.traiter_webhook_orange(request.body, signature)
        return Response({'status': 'ok'})
    except PermissionError:
        return Response({'erreur': 'Signature invalide'}, status=403)
    except Exception as e:
        logger.error(f"Erreur webhook Orange: {e}")
        return Response({'erreur': 'Erreur traitement'}, status=500)


@api_view(['POST'])
@permission_classes([AllowAny])
def webhook_wave(request):
    """Webhook Wave Mali"""
    try:
        signature = request.headers.get('X-Wave-Signature', '')
        PaiementService.traiter_webhook_wave(request.body, signature)
        return Response({'status': 'ok'})
    except PermissionError:
        return Response({'erreur': 'Signature invalide'}, status=403)
    except Exception as e:
        logger.error(f"Erreur webhook Wave: {e}")
        return Response({'erreur': 'Erreur traitement'}, status=500)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def liste_payouts(request):
    """Liste des payouts. Admin voit tout, vendeur voit ses payouts uniquement."""
    user = request.user
    from django.db.models import Q
    if user.is_superuser or user.is_staff:
        payouts = Payout.objects.order_by('-date_initiation')
    else:
        # Vendeur peut voir ses payouts : soit payout.vendeur = user, soit produits liés à sa boutique
        vendor_profile = get_vendor_profile(user)
        if vendor_profile:
            payouts = Payout.objects.filter(
                Q(vendeur=user) | Q(commande__lignes__produit__vendeur=vendor_profile)
            ).distinct().order_by('-date_initiation')
        else:
            payouts = Payout.objects.filter(vendeur=user).order_by('-date_initiation')

    return Response(PayoutSerializer(payouts, many=True).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def payouts_en_attente_retry(request):
    """Liste les payouts qui attendent un réessai (escrow transfer retry).
    
    Montre:
    - État actuel
    - Nombre de tentatives
    - Timestamp du prochain réessai
    - Logs détaillés des tentatives
    """
    now = timezone.now()
    
    # Payouts en attente de réessai programmé
    user = request.user
    base_qs = Payout.objects.filter(
        statut=Payout.Statut.A_TRANSFERER,
        tentatives__gt=0,
        prochaine_tentative__isnull=False,
    )

    if user.is_superuser or user.is_staff:
        payouts_retry = base_qs.order_by('prochaine_tentative')
    else:
        vendor_profile = get_vendor_profile(user)
        if vendor_profile:
            payouts_retry = base_qs.filter(
                Q(vendeur=user) | Q(commande__lignes__produit__vendeur=vendor_profile)
            ).distinct().order_by('prochaine_tentative')
        else:
            payouts_retry = base_qs.filter(vendeur=user).order_by('prochaine_tentative')
    
    # Payouts avec réessai immédiat disponible
    payouts_prets = payouts_retry.filter(prochaine_tentative__lte=now)
    
    # Payouts avec réessai futur
    payouts_futurs = payouts_retry.filter(prochaine_tentative__gt=now)
    
    return Response({
        'prets_pour_retry': PayoutSerializer(payouts_prets, many=True).data,
        'en_attente_retry': PayoutSerializer(payouts_futurs, many=True).data,
        'total_en_attente': payouts_retry.count(),
        'total_prets': payouts_prets.count(),
        'timestamp': now.isoformat(),
    })


def _normaliser_destination(destination):
    if isinstance(destination, list):
        destination = [str(d).strip() for d in destination if str(d).strip()]
        return ', '.join(destination)
    if isinstance(destination, str):
        return destination.strip()
    return ''


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def transferer_payout(request, payout_id):
    """Exécute le transfert réel d'un payout vers le vendeur.
    
    Lances le transfert via l'opérateur mobile money ou bancaire configuré.
    - Détecte automatiquement la meilleure méthode
    - Gère réessais exponentiels en cas d'échec
    - Notifie le vendeur du succès/problème
    - Avance automatiquement la commande si succès
    
    Request:
        destination (optionnel): Numéro de téléphone ou IBAN du vendeur
        
    Response: Sérialisation complète du payout avec statut et logs
    """
    from agroshop.apps.paiements.service import PayoutTransferHandler
    
    payout = get_object_or_404(Payout, pk=payout_id)

    # Vérifier accès: admin/staff ou vendeur propriétaire du payout
    user = request.user
    if not (user.is_superuser or user.is_staff):
        vendor_profile = get_vendor_profile(user)
        owner_ok = False
        if payout.vendeur and payout.vendeur == user:
            owner_ok = True
        if vendor_profile and payout.commande.lignes.filter(produit__vendeur=vendor_profile).exists():
            owner_ok = True
        if not owner_ok:
            raise PermissionDenied('Accès refusé: vous ne pouvez pas exécuter ce payout')

    if payout.statut not in [Payout.Statut.A_TRANSFERER, Payout.Statut.INITIE]:
        return Response(
            {'erreur': f'Le payout doit être dans l\'état À TRANSFÉRER pour pouvoir être exécuté. État actuel: {payout.get_statut_display()}'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Optionnellement, mettre à jour la destination
    destination = _normaliser_destination(request.data.get('destination', ''))
    if destination:
        payout.destination = destination
        payout.save()

    # Exécuter le transfert réel avec tous les réessais
    try:
        success, message = PayoutTransferHandler.execute_transfer(payout)
        
        # Recharger le payout depuis la BD pour avoir les derniers logs
        payout.refresh_from_db()
        
        response_data = PayoutSerializer(payout).data
        response_data['transfer_message'] = message
        
        if success:
            return Response(response_data, status=status.HTTP_200_OK)
        else:
            # Transfert échoué mais réessai programmé
            return Response(response_data, status=status.HTTP_202_ACCEPTED)
    
    except Exception as e:
        logger.exception(f"Erreur lors du transfert payout {payout_id}: {e}")
        return Response(
            {'erreur': f'Erreur lors du transfert: {str(e)}'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def verifier_paiement(request, paiement_id):
    """
    Vérification manuelle du statut d'un paiement.
    Utile si le webhook n'est pas arrivé (réseau instable au Mali).
    """
    statut = PaiementService.verifier_statut_paiement(paiement_id)
    return Response({'statut': statut})


@api_view(['GET'])
@permission_classes([IsAdminUser])
def metrics(request):
    """Exposer des métriques d'application simples pour support et surveillance."""
    return Response(RequestMetrics.snapshot())


# ============================================================
# DASHBOARD VENDEUR
# ============================================================

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dashboard_stats(request):
    """Statistiques pour le tableau de bord vendeur ou administrateur."""
    user = request.user
    if not user.is_superuser and not user.is_staff and get_vendor_profile(user) is None:
        return Response({'erreur': 'Accès refusé.'}, status=status.HTTP_403_FORBIDDEN)

    vendeur_profile = get_vendor_profile(user)
    is_admin = user.is_superuser or user.is_staff
    
    now = timezone.now()
    debut_mois = now.replace(day=1, hour=0, minute=0, second=0)
    debut_semaine = now - timedelta(days=7)
    debut_30_jours = now - timedelta(days=30)

    # Préparation des filtres de base selon le rôle
    if vendeur_profile and not is_admin:
        # Vendeur spécifique : filtrer par ses produits
        lignes_payees = LigneCommande.objects.filter(
            produit__vendeur=vendeur_profile,
            commande__statut__in=['payee', 'preparation', 'expedition', 'livree']
        )
    else:
        # Admin : toutes les commandes payées
        lignes_payees = LigneCommande.objects.filter(
            commande__statut__in=['payee', 'preparation', 'expedition', 'livree']
        )

    # Ventes
    ventes_mois = lignes_payees.filter(
        commande__date_paiement__gte=debut_mois
    ).aggregate(total=Sum('prix_total'))['total'] or 0

    ventes_semaine = lignes_payees.filter(
        commande__date_paiement__gte=debut_semaine
    ).aggregate(total=Sum('prix_total'))['total'] or 0

    # Catégories
    ventes_par_categorie = list(
        lignes_payees.filter(
            commande__date_paiement__gte=debut_mois,
            produit__categorie__isnull=False,
        ).values('produit__categorie__nom').annotate(
            chiffre=Sum('prix_total')
        ).order_by('-chiffre')[:5]
    )

    # Régions
    ventes_par_region = list(
        lignes_payees.filter(
            commande__date_paiement__gte=debut_mois,
        ).values('commande__region_livraison').annotate(
            chiffre=Sum('prix_total')
        ).order_by('-chiffre')[:5]
    )

    # Paiements
    if vendeur_profile and not is_admin:
        paiements_confirmes = Paiement.objects.filter(
            commande__lignes__produit__vendeur=vendeur_profile,
            statut=Paiement.Statut.CONFIRME,
            date_confirmation__gte=debut_mois,
        ).distinct()
    else:
        paiements_confirmes = Paiement.objects.filter(
            statut=Paiement.Statut.CONFIRME,
            date_confirmation__gte=debut_mois,
        )

    paiements_par_operateur = list(
        paiements_confirmes.values('operateur').annotate(
            montant_total=Sum('montant_client')
        ).order_by('-montant_total')
    )
    operateur_labels = dict(Paiement.Operateur.choices)
    for paiement in paiements_par_operateur:
        paiement['operateur_display'] = operateur_labels.get(paiement['operateur'], paiement['operateur'])

    # Segmentation clients
    if vendeur_profile and not is_admin:
        segmentation_clients = list(
            Client.objects.filter(
                commandes__lignes__produit__vendeur=vendeur_profile
            ).values('statut').annotate(count=Count('id')).order_by('-count')
        )
    else:
        segmentation_clients = list(
            Client.objects.values('statut').annotate(count=Count('id')).order_by('-count')
        )

    statut_labels = dict(Client.Statut.choices)
    for segment in segmentation_clients:
        segment['statut_display'] = statut_labels.get(segment['statut'], segment['statut'])

    # Clients actifs
    if vendeur_profile and not is_admin:
        nb_clients_actifs = Client.objects.filter(
            commandes__lignes__produit__vendeur=vendeur_profile,
            dernier_achat__gte=debut_30_jours
        ).distinct().count()
        nb_clients_total = Client.objects.filter(
            commandes__lignes__produit__vendeur=vendeur_profile
        ).distinct().count()
        nb_nouveaux_clients = Client.objects.filter(
            commandes__lignes__produit__vendeur=vendeur_profile,
            date_inscription__gte=debut_30_jours
        ).distinct().count()
    else:
        nb_clients_actifs = Client.objects.filter(
            dernier_achat__gte=debut_30_jours
        ).count()
        nb_clients_total = Client.objects.count()
        nb_nouveaux_clients = Client.objects.filter(
            date_inscription__gte=debut_30_jours
        ).count()

    # Stock
    if vendeur_profile and not is_admin:
        produits_stock_faible = Produit.objects.filter(
            vendeur=vendeur_profile,
            quantite_stock__lte=F('seuil_alerte'), 
            actif=True
        ).count()
        produits_rupture = Produit.objects.filter(
            vendeur=vendeur_profile,
            quantite_stock=0, 
            actif=True
        ).count()
    else:
        produits_stock_faible = Produit.objects.filter(
            quantite_stock__lte=F('seuil_alerte'), 
            actif=True
        ).count()
        produits_rupture = Produit.objects.filter(
            quantite_stock=0, 
            actif=True
        ).count()

    # Commandes récentes
    if vendeur_profile and not is_admin:
        commandes_recentes = Commande.objects.filter(
            lignes__produit__vendeur=vendeur_profile
        ).exclude(statut='panier').order_by('-date_creation').distinct()[:5]
    else:
        commandes_recentes = Commande.objects.exclude(statut='panier').order_by('-date_creation')[:5]

    # Top produits
    top_produits = list(
        lignes_payees.filter(
            commande__date_paiement__gte=debut_mois
        ).values('produit__nom', 'produit__reference').annotate(
            total_vendu=Sum('quantite'),
            chiffre=Sum('prix_total')
        ).order_by('-chiffre')[:5]
    )

    top_clients = list(
        lignes_payees.filter(
            commande__date_paiement__gte=debut_mois
        ).values(
            'commande__client__id',
            'commande__client__nom_complet',
            'commande__client__telephone',
            'commande__client__telephone_secondaire'
        ).annotate(
            total_achete=Sum('prix_total')
        ).order_by('-total_achete')[:5]
    )

    # Prévisions de stock
    ventes_par_produit_30j = list(
        lignes_payees.filter(
            commande__date_paiement__gte=debut_30_jours,
            produit__actif=True
        ).values(
            'produit__id',
            'produit__nom',
            'produit__reference',
            'produit__quantite_stock',
            'produit__stock_reserve',
            'produit__seuil_alerte',
        ).annotate(
            quantite_vendue=Sum('quantite')
        )
    )

    stock_forecast = []
    for item in ventes_par_produit_30j:
        stock_disponible = max(0, (item['produit__quantite_stock'] or 0) - (item['produit__stock_reserve'] or 0))
        quantite_vendue = int(item['quantite_vendue'] or 0)
        if stock_disponible <= 0 or quantite_vendue <= 0:
            continue
        ventes_par_jour = quantite_vendue / 30.0
        jours_restants = int(stock_disponible / ventes_par_jour) if ventes_par_jour > 0 else None
        stock_forecast.append({
            'produit_id': item['produit__id'],
            'nom': item['produit__nom'],
            'reference': item['produit__reference'],
            'stock_disponible': stock_disponible,
            'quantite_vendue_30j': quantite_vendue,
            'ventes_par_jour': round(ventes_par_jour, 2),
            'jours_restants': jours_restants,
            'seuil_alerte': item['produit__seuil_alerte'],
        })

    stock_forecast = sorted(stock_forecast, key=lambda item: item['jours_restants'] if item['jours_restants'] is not None else 999)[:5]

    # Synthèse des payouts en attente
    if vendeur_profile and not is_admin:
        payouts_base = Payout.objects.filter(
            Q(vendeur=user) | Q(commande__lignes__produit__vendeur=vendeur_profile)
        ).distinct()
    else:
        payouts_base = Payout.objects.all()

    payouts_a_transferer = payouts_base.filter(
        statut__in=[Payout.Statut.A_TRANSFERER, Payout.Statut.INITIE]
    )
    total_payouts_attente = int(payouts_a_transferer.aggregate(total=Sum('montant_net'))['total'] or 0)
    prochain_payout = payouts_a_transferer.order_by('prochaine_tentative', 'date_initiation').first()
    prochain_payout_date = None
    if prochain_payout:
        prochain_payout_date = prochain_payout.prochaine_tentative or prochain_payout.date_initiation

    payouts_transfere_30j = payouts_base.filter(
        statut=Payout.Statut.TRANSFERE,
        date_confirmation__gte=debut_30_jours
    ).aggregate(total=Sum('montant_net'))['total'] or 0

    # Taux de conversion et valeur moyenne de commande
    if vendeur_profile and not is_admin:
        commandes_mois = Commande.objects.filter(
            lignes__produit__vendeur=vendeur_profile,
            date_creation__gte=debut_mois
        ).distinct()
    else:
        commandes_mois = Commande.objects.filter(date_creation__gte=debut_mois)

    commandes_payees_mois = commandes_mois.filter(statut=Commande.Statut.PAYEE)
    taux_conversion_mensuel = 0
    moyenne_commande_mensuelle = 0
    if commandes_mois.exists():
        taux_conversion_mensuel = int((commandes_payees_mois.count() / commandes_mois.count()) * 100)
    if commandes_payees_mois.exists():
        moyenne_commande_mensuelle = int(commandes_payees_mois.aggregate(avg=Avg('montant_total'))['avg'] or 0)

    # Produits en stock
    if vendeur_profile and not is_admin:
        produits_en_stock = Produit.objects.filter(
            vendeur=vendeur_profile,
            actif=True
        ).annotate(stock_available=F('quantite_stock') - F('stock_reserve')).filter(
            stock_available__gt=0
        ).order_by('-stock_available')[:8]
    else:
        produits_en_stock = Produit.objects.filter(
            actif=True
        ).annotate(stock_available=F('quantite_stock') - F('stock_reserve')).filter(
            stock_available__gt=0
        ).order_by('-stock_available')[:8]

    # Clients récents
    if vendeur_profile and not is_admin:
        clients_recents = Client.objects.filter(
            commandes__lignes__produit__vendeur=vendeur_profile
        ).order_by('-dernier_achat').distinct()[:6]
    else:
        clients_recents = Client.objects.order_by('-dernier_achat')[:6]

    # Alertes stock
    if vendeur_profile and not is_admin:
        alertes_stock = Produit.objects.filter(
            vendeur=vendeur_profile,
            quantite_stock__lte=F('seuil_alerte'), 
            actif=True
        ).order_by('quantite_stock')[:10]
    else:
        alertes_stock = Produit.objects.filter(
            quantite_stock__lte=F('seuil_alerte'), 
            actif=True
        ).order_by('quantite_stock')[:10]

    # Vendeurs récents (admin only)
    User = get_user_model()
    if is_admin:
        vendeurs_recents = User.objects.filter(
            (Q(vendor_profile__isnull=False) | Q(is_staff=True)),
            is_active=True, is_superuser=False
        ).order_by('-last_login')[:6]
        nb_vendeurs = User.objects.filter(
            Q(vendor_profile__isnull=False) | Q(is_staff=True),
            is_superuser=False
        ).distinct().count()
    else:
        vendeurs_recents = []
        nb_vendeurs = 0

    # Paniers
    if is_admin:
        paniers_actifs = Commande.objects.filter(statut=Commande.Statut.PANIER).count()
        paniers_abandonnes_24h = Commande.objects.filter(
            statut=Commande.Statut.PANIER,
            date_creation__lt=timezone.now() - timedelta(hours=24)
        ).count()
    else:
        paniers_actifs = 0
        paniers_abandonnes_24h = 0

    return Response({
        # Ventes
        'ventes_mois': int(ventes_mois),
        'ventes_semaine': int(ventes_semaine),
        'nb_commandes_mois': commandes_payees_mois.count(),

        # Clients
        'nb_clients_actifs': nb_clients_actifs,
        'nb_clients_total': nb_clients_total,
        'nb_vendeurs': nb_vendeurs,
        'nb_nouveaux_clients': nb_nouveaux_clients,

        # Stock
        'produits_stock_faible': produits_stock_faible,
        'produits_rupture': produits_rupture,

        # Commandes récentes
        'commandes_recentes': CommandeSerializer(commandes_recentes, many=True).data,

        # Top produits
        'top_produits': top_produits,

        # Ventilation
        'ventes_par_categorie': [
            {
                'categorie': item['produit__categorie__nom'] or 'Sans catégorie',
                'chiffre': int(item['chiffre'] or 0)
            }
            for item in ventes_par_categorie
        ],
        'ventes_par_region': [
            {
                'region': item['commande__region_livraison'] or 'Indéfini',
                'chiffre': int(item['chiffre'] or 0)
            }
            for item in ventes_par_region
        ],
        'paiements_par_operateur': [
            {
                'operateur': item['operateur'],
                'operateur_display': item['operateur_display'],
                'montant_total': int(item['montant_total'] or 0)
            }
            for item in paiements_par_operateur
        ],

        # Paniers & taux
        'paniers_actifs': paniers_actifs,
        'paniers_abandonnes_24h': paniers_abandonnes_24h,
        'taux_conversion_mensuel': taux_conversion_mensuel,
        'moyenne_commande_mensuelle': moyenne_commande_mensuelle,
        'top_clients': [
            {
                'client_id': item['commande__client__id'],
                'nom_complet': item['commande__client__nom_complet'] or 'Client',
                'telephone': item['commande__client__telephone'] or item['commande__client__telephone_secondaire'] or '',
                'total_achete': int(item['total_achete'] or 0),
            }
            for item in top_clients
        ],

        # Segmentation
        'segmentation_clients': [
            {
                'statut': item['statut'],
                'statut_display': item['statut_display'],
                'count': item['count']
            }
            for item in segmentation_clients
        ],

        # Produits en stock
        'produits_en_stock': ProduitListSerializer(produits_en_stock, many=True).data,
        'stock_forecast': stock_forecast,
        'payouts_summary': {
            'total_a_transferer': total_payouts_attente,
            'next_payout_date': prochain_payout_date.isoformat() if prochain_payout_date else None,
            'transfere_30j': int(payouts_transfere_30j or 0),
            'count_a_transferer': payouts_a_transferer.count(),
        },

        # Clients récents
        'clients_recents': ClientSerializer(clients_recents, many=True).data,

        # Vendeurs récents
        'vendeurs_recents': UserSerializer(vendeurs_recents, many=True).data,

        # Utilisateurs (admin only)
        'utilisateurs': UserSerializer(
            User.objects.filter(is_active=True).order_by('-last_login')[:12],
            many=True
        ).data if is_admin else [],

        # Alertes stock
        'alertes_stock': ProduitListSerializer(alertes_stock, many=True).data,
    })



@api_view(['POST'])
@permission_classes([IsAdminUser])
def block_user(request, user_id):
    """Bloquer un utilisateur via l'interface administrateur."""
    User = get_user_model()
    try:
        user = User.objects.get(pk=user_id)
    except User.DoesNotExist:
        return Response({'erreur': 'Utilisateur introuvable.'}, status=status.HTTP_404_NOT_FOUND)

    if user == request.user:
        return Response({'erreur': 'Vous ne pouvez pas bloquer votre propre compte.'}, status=status.HTTP_400_BAD_REQUEST)
    if user.is_superuser:
        return Response({'erreur': 'Le compte superutilisateur ne peut pas être bloqué ici.'}, status=status.HTTP_403_FORBIDDEN)

    user.is_active = False
    user.save(update_fields=['is_active'])

    return Response({'status': 'bloque', 'user_id': user_id})


@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def delete_user(request, user_id):
    """Supprimer un utilisateur depuis l'interface administrateur."""
    User = get_user_model()
    try:
        user = User.objects.get(pk=user_id)
    except User.DoesNotExist:
        return Response({'erreur': 'Utilisateur introuvable.'}, status=status.HTTP_404_NOT_FOUND)

    if user == request.user:
        return Response({'erreur': 'Vous ne pouvez pas supprimer votre propre compte.'}, status=status.HTTP_400_BAD_REQUEST)
    if user.is_superuser:
        return Response({'erreur': 'Le compte superutilisateur ne peut pas être supprimé ici.'}, status=status.HTTP_403_FORBIDDEN)

    try:
        # Détacher proprement le profil Client lié pour éviter des cascades complexes
        try:
            client = Client.objects.filter(user=user).first()
            if client:
                client.user = None
                client.save(update_fields=['user'])
        except Exception:
            logger.debug('Aucun profil Client à détacher ou erreur lors du détachement', exc_info=True)

        user.delete()
        return Response({'status': 'supprime', 'user_id': user_id})
    except Exception:
        logger.exception('Erreur lors de la suppression de l\'utilisateur %s', user_id)
        return Response({'erreur': "Une erreur est survenue lors de la suppression."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def me(request):
    """Profil de l'utilisateur connecté et rôle de l'espace."""
    user = request.user
    # Déterminer le rôle affiché côté client.
    # Seul `is_superuser` doit donner le rôle `admin` pour éviter que des comptes
    # marqués `is_staff` (techniques) accèdent à l'interface administrateur.
    if user.is_superuser:
        role = 'admin'
    elif get_vendor_profile(user) is not None:
        role = 'vendeur'
    else:
        role = 'client'

    profile = {
        'username': user.username,
        'email': getattr(user, 'email', ''),
        'role': role,
        'is_staff': user.is_staff,
        'is_superuser': user.is_superuser,
    }

    if role == 'client':
        try:
            client = Client.objects.get(user=user)
            profile['client'] = ClientSerializer(client).data
        except Client.DoesNotExist:
            profile['client'] = None
    elif role == 'vendeur':
        try:
            vendor = user.vendor_profile
            profile['vendor'] = {
                'id': str(vendor.id),
                'code_vendeur': vendor.code_vendeur,
                'nom_boutique': vendor.nom_boutique,
                'telephone': vendor.telephone,
                'mode_paiement_prefere': vendor.mode_paiement_prefere,
                'compte_mobile': vendor.compte_mobile,
                'iban': vendor.iban,
                'kyc_statut': vendor.kyc_statut,
            }
        except Exception:
            profile['vendor'] = None

    return Response(profile)


# ============================================================
# AUTHENTIFICATION (inscription + login)
# ============================================================

@api_view(['POST'])
@permission_classes([AllowAny])
def inscription(request):
    """Inscription d'un nouveau client"""
    from django.contrib.auth.models import User
    from rest_framework_simplejwt.tokens import RefreshToken

    nom = request.data.get('nom_complet', '').strip()
    telephone = request.data.get('telephone', '').strip()
    mot_de_passe = request.data.get('mot_de_passe', '')
    region = request.data.get('region', 'bamako')

    if not nom or not telephone or not mot_de_passe:
        return Response({'erreur': 'nom_complet, telephone et mot_de_passe sont requis'}, status=400)

    if Client.objects.filter(telephone=telephone).exists():
        return Response({'erreur': 'Ce numéro est déjà enregistré. Connectez-vous.'}, status=400)

    # Créer le compte Django
    username = telephone.replace('+', '').replace(' ', '')
    user = User.objects.create_user(
        username=username,
        password=mot_de_passe,
        first_name=nom.split()[0] if nom.split() else nom,
        last_name=' '.join(nom.split()[1:]) if len(nom.split()) > 1 else ''
    )

    # Créer le profil client
    client = Client.objects.create(
        user=user,
        nom_complet=nom,
        telephone=telephone,
        region=region,
        cultures_pratiquees=request.data.get('cultures_pratiquees', []),
        superficie_ha=request.data.get('superficie_ha'),
    )

    # Bonus d'inscription
    bonus_inscription = settings.AGROSHOP['FIDELITE'].get('BONUS_INSCRIPTION', 0)
    if bonus_inscription > 0:
        client.ajouter_points(bonus_inscription, raison='Bonus inscription')

    # Bonus parrainage
    code_parrain = request.data.get('code_parrain', '').strip().upper()
    if code_parrain:
        try:
            parrain = Client.objects.get(code_client=code_parrain)
            client.parraine_par = parrain
            client.save()
            parrain.ajouter_points(
                settings.AGROSHOP['FIDELITE'].get('BONUS_PARRAINAGE', 50),
                raison=f"Parrainage de {client.nom_complet}"
            )
            from agroshop.apps.notifications.service import envoyer_notification_parrainage
            envoyer_notification_parrainage(parrain, client)
        except Client.DoesNotExist:
            pass  # Code parrain invalide, on ignore

    # SMS et e-mail de bienvenue
    from agroshop.apps.notifications.service import envoyer_bienvenue, envoyer_onboarding_email
    envoyer_bienvenue(client)
    envoyer_onboarding_email(client)

    # Retourner l'access token et stocker le refresh token en cookie HttpOnly
    refresh = RefreshToken.for_user(user)
    access = str(refresh.access_token)

    response = Response({
        'access': access,
        'client': ClientSerializer(client).data,
    }, status=status.HTTP_201_CREATED)

    _set_refresh_cookie(response, str(refresh))
    return response


@api_view(['POST'])
@permission_classes([IsAdminUser])
def creer_vendeur(request):
    """Créer un compte vendeur depuis l'interface administrateur."""
    User = get_user_model()
    nom = request.data.get('nom_complet', '').strip()
    telephone = request.data.get('telephone', '').strip()
    mot_de_passe = request.data.get('mot_de_passe', '')
    email = request.data.get('email', '').strip()

    if not nom or not telephone or not mot_de_passe:
        return Response({'erreur': 'nom_complet, telephone et mot_de_passe sont requis'}, status=status.HTTP_400_BAD_REQUEST)

    username = telephone.replace('+', '').replace(' ', '')
    if User.objects.filter(username=username).exists():
        return Response({'erreur': 'Ce numéro est déjà utilisé.'}, status=status.HTTP_400_BAD_REQUEST)

    user = User.objects.create_user(
        username=username,
        password=mot_de_passe,
        email=email or '',
        first_name=nom.split()[0] if nom.split() else nom,
        last_name=' '.join(nom.split()[1:]) if len(nom.split()) > 1 else '',
        is_staff=False,
        is_active=True,
    )

    from agroshop.apps.clients.models import Vendeur
    Vendeur.objects.create(
        user=user,
        nom_boutique=nom,
        telephone=telephone,
        email=email,
    )

    return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


# -----------------------------
# AUTH: login / refresh / logout
# -----------------------------


def _set_refresh_cookie(response, token):
    # Pour le dev local avec frontend sur localhost:3000 et backend sur localhost:8000,
    # SameSite=None est nécessaire pour que le cookie soit envoyé sur les requêtes cross-site.
    # En mode DEBUG local, Secure doit rester désactivé pour que le cookie soit accepté
    # sur http://localhost. En production il doit être activé.
    secure = not getattr(settings, 'DEBUG', True)
    response.set_cookie(
        key='refresh_token', value=token, httponly=True,
        secure=secure, samesite='None', path='/api/auth/', max_age=14*24*3600
    )


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([LoginThrottle])
def login(request):
    username = request.data.get('username')
    password = request.data.get('password')
    user = authenticate(request, username=username, password=password)
    if user is None:
        return Response({'erreur': 'Identifiants invalides'}, status=401)

    refresh = RefreshToken.for_user(user)
    access = str(refresh.access_token)

    resp = Response({'access': access}, status=200)
    try:
        client = Client.objects.get(user=user)
        resp.data['client'] = ClientSerializer(client).data
    except Exception:
        resp.data['client'] = None

    _set_refresh_cookie(resp, str(refresh))
    return resp


@api_view(['POST'])
@permission_classes([AllowAny])
def token_refresh(request):
    token = request.COOKIES.get('refresh_token')
    if not token:
        return Response({'detail': 'Refresh token manquant'}, status=401)
    try:
        refresh = RefreshToken(token)
        access = str(refresh.access_token)

        # Rotation: émettre un nouveau refresh token
        User = get_user_model()
        user = User.objects.get(pk=refresh['user_id'])
        new_refresh = RefreshToken.for_user(user)

        resp = Response({'access': access}, status=200)
        _set_refresh_cookie(resp, str(new_refresh))
        return resp
    except TokenError:
        return Response({'detail': 'Refresh token invalide'}, status=401)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout(request):
    # Tenter de blacklister le refresh token si possible, puis supprimer le cookie
    token = request.COOKIES.get('refresh_token')
    if token:
        try:
            r = RefreshToken(token)
            try:
                r.blacklist()
            except Exception:
                pass
        except Exception:
            pass

    resp = Response({'detail': 'Déconnecté'}, status=200)
    resp.delete_cookie('refresh_token', path='/api/auth/')
    return resp
