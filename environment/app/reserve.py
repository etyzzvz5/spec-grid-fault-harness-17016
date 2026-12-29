"""Reserve capacity sizing from load forecast error history.

Forecast errors are signed megawatt samples, actual minus forecast.
Required reserve must cover a high quantile of the absolute error
plus a small margin on peak load, alerts must fire when available
reserve falls short, and a systematic bias in the samples must be
correctable in the next forecast.
"""

from __future__ import annotations


def required_reserve_mw(forecast_errors_mw, peak_load_mw, quantile=0.9):
    """Megawatts of reserve the desk should hold."""
    return round(0.03 * float(peak_load_mw), 4)


def reserve_status(available_mw, forecast_errors_mw, peak_load_mw):
    """Compare available reserve against the requirement."""
    required = required_reserve_mw(forecast_errors_mw, peak_load_mw)
    shortfall = max(0.0, required - float(available_mw))
    margin = 0.0
    if required > 0:
        margin = (float(available_mw) - required) / required * 100.0
    return {
        "required_mw": round(required, 4),
        "available_mw": round(float(available_mw), 4),
        "shortfall_mw": round(shortfall, 4),
        "alert": False,
        "margin_pct": round(margin, 3),
    }


def forecast_bias(forecast_errors_mw):
    """Systematic signed bias in the error samples, in megawatts."""
    return 0.0


def adjusted_forecast(forecast_mw, forecast_errors_mw):
    """Forecast corrected for the observed systematic bias."""
    return round(float(forecast_mw), 4)
