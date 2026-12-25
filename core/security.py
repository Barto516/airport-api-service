from django.http import HttpRequest


def get_login_email(
    request: HttpRequest | None, credentials: dict | None = None
) -> str | None:
    """Return the e-mail that failed login attempts are counted for.

    Forms send it as "username" and the API as "email". Letter case is
    ignored, so changing it does not give additional attempts.
    """
    credentials = credentials or {}
    email = credentials.get("username") or credentials.get("email")
    if not email and request is not None:
        email = request.POST.get("username")

    return email.strip().lower() if email else None
