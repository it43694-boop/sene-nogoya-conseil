"""
Gestion personnalisée des exceptions DRF avec messages en français.
"""
from rest_framework.views import exception_handler as drf_exception_handler
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import (
    PermissionDenied,
    NotAuthenticated,
    ValidationError,
    NotFound,
    MethodNotAllowed,
    Throttled,
)


def custom_exception_handler(exc, context):
    """
    Gestionnaire d'exception personnalisé qui retourne des messages en français.
    """
    # Appeller le handler par défaut de DRF
    response = drf_exception_handler(exc, context)

    if response is None:
        return None

    # Messages personnalisés en français
    message_map = {
        PermissionDenied: "Vous n'avez pas la permission d'accéder à cette ressource.",
        NotAuthenticated: "Vous devez être connecté pour accéder à cette ressource.",
        ValidationError: "Les données envoyées sont invalides.",
        NotFound: "La ressource demandée n'existe pas.",
        MethodNotAllowed: "Cette méthode HTTP n'est pas autorisée.",
        Throttled: "Trop de requêtes. Veuillez attendre quelques instants.",
    }

    # Déterminer le type d'exception et le message associé
    exc_type = type(exc)
    user_message = message_map.get(exc_type)

    if user_message:
        # Personnaliser la réponse
        if isinstance(response.data, dict):
            response.data = {
                "erreur": user_message,
                "detail": response.data.get("detail", ""),
                "code": exc_type.__name__,
            }
        else:
            response.data = {
                "erreur": user_message,
                "detail": str(response.data),
                "code": exc_type.__name__,
            }

    return response
