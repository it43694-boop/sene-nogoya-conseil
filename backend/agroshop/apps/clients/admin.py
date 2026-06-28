from django.contrib import admin
from .models import Vendeur


@admin.register(Vendeur)
class VendeurAdmin(admin.ModelAdmin):
    list_display = (
        'code_vendeur', 'nom_boutique', 'telephone', 'compte_mobile', 'iban', 'mode_paiement_prefere', 'kyc_statut', 'actif'
    )
    list_filter = ('actif', 'mode_paiement_prefere', 'kyc_statut')
    search_fields = ('code_vendeur', 'nom_boutique', 'telephone', 'compte_mobile', 'iban', 'email')
    fieldsets = (
        ('Informations générales', {
            'fields': (
                'code_vendeur', 'nom_boutique', 'telephone', 'telephone_secondaire', 'email',
                'region', 'ville', 'adresse_complete',
            )
        }),
        ('Paiement', {
            'fields': (
                'mode_paiement_prefere', 'compte_mobile', 'iban',
            )
        }),
        ('Statut & KYC', {
            'fields': (
                'actif', 'kyc_statut', 'kyc_date', 'kyc_notes',
            )
        }),
    )
