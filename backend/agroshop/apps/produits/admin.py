from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from .models import Categorie, Produit, MouvementStock, ProduitAvis, Offre

DEFAULT_ADMIN_PLACEHOLDER = (
    "data:image/svg+xml;charset=UTF-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='420' height='280' viewBox='0 0 420 280'%3E"
    "%3Crect width='420' height='280' fill='%23edf7ee'/%3E"
    "%3Ctext x='210' y='140' text-anchor='middle' dominant-baseline='middle' fill='%235b8a5f' font-family='system-ui, sans-serif' font-size='24'%3EImage%20indisponible%3C/text%3E%3C/svg%3E"
)


@admin.register(Categorie)
class CategorieAdmin(admin.ModelAdmin):
    list_display = ('nom', 'type', 'ordre', 'actif')
    list_filter = ('type', 'actif')
    search_fields = ('nom', 'type')


@admin.register(Produit)
class ProduitAdmin(admin.ModelAdmin):
    list_display = ('reference', 'nom', 'categorie', 'vendeur', 'prix_unitaire', 'quantite_stock', 'actif')
    list_filter = ('categorie', 'vendeur', 'actif', 'en_vedette', 'nouveau', 'stock_limite', 'saison')
    search_fields = ('reference', 'nom', 'variete', 'description', 'description_courte')
    readonly_fields = ('image_preview',)
    fieldsets = (
        ('Général', {
            'fields': (
                'reference', 'nom', 'slug', 'categorie', 'vendeur', 'description_courte', 'description',
                'variete', 'saison', 'cultures_cibles', 'composition', 'prix_unitaire', 'unite',
                'quantite_stock', 'seuil_alerte', 'stock_reserve', 'actif', 'en_vedette',
                'nouveau', 'stock_limite',
            )
        }),
        ('Images', {
            'fields': ('photo_principale', 'photo_2', 'photo_3', 'image_preview')
        }),
    )

    def image_preview(self, obj):
        url = None
        if obj.photo_principale and hasattr(obj.photo_principale, 'url'):
            try:
                url = obj.photo_principale.url
            except Exception:
                url = None
        if not url:
            url = DEFAULT_ADMIN_PLACEHOLDER
        return format_html('<img src="{}" style="max-width:320px; max-height:160px; object-fit:cover;"/>', url)
    image_preview.short_description = 'Aperçu image'


@admin.register(ProduitAvis)
class ProduitAvisAdmin(admin.ModelAdmin):
    list_display = ('produit', 'auteur_nom', 'note', 'est_publie', 'date_creation')
    list_filter = ('est_publie', 'date_creation')
    search_fields = ('produit__nom', 'auteur_nom', 'commentaire')


@admin.register(MouvementStock)
class MouvementStockAdmin(admin.ModelAdmin):
    list_display = ('produit', 'type', 'quantite', 'stock_avant', 'stock_apres', 'date')
    list_filter = ('type',)
    search_fields = ('produit__nom', 'produit__reference')


@admin.register(Offre)
class OffreAdmin(admin.ModelAdmin):
    list_display = ('produit', 'reduction_pourcentage', 'reduction_montant', 'date_debut', 'date_fin', 'est_active', 'actif')
    list_filter = ('actif', 'date_debut', 'date_fin')
    search_fields = ('produit__nom', 'produit__reference', 'titre', 'description')
    readonly_fields = ('prix_avec_reduction', 'est_active', 'date_creation', 'date_modification')
    fieldsets = (
        ('Produit et réduction', {
            'fields': ('produit', 'titre', 'description', 'reduction_pourcentage', 'reduction_montant', 'prix_avec_reduction')
        }),
        ('Dates', {
            'fields': ('date_debut', 'date_fin')
        }),
        ('Statut', {
            'fields': ('actif', 'est_active')
        }),
        ('Métadonnées', {
            'fields': ('date_creation', 'date_modification', 'cree_par'),
            'classes': ('collapse',)
        }),
    )

    def prix_avec_reduction(self, obj):
        original = float(obj.produit.prix_unitaire)
        reduit = obj.prix_avec_reduction()
        return format_html(
            '<span style="text-decoration: line-through; color: #999;">{} FCFA</span> → <span style="color: green; font-weight: bold;">{} FCFA</span>',
            int(original),
            int(reduit)
        )
    prix_avec_reduction.short_description = 'Prix réduit'

    def est_active(self, obj):
        is_active = obj.est_active
        color = 'green' if is_active else 'red'
        text = 'Offre active' if is_active else 'Offre inactive'
        return format_html(f'<span style="color: {color}; font-weight: bold;">{text}</span>')
    est_active.short_description = 'Statut'
