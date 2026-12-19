"""Product reviews (`/rest/products/{id}/reviews`).

Reviews live in a separate document store, so their ids are strings under `_id`.
"""

from pydantic import Field

from framework.models.base import ApiModel


class ProductReview(ApiModel):
    id: str = Field(alias="_id")
    product: int
    """Id of the reviewed product."""
    author: str
    """Email of the user who wrote the review."""
    message: str
