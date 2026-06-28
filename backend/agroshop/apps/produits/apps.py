from django.apps import AppConfig


def create_default_categories(apps, **kwargs):
    Categorie = apps.get_model('produits', 'Categorie')
    defaults = [
        {
            'type': 'semences',
            'nom': 'Semences',
            'description': 'Semences agricoles certifiées',
            'icone': '🌱',
            'ordre': 0,
            'actif': True,
        },
        {
            'type': 'engrais',
            'nom': 'Engrais',
            'description': 'Engrais et fertilisants pour toutes cultures',
            'icone': '🧪',
            'ordre': 1,
            'actif': True,
        },
        {
            'type': 'materiel',
            'nom': 'Matériel',
            'description': 'Outils et mécanisation agricole',
            'icone': '🔧',
            'ordre': 2,
            'actif': True,
        },
        {
            'type': 'phyto',
            'nom': 'Phytosanitaires',
            'description': 'Produits phytosanitaires pour protection des cultures',
            'icone': '🌿',
            'ordre': 3,
            'actif': True,
        },
        {
            'type': 'irrigation',
            'nom': 'Irrigation',
            'description': 'Pompes, tuyaux et solutions d\'irrigation',
            'icone': '💧',
            'ordre': 4,
            'actif': True,
        },
    ]

    for item in defaults:
        Categorie.objects.get_or_create(
            type=item['type'],
            defaults={
                'nom': item['nom'],
                'description': item['description'],
                'icone': item['icone'],
                'ordre': item['ordre'],
                'actif': item['actif'],
            }
        )


