from django.db.models.signals import post_delete, pre_save
from django.db.models import FileField
from django.dispatch import receiver
from django.apps import apps
import logging

logger = logging.getLogger(__name__)


def _is_file_field(field):
    return isinstance(field, FileField)


def _delete_file(field, instance):
    try:
        f = getattr(instance, field.name)
        if not f:
            return
        # f may be FieldFile
        if hasattr(f, 'delete'):
            f.delete(save=False)
    except Exception:
        logger.exception('Erreur en supprimant le fichier pour %s.%s', instance.__class__.__name__, field.name)


def register_cleanup_signals():
    """Inscrit des handlers pour supprimer les fichiers FileField/ImageField
    lors d'une suppression d'instance ou d'un remplacement de fichier.
    """
    try:
        for model in apps.get_models():
            file_fields = [f for f in model._meta.get_fields() if _is_file_field(f)]
            if not file_fields:
                continue

            # post_delete: supprimer les fichiers associés
            def make_post_delete(fields):
                def _handler(sender, instance, **kwargs):
                    for field in fields:
                        _delete_file(field, instance)
                return _handler

            # pre_save: si le fichier est remplacé, supprimer l'ancien
            def make_pre_save(fields):
                def _handler(sender, instance, **kwargs):
                    if not instance.pk:
                        return
                    try:
                        old = sender.objects.get(pk=instance.pk)
                    except sender.DoesNotExist:
                        return
                    for field in fields:
                        try:
                            old_file = getattr(old, field.name)
                            new_file = getattr(instance, field.name)
                            old_name = getattr(old_file, 'name', None)
                            new_name = getattr(new_file, 'name', None)
                            if old_name and old_name != new_name:
                                _delete_file(field, old)
                        except Exception:
                            logger.exception('Erreur lors du pre_save cleanup %s.%s', sender.__name__, field.name)
                return _handler

            post_delete.connect(make_post_delete(file_fields), sender=model, weak=False)
            pre_save.connect(make_pre_save(file_fields), sender=model, weak=False)
    except Exception:
        logger.exception('Impossible d\'inscrire les signals de cleanup')
