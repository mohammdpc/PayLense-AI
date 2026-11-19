"""Historical indicative FX conversion. Never ask an LLM to invent exchange rates."""
import json
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from urllib.request import urlopen
from urllib.error import URLError, HTTPError


class ExchangeRateUnavailable(Exception):
    pass


def historical_egp_rate(source_currency: str, receipt_date: date) -> dict:
    if source_currency == "EGP":
        return {"rate": "1", "date": receipt_date.isoformat(), "source": "identity"}
    # Fixed trusted host and validated ISO-style currency path avoid user-supplied URLs.
    if len(source_currency) != 3 or not source_currency.isascii() or not source_currency.isalpha():
        raise ExchangeRateUnavailable("Invalid currency code")
    url = f"https://api.frankfurter.dev/v1/{receipt_date.isoformat()}?base={source_currency.upper()}&symbols=EGP"
    try:
        with urlopen(url, timeout=6) as response:
            payload = json.load(response)
        rate = Decimal(str(payload["rates"]["EGP"]))
        effective_date = date.fromisoformat(payload["date"])
        if (
            rate <= 0 or not rate.is_finite()
            or effective_date > receipt_date
            or receipt_date - effective_date > timedelta(days=7)
        ):
            raise ExchangeRateUnavailable("No suitable dated reference rate")
        return {"rate": str(rate), "date": effective_date.isoformat(), "source": "frankfurter.dev/v1"}
    except (URLError, HTTPError, ValueError, KeyError, TypeError, InvalidOperation, OSError) as exc:
        raise ExchangeRateUnavailable("Verified historical EGP conversion unavailable") from exc
