"""Servei d'enviament de correus electrònics via SMTP (Gmail recomanat).

Variables d'entorn requerides:
- SMTP_HOST   (default: smtp.gmail.com)
- SMTP_PORT   (default: 587)
- SMTP_USER   (compte Gmail)
- SMTP_PASS   (app password de Gmail, 16 caràcters)
- SMTP_FROM   (nom remitent, default: "Playmon <{SMTP_USER}>")

Per Gmail: cal tenir 2FA activat al compte i generar app password a
https://myaccount.google.com/apppasswords
"""
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.utils import formataddr


def _smtp_config():
    return {
        "host": os.getenv("SMTP_HOST", "smtp.gmail.com"),
        "port": int(os.getenv("SMTP_PORT", "587")),
        "user": os.getenv("SMTP_USER", ""),
        "password": os.getenv("SMTP_PASS", ""),
        "from_addr": os.getenv("SMTP_FROM") or os.getenv("SMTP_USER", ""),
    }


def _send(to_addr: str, subject: str, html: str, text: str = ""):
    cfg = _smtp_config()
    if not cfg["user"] or not cfg["password"]:
        raise RuntimeError("SMTP_USER o SMTP_PASS no configurats")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = formataddr(("Playmon", cfg["from_addr"]))
    msg["To"] = to_addr

    if text:
        msg.attach(MIMEText(text, "plain", "utf-8"))
    msg.attach(MIMEText(html, "html", "utf-8"))

    with smtplib.SMTP(cfg["host"], cfg["port"], timeout=15) as server:
        server.starttls()
        server.login(cfg["user"], cfg["password"])
        server.sendmail(cfg["from_addr"], [to_addr], msg.as_string())


def send_password_reset(to_addr: str, reset_link: str, username: str = ""):
    """Envia email amb enllaç de recuperació de contrasenya."""
    subject = "Restablir contrasenya - Playmon"
    greeting = f"Hola {username}," if username else "Hola,"

    html = f"""\
<!doctype html>
<html lang="ca">
<body style="font-family:Arial,sans-serif;background:#0a0a0a;padding:32px;color:#fff;">
  <table cellpadding="0" cellspacing="0" border="0" align="center" width="560"
         style="background:#161616;border-radius:14px;padding:36px;border:1px solid #262626;">
    <tr><td>
      <h1 style="margin:0 0 8px;color:#ffb800;font-size:22px;">Restablir la teva contrasenya</h1>
      <p style="color:#cfcfcf;font-size:14px;line-height:1.55;margin:18px 0;">{greeting}</p>
      <p style="color:#cfcfcf;font-size:14px;line-height:1.55;">
        Hem rebut una sol·licitud per restablir la contrasenya del teu compte de Playmon.
        Fes clic al botó següent per crear-ne una de nova. Aquest enllaç expira en 30 minuts.
      </p>
      <p style="text-align:center;margin:28px 0;">
        <a href="{reset_link}"
           style="background:linear-gradient(135deg,#ffb800 0%,#cc8400 100%);
                  color:#000;text-decoration:none;font-weight:bold;
                  padding:14px 28px;border-radius:10px;display:inline-block;font-size:14px;">
          Restablir contrasenya
        </a>
      </p>
      <p style="color:#888;font-size:12px;line-height:1.5;">
        Si no has demanat restablir la contrasenya, pots ignorar aquest correu — el teu compte continua segur.
      </p>
      <p style="color:#666;font-size:11px;margin-top:24px;word-break:break-all;">
        Enllaç directe: {reset_link}
      </p>
    </td></tr>
  </table>
</body></html>"""

    text = (
        f"{greeting}\n\n"
        "Hem rebut una sol·licitud per restablir la contrasenya del teu compte de Playmon.\n"
        f"Fes clic a aquest enllaç per crear-ne una de nova (expira en 30 minuts):\n\n"
        f"{reset_link}\n\n"
        "Si no has demanat restablir la contrasenya, ignora aquest correu."
    )

    _send(to_addr, subject, html, text)
