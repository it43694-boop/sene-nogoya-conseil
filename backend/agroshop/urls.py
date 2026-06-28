"""
AGROSHOP MALI — URLs complètes de l'API
Tous les endpoints documentés
"""
from django.contrib import admin
from django.urls import path, include, re_path
from django.views.generic import TemplateView
from rest_framework.routers import DefaultRouter
from agroshop.apps.api.views import (
  ProduitViewSet, OffreViewSet, CategorieViewSet,
  ClientViewSet, AdresseViewSet,
  CommandeViewSet,
  initier_paiement, webhook_orange, webhook_wave, verifier_paiement,
  liste_payouts, transferer_payout,
  dashboard_stats, metrics, me, inscription, creer_vendeur, login, token_refresh, logout,
  sitemap, product_seo_page,
  block_user, delete_user, support_contact,
)

# Router DRF — génère automatiquement toutes les URLs CRUD
router = DefaultRouter()
router.register(r'produits', ProduitViewSet, basename='produit')
router.register(r'offres', OffreViewSet, basename='offre')
router.register(r'categories', CategorieViewSet, basename='categorie')
router.register(r'clients', ClientViewSet, basename='client')
router.register(r'commandes', CommandeViewSet, basename='commande')

# URLs imbriquées pour les adresses des clients
try:
  from rest_framework_nested import routers as nested_routers
  clients_router = nested_routers.NestedDefaultRouter(router, r'clients', lookup='client')
  clients_router.register(r'adresses', AdresseViewSet, basename='client-adresses')
except Exception:
  # rest_framework_nested absent in lightweight test environments; onces
  # unavailable we skip nested router registration (endpoints restent
  # accessibles via the top-level router if necessary).
  clients_router = None

urlpatterns = []

# Admin Django
urlpatterns.append(path('admin/', admin.site.urls))

# Construire les routes de l'API dynamiquement pour éviter d'insérer des None
api_patterns = [
  # Authentification JWT
  path('auth/login/', login, name='token_obtain_pair'),
  path('auth/refresh/', token_refresh, name='token_refresh'),
  path('auth/logout/', logout, name='token_logout'),
  path('auth/me/', me, name='auth_me'),
  path('auth/inscription/', inscription, name='inscription'),
  path('auth/creer-vendeur/', creer_vendeur, name='creer_vendeur'),

  # CRUD automatique via le router
  path('', include(router.urls)),
]

if clients_router is not None:
  api_patterns.append(path('', include(clients_router.urls)))

api_patterns.extend([
  # Paiements
  path('paiements/initier/', initier_paiement, name='initier_paiement'),
  path('paiements/verifier/<uuid:paiement_id>/', verifier_paiement, name='verifier_paiement'),
  path('paiements/payouts/', liste_payouts, name='liste_payouts'),
  path('paiements/payouts/<int:payout_id>/transferer/', transferer_payout, name='transferer_payout'),

  # Webhooks opérateurs (URLs publiques — pas d'auth JWT)
  path('paiements/orange/webhook/', webhook_orange, name='webhook_orange'),
  path('paiements/wave/webhook/', webhook_wave, name='webhook_wave'),

  # Support
  path('support/contact/', support_contact, name='support_contact'),

  # Dashboard vendeur
  path('dashboard/stats/', dashboard_stats, name='dashboard_stats'),
  path('metrics/', metrics, name='metrics'),
  path('dashboard/users/<int:user_id>/block/', block_user, name='dashboard_block_user'),
  path('dashboard/users/<int:user_id>/', delete_user, name='dashboard_delete_user'),
])

urlpatterns.append(path('api/', include(api_patterns)))
urlpatterns.append(path('sitemap.xml', sitemap, name='sitemap'))
urlpatterns.append(path('seo/produits/<slug:slug>/', product_seo_page, name='product_seo'))
urlpatterns.append(re_path(r'^(?!api/|admin/).*$', TemplateView.as_view(template_name='index.html'), name='react_app'))

"""
RÉFÉRENCE COMPLÈTE DES ENDPOINTS GÉNÉRÉS :

AUTH :
  POST   /api/auth/login/                     Obtenir tokens JWT
  POST   /api/auth/refresh/                   Rafraîchir le token
  POST   /api/auth/inscription/               Créer un compte client

CATALOGUE :
  GET    /api/categories/                     Liste des catégories
  GET    /api/produits/                       Catalogue (avec ?search=, ?categorie=, ?saison=)
  GET    /api/produits/{id}/                  Fiche produit détaillée
  GET    /api/produits/vedette/               Produits en vedette
  GET    /api/produits/stock_faible/          Produits sous seuil (admin)
  POST   /api/produits/{id}/ajuster_stock/    Ajuster le stock (admin)
  GET    /api/produits/{id}/historique_stock/ Historique mouvements (admin)

CLIENTS :
  GET    /api/clients/                        Liste clients (admin)
  POST   /api/clients/                        Créer un client
  GET    /api/clients/{id}/                   Fiche client
  PATCH  /api/clients/{id}/                   Modifier le profil
  GET    /api/clients/{id}/historique_commandes/ Commandes du client
  GET    /api/clients/{id}/historique_fidelite/  Points fidélité
  GET    /api/clients/{id}/resume/            Résumé CRM complet
  GET    /api/clients/{id}/adresses/          Adresses de livraison
  POST   /api/clients/{id}/adresses/          Ajouter une adresse

COMMANDES :
  GET    /api/commandes/                      Liste commandes (admin)
  POST   /api/commandes/                      Créer une commande (depuis le panier)
  GET    /api/commandes/{id}/                 Détail commande
  POST   /api/commandes/{id}/changer_statut/ Changer le statut (admin)
  GET    /api/commandes/par_statut/           Comptage par statut

PAIEMENTS :
  POST   /api/paiements/initier/              Initier un paiement Mobile Money
  GET    /api/paiements/verifier/{id}/        Vérifier le statut
  POST   /api/paiements/orange/webhook/       Webhook Orange Money (opérateur)
  POST   /api/paiements/wave/webhook/         Webhook Wave (opérateur)

DASHBOARD :
  GET    /api/dashboard/stats/                Toutes les stats vendeur
"""
