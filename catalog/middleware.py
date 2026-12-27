from django.conf import settings
from django.utils import translation


class DefaultLanguageMiddleware:
    """Aktiviert die Standardsprache aus TOMB_LANGUAGE.

    Im Unterschied zu Djangos LocaleMiddleware wird der Accept-Language-Header
    des Browsers ignoriert, damit die in der Installation gewaehlte
    Standardsprache verbindlich gilt. Eine manuell ueber den Sprachumschalter
    gesetzte Sprache (Cookie von set_language) hat weiterhin Vorrang.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        cookie_name = getattr(settings, 'LANGUAGE_COOKIE_NAME', 'django_language')
        lang = request.COOKIES.get(cookie_name)
        valid = {code for code, _ in settings.LANGUAGES}
        if lang not in valid:
            lang = settings.LANGUAGE_CODE
        translation.activate(lang)
        request.LANGUAGE_CODE = translation.get_language()
        response = self.get_response(request)
        translation.deactivate()
        return response
