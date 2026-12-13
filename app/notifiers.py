import logging

import requests

log = logging.getLogger(__name__)


class SlackWebhookNotifier:
    def __init__(self, webhook_url: str):
        self._webhook_url = webhook_url

    def send(self, text: str) -> bool:
        """Returns True only if Slack accepted the message."""
        try:
            response = requests.post(self._webhook_url, json={"text": text}, timeout=10)
            response.raise_for_status()
        except requests.RequestException as error:
            log.error("Failed to send Slack message: %s", error)
            return False
        log.info("Slack message sent.")
        return True


class DryRunNotifier:
    def send(self, text: str) -> bool:
        """Prints the message. Reports False because nothing was really delivered,
        so the monitor will not mark anything as notified."""
        log.info("[dry-run] would send to Slack:\n%s", text)
        return False
