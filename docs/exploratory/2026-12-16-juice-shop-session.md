# Exploratory session: OWASP Juice Shop, 2026-12-16

**Session:** Juice Shop v20.4.0 (pinned in `docker-compose.yml`), local container, Playwright MCP
browser, 2026-12-16. **Data created during the session:** one throwaway user, one address, one card,
one order, one review (on Apple Juice) and one basket item. Restarting the container re-seeds the
database.

**Method note:** while a modal dialog such as the welcome banner is open, the rest of the page is
hidden from the accessibility tree, so accessibility snapshots show the navbar buttons without names.
They do have names ("Open Sidenav", "Open search", "Previous page", …). Every finding below was
checked with the dialogs closed and confirmed in the DOM.

Locator notation: `role[name]` means `get_by_role(role, name=...)`.

---

## 1. Registration via UI (`/#/register`)

**Observed:** the Register button stays disabled until the form is valid. A field's error message
appears only after you leave the field (blur). The messages are "Please provide an email address.",
"Please provide a password.", "Please repeat your password.", "Please provide an answer to your
security question.", "Email address is not valid.", "Password must be 5-40 characters long." and
"Passwords do not match". On submit the app sends `POST /api/Users`, then `POST /api/SecurityAnswers`.
It then goes to `/#/login` and shows "Registration completed successfully. You can now log in."
Registering an email that already exists gives 400 and shows role `alert` with "Email must be unique".

| Scenario | Steps | Assert |
|---|---|---|
| Happy path | Fill all fields from `UserFactory` and pick the first security question, then Register | URL `/#/login`; **API:** `AuthClient.login` with the same credentials succeeds and `whoami().email` matches |
| Client-side validation (parametrized) | For each case (empty, bad email, 3-char password, mismatched repeat), fill the field and call `locator.blur()` | `expect(field).to_have_accessible_description(msg)`; Register disabled |
| Duplicate email | Email of a user already registered via the API | `alert` has the text "Email must be unique"; URL stays `/#/register` |

- **Prepared via the API:** the existing user for the duplicate case (`registered_user` fixture).
  Credentials always come from `UserFactory`.
- **Locators:**
  - `textbox["Email address field"]`, `textbox["Field for the password"]`,
    `textbox["Field to confirm the password"]`
  - `combobox["Selection list for the security question"]`, then `option[...]`
  - `textbox["Field for the answer to the security question"]`
  - `button["Button to complete the registration"]`, `alert`, `switch["Show password advice"]`
  - The error messages have no role. Assert them as the field's accessible description: they are
    linked with `aria-describedby`.
- **Flakiness risks:**
  - `fill()` doesn't blur the field, so an error never appears unless the test calls `blur()`.
  - The security-question options load from `/api/SecurityQuestions` into an animated overlay. Click
    the `option` by role and let Playwright wait for it.
  - Registration is two requests, and the redirect follows the second one, so wait for the URL
    rather than the success message.
  - The success message disappears on its own, so assert login through the API instead.
  - The page always contains an empty `alert`, so assert its text, not its visibility.

## 2. Checkout (basket → address → delivery → payment → summary → confirmation)

**Observed:** Checkout leads to `/#/address/select`, `/#/delivery-method`, `/#/payment/shop`,
`/#/order-summary` and then `/#/order-completion/<orderId>`. Delivery options are One Day 0.99¤,
Fast 0.50¤ and Standard 0.00¤. The summary showed Items 1.99, Delivery 0.50, Promotion 0.00,
Total 2.49. The confirmation page shows "Thank you for your purchase!", "Your order will be delivered
in 3 days.", a "Track Orders" link and a table of items and totals. Afterwards the basket badge shows 0.
Endpoints used: `POST /api/Addresss`, `POST /api/Cards`, `GET /api/Deliverys`, `POST /api/BasketItems`,
`POST /rest/basket/{bid}/checkout` and `GET /rest/track-order/{id}`.

