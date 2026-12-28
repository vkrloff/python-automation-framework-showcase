"""Placed orders."""

from framework.api.base_client import BaseApiClient
from framework.models import DataResponse, TrackedOrder, TrackingEntry


class OrdersClient(BaseApiClient):
    TRACK_ORDER_PATH = "/rest/track-order/{order_id}"

    def track(self, order_id: str) -> list[TrackedOrder]:
        """The orders with id `order_id`: one for a placed order, none for an unknown id.

        For an unknown id the endpoint still answers 200 with the id echoed back; that echo is
        not an order and is left out.
        """
        response = self.request("GET", self.TRACK_ORDER_PATH, path_params={"order_id": order_id})
        entries = self.parse(response, DataResponse[list[TrackingEntry]]).data
        return [entry for entry in entries if isinstance(entry, TrackedOrder)]
