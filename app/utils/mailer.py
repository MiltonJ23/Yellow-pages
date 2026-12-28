import smtplib
import ssl
from email.message import EmailMessage
from flask import current_app


class MailDeliveryError(Exception):
    """Levée lorsque l'envoi de l'e-mail OTP échoue."""


def send_otp_email(recipient_email: str, first_name: str, otp_code: str) -> None:
    """Envoie un code OTP à 6 chiffres à l'employé via SMTP."""
    cfg = current_app.config
    expiry_minutes = cfg.get("OTP_EXPIRY_MINUTES", 10)
    mail_server = cfg.get("MAIL_SERVER")
    mail_port = int(cfg.get("MAIL_PORT", 587))
    mail_username = cfg.get("MAIL_USERNAME")
    mail_password = cfg.get("MAIL_PASSWORD")
    sender = cfg.get("MAIL_DEFAULT_SENDER") or mail_username or "noreply@mupeci.local"
    use_tls = cfg.get("MAIL_USE_TLS", True)
    use_ssl = cfg.get("MAIL_USE_SSL", False)

    # Mode développement sans identifiants SMTP : affiche le code dans le terminal
    if not mail_username and cfg.get("DEBUG"):
        current_app.logger.warning(
            "[DEV MODE - SMTP non configuré] Code OTP pour %s : %s (expire dans %s min)",
            recipient_email,
            otp_code,
            expiry_minutes,
        )
        return

    msg = EmailMessage()
    msg["Subject"] = f"{otp_code} — Code de vérification (Annuaire MUPECI)"
    msg["From"] = sender
    msg["To"] = recipient_email

    text_body = (
        f"Bonjour {first_name},\n\n"
        f"Vous avez demandé à modifier votre fiche dans l'annuaire interne MUPECI.\n"
        f"Votre code de vérification est : {otp_code}\n\n"
        f"Ce code est valable pendant {expiry_minutes} minutes.\n"
        f"Si vous n'êtes pas à l'origine de cette demande, ignorez simplement cet e-mail.\n"
    )

    html_body = f"""\
    <!DOCTYPE html>
    <html lang="fr">
    <body style="font-family: Arial, sans-serif; color: #1f2937; line-height: 1.5; max-width: 520px; margin: 0 auto; padding: 20px;">
        <h2 style="color: #111827; margin-bottom: 12px;">Vérification de votre identité</h2>
        <p>Bonjour <strong>{first_name}</strong>,</p>
        <p>Utilisez le code ci-dessous pour autoriser la modification de votre profil dans l'annuaire MUPECI :</p>
        <div style="background: #f3f4f6; border-radius: 8px; padding: 16px; text-align: center; margin: 20px 0;">
            <span style="font-size: 28px; font-weight: bold; letter-spacing: 6px; color: #0e5a36;">{otp_code}</span>
        </div>
        <p style="font-size: 14px; color: #4b5563;">
            Ce code expirera dans <strong>{expiry_minutes} minutes</strong>.
            Si vous n'êtes pas à l'origine de cette demande, ignorez cet e-mail.
        </p>
    </body>
    </html>
    """

    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    try:
        context = ssl.create_default_context()
        if use_ssl:
            with smtplib.SMTP_SSL(mail_server, mail_port, timeout=15, context=context) as server:
                if mail_username and mail_password:
                    server.login(mail_username, mail_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(mail_server, mail_port, timeout=15) as server:
                if use_tls:
                    server.starttls(context=context)
                if mail_username and mail_password:
                    server.login(mail_username, mail_password)
                server.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        current_app.logger.error("Échec d'envoi SMTP vers %s : %s", recipient_email, exc)
        raise MailDeliveryError("Impossible d'envoyer l'e-mail de vérification.") from exc