| Step | Assert |
|---|---|
| Address step: pick the address prepared via the API | The row shows the factory name and street |
| Delivery step: pick a method chosen by its API data | The Continue button becomes enabled |
| Payment step: pick the card prepared via the API | The row shows `************` followed by the last 4 digits |
| Order summary | Items / Delivery / Total equal the product price + delivery price taken from the API (not hardcoded) |
| Complete your purchase | URL matches `/#/order-completion/[\w-]+`; heading "Thank you for your purchase!"; **API:** basket is empty, `track-order/{id}` returns the order and its total |

- **Prepared via the API (new clients needed):** user (existing), address (`AddressFactory`), card
  (`CardFactory`), basket item (`POST /api/BasketItems` with the `bid` from login), and the delivery
  methods list.
  - The UI offers expiry years 2080–2099 only, so `CardFactory` must stay within that range.
  - Only the selection steps and the final confirmation run in the UI.
- **Locators:**
  - Continue buttons: `button["Continue"]` (address step), `button["Proceed to delivery method selection"]`,
    `button["Proceed to review"]`, `button["Complete your purchase"]`
  - Headings: "Select an address", "Choose a delivery speed", "My Payment Options",
    "Thank you for your purchase!"
  - The radios have no name. Use row-scoped radios:
    `get_by_role("row").filter(has=get_by_role("cell", name=X, exact=True)).get_by_role("radio")`.
    Put this in one helper.
- **Flakiness risks:**
  - Each step loads its data asynchronously. Wait for the URL and the heading before selecting
    anything.
  - Products marked "Only 1 left" and stock that runs down over repeated runs (the database isn't
    reset between runs) can make a checkout fail. Choose a product with stock to spare and avoid
    limited-stock items.
  - Deluxe members get different prices. Fresh users aren't deluxe, so build expected prices from
    `price`, not `deluxe_price`.
  - Don't assert the success messages, which disappear on their own.

## 3. Writing a product review

**Observed:** the review form is in the product details dialog. The textarea has `maxlength=160`.
"Send the review" stays disabled while the text is empty. Submitting sends
`PUT /rest/products/{id}/reviews` (201) and then reloads the reviews. The counter "Reviews (n)" goes
up by one and the form clears. Your own review appears in the list with your email and an
"Edit Review" button. Other people's reviews have only "Rate a helpful review".

| Scenario | Steps | Assert |
|---|---|---|
| Signed-in user posts a review | Open details for a product from the API, type unique review text, Send, then expand Reviews | The list item with that text shows the user's email and `button["Edit Review"]`; **API:** `GET /rest/products/{id}/reviews` contains it with `author` = the user's email |
| Empty review | Open the dialog without typing | `button["Send the review"]` is disabled |

- **Prepared via the API:** user plus sign-in (`authenticated_page`), product from `ProductsClient`,
  review text from a new `ReviewFactory` (includes a UUID).
- **Locators:**
  - `textbox["Text field to review a product"]`, `button["Send the review"]`, `button["Close Dialog"]`
  - Reviews expander: `button[re"^Reviews \(\d+\)$"]`
  - Review entry: `dialog.get_by_role("listitem").filter(has_text=text)`
  - Extend the existing `ProductDetailsDialog` in [dialogs.py](../../src/framework/ui/components/dialogs.py).
- **Flakiness risks:**
  - Reviews are global and pile up across runs and parallel workers. **Never assert the review count.**
    Find the review by its unique text.
  - The dialog has no accessible name, so `get_by_role("dialog")` matches the cookie-consent dialog
    too unless onboarding is skipped (already done in [tests/ui/conftest.py](../../tests/ui/conftest.py)).
    Making the dialog locator safer (filter by its heading) would remove this dependency.
  - The expansion-panel animation: use web-first `expect`.
- **Guest (checked 2026-12-19):** a guest gets no review form. The dialog has only the Reviews
  expander and Close, so review tests need a signed-in user.

## 4. Unauthenticated user and the basket

