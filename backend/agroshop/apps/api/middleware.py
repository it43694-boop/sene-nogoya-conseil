class VendorUserNormalizationMiddleware:
    """Middleware that ensures users linked to a Vendeur profile are not
    treated as staff/admin at runtime even if the DB flag `is_staff` is set.

    This operates in-memory on the `request.user` object and helps prevent
    accidental admin access for vendor accounts without modifying the DB.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            user = getattr(request, 'user', None)
            if user and getattr(user, 'is_authenticated', False):
                try:
                    # If the user has a vendor_profile, ensure is_staff is False
                    if getattr(user, 'vendor_profile', None) is not None and getattr(user, 'is_staff', False):
                        user.is_staff = False
                except Exception:
                    # Defensive: don't break the request on odd user objects
                    pass
        except Exception:
            pass

        return self.get_response(request)
