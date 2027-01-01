"""Send an approved message by e-mail, if the buyer has configured an account."""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage


def configured() -> bool:
    return bool(os.environ.get("PLOT_SCOUT_SMTP_HOST"))


def send(recipient: str, subject: str, body: str) -> None:
    user = os.environ["PLOT_SCOUT_SMTP_USER"]
    message = EmailMessage()
    message["From"] = user
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP_SSL(os.environ["PLOT_SCOUT_SMTP_HOST"]) as server:
        server.login(user, os.environ["PLOT_SCOUT_SMTP_PASSWORD"])
        server.send_message(message)
