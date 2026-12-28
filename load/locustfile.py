"""Entry point: `uv run locust -f load/locustfile.py --headless --load-profile smoke`.

Locust collects the user and shape classes from this module's names.
"""

from load import hooks
from load.shape import ProfileShape
from load.users import AnonymousBrowser, CheckoutCustomer, Shopper

__all__ = ["AnonymousBrowser", "CheckoutCustomer", "ProfileShape", "Shopper"]

hooks.register()