def create_default_products(apps, **kwargs):
    Produit = apps.get_model('produits', 'Produit')
    Categorie = apps.get_model('produits', 'Categorie')

    products = [
        {
            'reference': 'SEM-MIL-001',
            'nom': 'Mil Souna III',
            'categorie_type': 'semences',
            'description': 'Variété améliorée, cycle 90j, adapté au Sahel.',
            'description_courte': 'Variété améliorée, cycle 90j, adapté Sahel',
            'variete': 'Souna III',
            'saison': 'toute_saison',
            'cultures_cibles': 'mil, sorgho, maïs',
            'prix_unitaire': 12500,
            'unite': 'sac_10kg',
            'quantite_stock': 120,
            'seuil_alerte': 10,
            'actif': True,
            'en_vedette': True,
            'nouveau': False,
            'stock_limite': False,
        },
        {
            'reference': 'SEM-SOR-002',
            'nom': 'Sorgho CE145',
            'categorie_type': 'semences',
            'description': 'Tolérant sécheresse, haut rendement.',
            'description_courte': 'Tolérant sécheresse, haut rendement',
            'variete': 'CE145',
            'saison': 'toute_saison',
            'cultures_cibles': 'sorgho, mil',
            'prix_unitaire': 9800,
            'unite': 'sac_5kg',
            'quantite_stock': 80,
            'seuil_alerte': 8,
            'actif': True,
            'en_vedette': False,
            'nouveau': False,
            'stock_limite': False,
        },
        {
            'reference': 'ENG-DAP-003',
            'nom': 'DAP 18-46-0',
            'categorie_type': 'engrais',
            'description': 'Engrais starter céréales & coton.',
            'description_courte': 'Engrais starter céréales & coton',
            'composition': '18-46-0',
            'prix_unitaire': 34000,
            'unite': 'sac_50kg',
            'quantite_stock': 60,
            'seuil_alerte': 12,
            'actif': True,
            'en_vedette': False,
            'nouveau': False,
            'stock_limite': True,
        },
        {
            'reference': 'ENG-URE-004',
            'nom': 'Urée 46%',
            'categorie_type': 'engrais',
            'description': 'Azote pur, toutes cultures, Office du Niger.',
            'description_courte': 'Azote pur, toutes cultures',
            'composition': '46% N',
            'prix_unitaire': 28500,
            'unite': 'sac_50kg',
            'quantite_stock': 90,
            'seuil_alerte': 15,
            'actif': True,
            'en_vedette': False,
            'nouveau': False,
            'stock_limite': False,
        },
        {
            'reference': 'SEM-NIE-005',
            'nom': 'Niébé KVX 396',
            'categorie_type': 'semences',
            'description': 'Légumineuse fixatrice d\'azote, 60 jours.',
            'description_courte': 'Légumineuse fixatrice d\'azote, 60 jours',
            'variete': 'KVX 396',
            'saison': 'toute_saison',
            'cultures_cibles': 'niébé',
            'prix_unitaire': 7200,
            'unite': 'sac_5kg',
            'quantite_stock': 70,
            'seuil_alerte': 10,
            'actif': True,
            'en_vedette': False,
            'nouveau': True,
            'stock_limite': False,
        },
        {
            'reference': 'MAT-PUL-006',
            'nom': 'Pulvérisateur 16L',
            'categorie_type': 'materiel',
            'description': 'Sangle confort, joints anti-fuite.',
            'description_courte': 'Sangle confort, joints anti-fuite',
            'prix_unitaire': 42000,
            'unite': 'unite',
            'quantite_stock': 40,
            'seuil_alerte': 6,
            'actif': True,
            'en_vedette': False,
            'nouveau': False,
            'stock_limite': False,
        },
        {
            'reference': 'PHY-GLY-007',
            'nom': 'Glyphosate 5L',
            'categorie_type': 'phyto',
            'description': 'Herbicide total pré-culturel.',
            'description_courte': 'Herbicide total pré-culturel',
            'prix_unitaire': 22000,
            'unite': 'bidon_5l',
            'quantite_stock': 50,
            'seuil_alerte': 10,
            'actif': True,
            'en_vedette': False,
            'nouveau': False,
            'stock_limite': False,
        },
        {
            'reference': 'SEM-TOM-008',
            'nom': 'Tomate Roma F1',
            'categorie_type': 'semences',
            'description': 'Contre-saison irriguée, très productive.',
            'description_courte': 'Contre-saison irriguée, très productive',
            'variete': 'Roma F1',
            'saison': 'contre_saison',
            'cultures_cibles': 'tomate',
            'prix_unitaire': 5500,
            'unite': 'sachet',
            'quantite_stock': 100,
            'seuil_alerte': 12,
            'actif': True,
            'en_vedette': False,
            'nouveau': True,
            'stock_limite': False,
        },
        {
            'reference': 'IRR-POM-009',
            'nom': 'Pompe immergée',
            'categorie_type': 'irrigation',
            'description': '4 pouces, 1.5kW, Office du Niger.',
            'description_courte': '4 pouces, 1.5kW, Office du Niger',
            'prix_unitaire': 185000,
            'unite': 'unite',
            'quantite_stock': 20,
            'seuil_alerte': 3,
            'actif': True,
            'en_vedette': False,
            'nouveau': False,
            'stock_limite': False,
        },
    ]

    for item in products:
        categorie = Categorie.objects.filter(type=item['categorie_type']).first()
        if not categorie:
            continue

        defaults = {
            'nom': item['nom'],
            'categorie': categorie,
            'description': item['description'],
            'description_courte': item['description_courte'],
            'variete': item.get('variete', ''),
            'saison': item.get('saison', 'toute_saison'),
            'cultures_cibles': item.get('cultures_cibles', ''),
            'composition': item.get('composition', ''),
            'prix_unitaire': item['prix_unitaire'],
            'unite': item['unite'],
            'quantite_stock': item['quantite_stock'],
            'seuil_alerte': item['seuil_alerte'],
            'actif': item['actif'],
            'en_vedette': item['en_vedette'],
            'nouveau': item['nouveau'],
            'stock_limite': item['stock_limite'],
        }
        produit, created = Produit.objects.get_or_create(reference=item['reference'], defaults=defaults)
        if not created:
            # Garder les mêmes images et ne mettre à jour que les champs essentiels
            Produit.objects.filter(pk=produit.pk).update(**defaults)


class ProduitsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'agroshop.apps.produits'

    def ready(self):
        try:
            from django.db.utils import OperationalError, ProgrammingError
            from django.apps import apps as django_apps

            create_default_categories(django_apps)
            create_default_products(django_apps)
            # Enregistrer le cleanup global des fichiers médias (ImageField/FileField)
            try:
                from agroshop.apps.media_cleanup import register_cleanup_signals
                register_cleanup_signals()
            except Exception:
                # Ne pas empêcher le démarrage si l'enregistrement échoue
                pass
        except (OperationalError, ProgrammingError):
            # Database is not ready yet (migrations not applied), ignore.
            pass