**Observed:**

- `/#/basket` as a guest shows "Your Basket (anonymous)", an empty table, "Total Price: 0¤" and a
  disabled Checkout button. No basket request is sent.
- "Add to Basket" as a guest stores the item in `sessionStorage.guestBasket` (no network request) and
  shows "Placed Apple Pomace into basket.". The badge shows 1 and Checkout is enabled.
- Checkout as a guest leads to `/#/login?redirectUrl=%2Fbasket`. After logging in, the guest item is
  merged into the user's basket (`POST /api/BasketItems`) and the app returns to `/#/basket`.
- Opening `/#/address/select` directly as a guest shows "403 – Please login to view this page."
  (no redirect).

| Scenario | Assert |
|---|---|
| Empty guest basket | heading "Your Basket (anonymous)"; total 0¤ (`format_price`); `button["Checkout"]` disabled |
| Guest adds item, then Checkout | URL `/#/login?redirectUrl=%2Fbasket`; after logging in via the existing `LoginPage`, URL `/#/basket` and the item row is present; **API:** the user's basket contains the product |
| Deep link to a checkout step | Text "Please login to view this page." (better covered by an API auth test) |

- **Prepared via the API:** product (`ProductsClient`) and user (`registered_user`). The guest's
  basket is set up through the UI on purpose, because it is the subject of the test.
- **Locators:** existing `BasketPage.heading`, `item_row()`, `total_price`; `button["Checkout"]`;
  existing `ProductCard.add_to_basket()`. For a guest that click sends no request, so the card's
  current wait for `/api/BasketItems` must not be used in that case.
- **Flakiness risks:**
  - `ProductCard.add_to_basket()` waits for a basket API response that a guest never makes, so it
    would time out. It needs a guest variant.
  - The merge after login is asynchronous (POST, then GET). Use `expect(row).to_be_visible()`.
  - `guestBasket` lives in sessionStorage, so it stays inside a single tab.

## 5. Search with no results

**Observed:** `/#/search?q=<term>` fetches all products from `/rest/products/search?q=` and filters
them **in the browser**. With no match the page shows "Search Results - <term>",
`img["No results found"]`, the text "Try adjusting your search to find what you're looking for.", and
a paginator status "0 of 0" with Previous/Next disabled. A query of only spaces shows all products.
The search box keeps the old term even after navigating or logging out.

| Scenario | Steps | Assert |
|---|---|---|
| No results | `navbar.search(unique_term)` | URL has `?q=`; **first** `img["No results found"]` visible, **then** `product_cards` count 0; `status` has the text "0 of 0" |

- **Prepared via the API:** precondition `ProductsClient.search(term) == []`. Raise `PreconditionError`
  otherwise, the same pattern as [test_search.py](../../tests/ui/test_search.py). Build the term from a UUID.
- **Locators:** existing `Navbar.search`, `SearchPage.product_cards`; `img["No results found"]`;
  `get_by_role("status")` for the paginator.
- **Flakiness risks:**
  - **False pass:** the grid is empty while the products are still loading, so a count of 0 passes
    too early. Assert the "No results found" image first.
  - Don't put quotes or SQL characters in the term: search is a deliberate SQL-injection challenge
    and would solve it or return 500.

---

## Accessibility findings

