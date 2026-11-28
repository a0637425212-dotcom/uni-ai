"""Transactional email.

Phase 1 ships a development mailer that keeps messages in memory (and prints the
link to the console in development) so verification and reset flows are testable
end to end. Production must plug in a real provider. Sending is refused in
production until one is configured, rather than silently dropping mail.
"""

import logging
from dataclasses import dataclass, field

from app.config import get_settings

log = logging.getLogger("uni.mail")


@dataclass
class Outbox:
    messages: list[dict[str, str]] = field(default_factory=list)

    def last_to(self, email: str) -> dict[str, str] | None:
        return next((m for m in reversed(self.messages) if m["to"] == email), None)


outbox = Outbox()


async def send_email(to: str, subject: str, body: str) -> None:
    settings = get_settings()
    if settings.env == "production":
        raise RuntimeError("No email provider configured. Set one up before enabling production signups.")
    outbox.messages.append({"to": to, "subject": subject, "body": body})
    if settings.env == "development":
        log.warning("[dev mail] to=%s subject=%s\n%s", to, subject, body)
