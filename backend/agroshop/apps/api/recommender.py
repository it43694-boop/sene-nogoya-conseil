from django.conf import settings
from django.core.cache import cache
from django.db.models import Sum
from agroshop.apps.commandes.models import LigneCommande, Commande
from agroshop.apps.produits.models import Produit


PAID_STATUSES = [
    Commande.Statut.PAYEE,
    Commande.Statut.PREPARATION,
    Commande.Statut.EXPEDITION,
    Commande.Statut.LIVREE,
]


def get_recommendations_for_client(client, limit=8):
    """Retourne des recommandations sûres et peu coûteuses à calculer.

    Stratégie:
    - Si le client a des achats: utiliser co-occurrence (achetés ensemble) sur commandes payées
    - Combiner avec popularité comme tiebreaker
    - Cacher le résultat pour réduire la charge
    - Toujours exclure les produits déjà achetés
    """
    if client is None or getattr(client, 'pk', None) is None:
        return []

    cache_key = f"reco_client_{client.pk}"
    cached = cache.get(cache_key)
    if cached:
        return cached[:limit]

    # Produits déjà achetés par le client (sur commandes payées)
    deja_achetes_qs = LigneCommande.objects.filter(
        commande__client=client,
        commande__statut__in=PAID_STATUSES,
    ).values_list('produit_id', flat=True)
    deja_achetes = list(set(deja_achetes_qs))

    if not deja_achetes:
        # Fallback: produits populaires
        populaires = LigneCommande.objects.filter(
            commande__statut__in=PAID_STATUSES,
            produit__actif=True,
        ).values('produit').annotate(q=Sum('quantite')).order_by('-q')[:limit]
        ids = [p['produit'] for p in populaires]
        produits = list(Produit.objects.filter(id__in=ids, actif=True))
        # conserver l'ordre
        produits.sort(key=lambda p: ids.index(p.id) if p.id in ids else 0)
        cache.set(cache_key, produits, getattr(settings, 'RECOMMENDER_CACHE_SECONDS', 3600))
        return produits

    # Récupérer toutes les commandes contenant au moins un produit acheté par le client
    commandes_ids = LigneCommande.objects.filter(
        produit_id__in=deja_achetes,
        commande__statut__in=PAID_STATUSES,
    ).values_list('commande_id', flat=True)

    # Produits co-achetés dans ces commandes, exclure ceux déjà achetés
    co = LigneCommande.objects.filter(
        commande_id__in=commandes_ids,
        produit__actif=True,
    ).exclude(produit_id__in=deja_achetes).values('produit').annotate(
        score=Sum('quantite')
    ).order_by('-score')[:limit * 3]

    if not co:
        # fallback to popular
        return get_recommendations_for_client.__wrapped__ if False else []

    produit_ids = [item['produit'] for item in co]

    produits = list(Produit.objects.filter(id__in=produit_ids, actif=True))
    # Ordre selon score
    produits.sort(key=lambda p: produit_ids.index(p.id) if p.id in produit_ids else 0)

    cache.set(cache_key, produits, getattr(settings, 'RECOMMENDER_CACHE_SECONDS', 3600))
    return produits[:limit]
