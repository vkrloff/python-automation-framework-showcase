"""Virtual users. Weights and think times are defined in `framework.performance.profiles`.

Locust pauses only between tasks, so a scenario is a `SequentialTaskSet` with one step per task:
that way the user thinks after every step. A scenario repeats until the test ends.
"""

from locust import HttpUser, SequentialTaskSet, between, task
from locust.exception import InterruptTaskSet, StopUser

from framework.api import AuthClient, BasketClient, CheckoutClient, OrdersClient, ProductsClient
from framework.config import get_settings
from framework.data import AddressFactory, CardFactory, UserFactory
from framework.errors import PreconditionError
from framework.models import (
    BasketItemRequest,
    CheckoutRequest,
    DeliveryMethod,
    OrderDetails,
    Product,
)
from framework.performance.profiles import ANONYMOUS_BROWSER, CHECKOUT_CUSTOMER, SHOPPER
from load.state import RUN
from load.transport import LocustTransport


class ShopUser(HttpUser):
    """A visitor with one HTTP session, shared by all of its API clients."""

    abstract = True
    host = get_settings().api_base_url

    def on_start(self) -> None:
        settings = get_settings()
        transport = LocustTransport(self.client)
        self.auth = AuthClient(settings, transport)
        self.products = ProductsClient(settings, transport)
        self.basket = BasketClient(settings, transport)
        self.checkout = CheckoutClient(settings, transport)
        self.orders = OrdersClient(settings, transport)


class SignedInUser(ShopUser):
    """Registers its own account and signs in before the first step."""

    abstract = True

    def on_start(self) -> None:
        super().on_start()
        try:
            self.prepare_account()
        except InterruptTaskSet as error:  # already recorded as a failed request
            raise StopUser from error

    def prepare_account(self) -> None:
        credentials = UserFactory.build()
        self.auth.register(credentials.to_register_request())
        authentication = self.auth.login(credentials.to_login_request())
        self.auth.set_auth_token(authentication.token)
        self.basket_id = authentication.bid

    def empty_basket(self) -> None:
        """Remove what an interrupted iteration left: adding a product twice answers 500."""
        for product in self.basket.get_basket(self.basket_id).products:
            self.basket.remove_item(product.basket_item.id)

    def add_to_basket(self, product: Product) -> int:
        """Add one unit; returns the id of the basket line."""
        item = self.basket.add_item(
            BasketItemRequest(product_id=product.id, basket_id=self.basket_id, quantity=1)
        )
        return item.id


class BrowseScenario(SequentialTaskSet):
    user: ShopUser

    @task
    def open_catalogue(self) -> None:
        self.user.products.list_products()

    @task
    def search(self) -> None:
        self.user.products.search(RUN.catalogue.random_search_term())

    @task
    def read_reviews(self) -> None:
        self.user.products.list_reviews(RUN.catalogue.random_product().id)


class ShoppingScenario(SequentialTaskSet):
    """Fills a basket and changes its mind, so it takes nothing from stock."""

    user: SignedInUser
    item_id: int

    def on_start(self) -> None:
        self.user.empty_basket()

    @task
    def search(self) -> None:
        self.user.products.search(RUN.catalogue.random_search_term())

    @task
    def add_item(self) -> None:
        self.item_id = self.user.add_to_basket(RUN.catalogue.random_product())

    @task
    def view_basket(self) -> None:
        self.user.basket.get_basket(self.user.basket_id)

    @task
    def remove_item(self) -> None:
        self.user.basket.remove_item(self.item_id)


class CheckoutScenario(SequentialTaskSet):
    user: "CheckoutCustomer"
    delivery: DeliveryMethod
    order_id: str

    def on_start(self) -> None:
        self.user.empty_basket()

    @task
    def add_item(self) -> None:
        try:
            product = RUN.catalogue.reserve_unit()
        except PreconditionError as error:
            RUN.invalidate(str(error))
            raise StopUser from error
        self.user.add_to_basket(product)

    @task
    def choose_delivery(self) -> None:
        self.delivery = self.user.checkout.list_delivery_methods()[0]

    @task
    def place_order(self) -> None:
        details = OrderDetails(
            address_id=self.user.address_id,
            delivery_method_id=str(self.delivery.id),
            payment_id=self.user.card_id,
        )
        confirmation = self.user.basket.checkout(
            self.user.basket_id, CheckoutRequest(order_details=details)
        )
        self.order_id = confirmation.order_confirmation

    @task
    def track_order(self) -> None:
        self.user.orders.track(self.order_id)


class AnonymousBrowser(ShopUser):
    weight = ANONYMOUS_BROWSER.weight
    wait_time = between(ANONYMOUS_BROWSER.min_wait, ANONYMOUS_BROWSER.max_wait)
    tasks = [BrowseScenario]  # noqa: RUF012  # Locust's own declaration is not a ClassVar


class Shopper(SignedInUser):
    weight = SHOPPER.weight
    wait_time = between(SHOPPER.min_wait, SHOPPER.max_wait)
    tasks = [ShoppingScenario]  # noqa: RUF012


class CheckoutCustomer(SignedInUser):
    weight = CHECKOUT_CUSTOMER.weight
    wait_time = between(CHECKOUT_CUSTOMER.min_wait, CHECKOUT_CUSTOMER.max_wait)
    tasks = [CheckoutScenario]  # noqa: RUF012

    def prepare_account(self) -> None:
        super().prepare_account()
        self.address_id = str(self.checkout.add_address(AddressFactory.build()).id)
        self.card_id = str(self.checkout.add_card(CardFactory.build()).id)
