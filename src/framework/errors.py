"""Framework exceptions."""


class PreconditionError(Exception):
    """A test's own precondition does not hold, so its result would say nothing about the SUT.

    Deliberately not an `AssertionError`: Allure reports it as broken (a test defect), not as a
    failed check of the product.
    """
