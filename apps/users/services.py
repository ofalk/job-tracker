from django.core import signing
from django.urls import reverse
from django.conf import settings
from django.core.mail import EmailMultiAlternatives

class EmailVerificationService:
    @staticmethod
    def generate_token(user_id: int) -> str:
        return signing.dumps(user_id, salt=settings.SECRET_KEY)

    @staticmethod
    def verify_token(token: str, max_age: int = 86400) -> int | None:
        try:
            return int(signing.loads(token, salt=settings.SECRET_KEY, max_age=max_age))
        except (signing.BadSignature, signing.SignatureExpired):
            return None

    @staticmethod
    def send_verification_email(user, request):
        token = EmailVerificationService.generate_token(user.id)
        verify_url = request.build_absolute_uri(
            reverse('users:verify_email', args=[token])
        )
        
        subject = "Verify your email address"
        text_content = f"Please click the following link to verify your email:\n{verify_url}"
        html_content = f"""
        <html>
        <body>
            <p>Please click the following link to verify your email:</p>
            <p><a href="{verify_url}">{verify_url}</a></p>
        </body>
        </html>
        """
        
        msg = EmailMultiAlternatives(
            subject,
            text_content,
            settings.DEFAULT_FROM_EMAIL,
            [user.email]
        )
        msg.attach_alternative(html_content, "text/html")
        msg.send(fail_silently=False)