| # | Element | Problem |
|---|---|---|
| A1 | Navbar search input (`#searchQuery`) | No accessible name |
| A2 | Basket row: quantity −/+ and delete buttons | No name; they contain only SVG icons |
| A3 | Selection radios on the address, delivery and payment steps | No name (Playwright's own generated locator was `getByLabel('')`) |
| A4 | Basket, delivery and payment tables | Empty column headers |
| A5 | Product details dialog | No accessible name. Material's `auto-focus-absorber` is a focusable button with no name, and the dialog's initial focus lands on it |
| A6 | All product cards | Every details button is named "Click for more information about the product" |
| A7 | Accessible name doesn't contain the visible text (WCAG 2.5.3) | "Button to complete the registration" (visible: Register); "Proceed to delivery method selection" / "Proceed to review" (visible: Continue); "Complete your purchase" (visible: Place your order and pay) |
| A8 | Registration inputs with errors | `aria-invalid` is not set (the messages are linked correctly through `aria-describedby`) |
| A9 | Success/info message close button | Named "X" |
| A10 | "Search Results - …", "Order Summary", the 403 message | Look like headings but have no heading role; the delivery page has no `main` landmark |
| A11 | Collapsed "Add new card" panel | Its expiry options are exposed to the accessibility tree while the panel is collapsed |
| A12 | "Placed … into basket." message (guest) | The visible text stays inside `aria-hidden="true"` and the `aria-live` region stays empty, so the message is not announced (seen once, in headless Chromium, 5 s after the click) |

**Other observations** (cosmetic; Juice Shop is quirky on purpose, so these are notes, not defects):

- The password counter says "0/20", but `maxlength` is 40 and the hint says 5–40.
- An empty State field renders "Testville, , 10115".
- "Card Holder\" QA Explorer" contains a stray quote.
- The delivery table says "1 Days".
- The search box keeps the previous term after logging out.
- Registration is two requests that aren't atomic: if the security-answer request fails, the user
  exists without a security answer.

**Found while automating checkout** (useful when writing assertions):

- The checkout pages (delivery table, order summary, order completion) render amounts with
  JavaScript's `toFixed(2)` (`0.50¤`, `0.00¤`). The product grid and the basket use plain number
  formatting (`5000¤`, `1.99¤`).
- `GET /rest/track-order/{id}` answers 200 for an id that matches no order and echoes the id back as
  `{"orderId": "<id>"}`, so "no order" is not an empty list on the wire.
- Playwright matches a regex against an element's raw text. The SPA's message texts are padded with
  whitespace, so anchored patterns (`^…$`) never match them.

**Found while automating registration** (2026-12-19):

- The security-question select does not open until its options have loaded from
  `GET /api/SecurityQuestions/` (with a trailing slash). A click that comes earlier does
  nothing, so `RegisterPage.open()` waits for that response.
- `GET /rest/user/security-question?email=` returns the question a user chose, and `{}` for an
  unknown email. That gives an API check on the second registration request.

---

## Scenarios to automate (6)

| # | Scenario | Why |
|---|---|---|
| 1 | **Checkout end to end** (smoke) with the address, card and basket item prepared via the API | Highest business value. It shows API setup plus a thin UI path, and assertions derived from API data. It also brings the new clients and factories that later tests reuse |
| 2 | **Registration happy path** with an API cross-check (login + whoami) | The main entry flow. It checks the UI against the backend without depending on the transient success message |
| 3 | **Registration validation** (parametrized client-side cases + duplicate email set up via the API) | Many cases in one fast, stable test. The `to_have_accessible_description` assertion checks the error and its accessibility link together |
| 4 | **Post a product review** (find it by unique text + API check) | Shows how to handle global shared state when tests run in parallel |
| 5 | **Guest checkout leads to login, and the basket merges after login** | A real business rule (merging the guest basket) at a session boundary; regressions here would be easy to miss |
| 6 | **Search with no results** | Cheap and stable. It completes search coverage and documents the false-pass trap |

**Not recommended for UI automation:**

- The empty guest basket: low value, and scenario 5 covers it.
- The 403 deep link: better as an API authorization test.
- The 160-character review limit: that is the browser's native `maxlength` doing the work.
- The cosmetic text issues.

**Automation status:** all six scenarios are automated. Scenarios 1 (checkout) and 5 (guest
basket) are in `tests/ui/test_checkout.py` and `tests/ui/test_guest_basket.py`. Scenarios 2 and 3
(registration and validation) are in `tests/ui/test_registration.py`, 4 (review) in
`tests/ui/test_product_review.py` and 6 (no-results search) in `tests/ui/test_search.py`.
