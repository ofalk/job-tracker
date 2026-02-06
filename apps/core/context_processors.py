from django.conf import settings

def mailpit_config(request):
    """
    Context processor to add Mailpit configuration to the template context.
    """
    is_mailpit = getattr(settings, 'EMAIL_HOST', '') == 'mailpit'
    return {
        'USE_MAILPIT': is_mailpit,
        'MAILPIT_URL': 'http://localhost:8025'
    }
