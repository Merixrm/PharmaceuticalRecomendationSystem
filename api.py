"""Serve the recommendation engine over HTTP for the web front-end (web-base44).

Run from the project root:
    ./myenv/bin/uvicorn api:app --host 0.0.0.0 --port 8000

The model is loaded in a background thread when the server starts: the
saved model in seconds (src/local_store.py), or, the first time and after a
rebuild request, built from data read from DATA_SOURCE (src/data_source.py). Until it is ready, /rec-api/health reports "loading" and the data
endpoints answer 503; while the database can't be reached it reports "error"
and the build is retried every DB_RETRY_SECONDS. Interactive docs: /rec-api/docs.
"""

from contextlib import asynccontextmanager
import logging
import os
import sys
import threading
import time
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

# Make the src/ modules importable regardless of the current working directory.
SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from cart import CartStore
import db_store
from config import DB_RETRY_SECONDS, FEEDBACK_DB
from database import DatabaseUnavailable
from service import RecommendationService

# All routes live under this prefix; "/api" is reserved by the Base44 dev proxy.
API_PREFIX = "/rec-api"

logger = logging.getLogger("rec-api")
# Uvicorn configures only its own loggers: give this one a handler so the
# model's progress (reading, saving, ready) reaches the server log.
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)


# Hold the model and its loading status, shared by every request.
class ModelState:
    def __init__(self):
        self.status = "loading"
        self.error = None
        self.service = None

    # Build the model; record a failure instead of crashing the server. While
    # the database can't be reached, try again every retry_seconds (None: once).
    def load(self, factory, retry_seconds=None):
        while True:
            try:
                self.service = factory()
                self.status, self.error = "ready", None
                logger.info("Recommendation model ready (data source: %s, model: %s).",
                            getattr(self.service, "data_source", None),
                            getattr(self.service, "model_state", None))
                return
            except DatabaseUnavailable as error:
                logger.error("The database can't be reached: %s", error)
                self.error = f"{type(error).__name__}: {error}"
                self.status = "error"
                if retry_seconds is None:
                    return
                logger.info("Retrying in %s seconds.", retry_seconds)
                time.sleep(retry_seconds)
                self.status = "loading"
            except Exception as error:  # noqa: BLE001 - reported through /health
                logger.exception("Building the recommendation model failed.")
                self.error = f"{type(error).__name__}: {error}"
                self.status = "error"
                return


# Basket sent by the new-order page.
class BasketRequest(BaseModel):
    products: list[int] = Field(default_factory=list, max_length=500)
    top_n: int = Field(default=12, ge=0, le=50)


# One user action on a suggestion, sent by the website (see src/feedback.py).
class Event(BaseModel):
    type: str = Field(pattern="^(impression|click|add_to_cart|like|dislike|clear)$")
    productId: int
    page: str | None = Field(default=None, max_length=40)
    recommendationType: str | None = Field(default=None, max_length=20)
    rank: int | None = None
    score: float | None = None
    reasons: list[str] = Field(default_factory=list, max_length=10)


# A batch of events of one pharmacy.
class EventBatch(BaseModel):
    events: list[Event] = Field(default_factory=list, max_length=200)


# One product in a pharmacy's cart: the website keeps a snapshot of the
# product (name, price, ...) to show it without asking the API again.
class CartItem(BaseModel):
    productId: int
    qty: float = Field(gt=0, le=100_000)
    product: dict = Field(default_factory=dict)


# A pharmacy's whole cart, saved after every change.
class Cart(BaseModel):
    items: list[CartItem] = Field(default_factory=list, max_length=500)


# Create the application; tests pass their own factory and load synchronously,
# and their own cart file (cart_path; default the feedback file in Data/).
# feedback_sync (default: background): send the website's events to the
# database schema DB_STORE_SCHEMA as well (src/db_store.py).
def create_app(service_factory=RecommendationService.start, background=True, cart_path=FEEDBACK_DB,
               feedback_sync=None):
    state = ModelState()
    carts = {}
    carts_lock = threading.Lock()

    # Open the cart store on first use, so that importing the app writes nothing.
    def cart_store():
        with carts_lock:
            if "store" not in carts:
                carts["store"] = CartStore(cart_path)
            return carts["store"]

    @asynccontextmanager
    async def lifespan(_app):
        sync = db_store.start_feedback_sync(FEEDBACK_DB, log=logger.info) \
            if (background if feedback_sync is None else feedback_sync) else None
        if background:
            threading.Thread(target=state.load, args=(service_factory, DB_RETRY_SECONDS),
                             name="model-loader", daemon=True).start()
        else:
            state.load(service_factory)
        yield
        if sync is not None:
            sync.stop()

    app = FastAPI(
        title="Pharmacy Recommendation API",
        lifespan=lifespan,
        docs_url=f"{API_PREFIX}/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
    )
    app.state.model = state

    origins = [o.strip() for o in os.environ.get("API_CORS_ORIGINS", "").split(",") if o.strip()]
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins,
                           allow_methods=["GET", "POST", "PUT"], allow_headers=["*"])

    # A temporary failure; the client may retry.
    @app.exception_handler(RuntimeError)
    async def runtime_error(_request, error):
        return JSONResponse(status_code=503, content={"detail": str(error)})

    router = APIRouter(prefix=API_PREFIX)

    # Return the loaded service, or 503 while it is unavailable.
    def service():
        if state.status != "ready":
            raise HTTPException(503, detail=state.error or "The recommendation model is still loading.")
        return state.service

    # Return the service after checking that the pharmacy exists.
    def pharmacy_service(pharmacy_id):
        svc = service()
        if not svc.has_pharmacy(pharmacy_id):
            raise HTTPException(404, detail=f"Unknown pharmacy {pharmacy_id}.")
        return svc

    @router.get("/health")
    def health():
        return {"status": state.status, "error": state.error}

    @router.get("/meta")
    def meta():
        return service().meta()

    @router.get("/pharmacies")
    def pharmacies(query: str = "", limit: int = Query(20, ge=1, le=200)):
        return service().pharmacies(query, limit)

    @router.get("/pharmacies/{pharmacy_id}")
    def pharmacy(pharmacy_id: int):
        return pharmacy_service(pharmacy_id).pharmacy(pharmacy_id)

    @router.get("/pharmacies/{pharmacy_id}/suggestions")
    def suggestions(pharmacy_id: int, top_n: int = Query(12, ge=0, le=50)):
        return pharmacy_service(pharmacy_id).suggestions(pharmacy_id, top_n)

    @router.post("/pharmacies/{pharmacy_id}/cross-sell")
    def cross_sell(pharmacy_id: int, basket: BasketRequest):
        return pharmacy_service(pharmacy_id).cross_sell(pharmacy_id, basket.products, basket.top_n)

    @router.get("/pharmacies/{pharmacy_id}/reorders")
    def reorders(pharmacy_id: int):
        return pharmacy_service(pharmacy_id).reorders(pharmacy_id)

    # Events and votes are stored in the local feedback file; with
    # DB_STORE_SCHEMA set they are also sent to its UserFeedback table.
    @router.post("/pharmacies/{pharmacy_id}/events")
    def events(pharmacy_id: int, batch: EventBatch):
        return pharmacy_service(pharmacy_id).record_events(pharmacy_id, [
            {"event": e.type, "product_id": e.productId, "page": e.page,
             "recommendation_type": e.recommendationType, "rank": e.rank, "score": e.score,
             "reasons": e.reasons} for e in batch.events])

    # The pharmacy's cart on the website, kept in the local feedback file so
    # it survives page reloads and restarts; available while the model loads.
    @router.get("/pharmacies/{pharmacy_id}/cart")
    def get_cart(pharmacy_id: int):
        return cart_store().get(pharmacy_id)

    @router.put("/pharmacies/{pharmacy_id}/cart")
    def save_cart(pharmacy_id: int, cart: Cart):
        try:
            return cart_store().save(pharmacy_id, [item.model_dump() for item in cart.items])
        except ValueError as error:
            raise HTTPException(413, detail=str(error)) from error

    @router.get("/pharmacies/{pharmacy_id}/votes")
    def votes(pharmacy_id: int):
        return pharmacy_service(pharmacy_id).votes(pharmacy_id)

    @router.get("/pharmacies/{pharmacy_id}/history")
    def history(pharmacy_id: int, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
        return pharmacy_service(pharmacy_id).history(pharmacy_id, limit, offset)

    @router.get("/pharmacies/{pharmacy_id}/nearby-trends")
    def nearby_trends(pharmacy_id: int, top_n: int = Query(10, ge=1, le=50),
                      scope: str = Query("all", pattern="^(all|bought|not_bought)$")):
        return pharmacy_service(pharmacy_id).nearby_trends(pharmacy_id, top_n, scope)

    # pharmacy_id, when given, shows the stock of that pharmacy's serving warehouse.
    @router.get("/products")
    def products(query: str = "", limit: int = Query(24, ge=1, le=200), offset: int = Query(0, ge=0),
                 pharmacy_id: int | None = None, category: str | None = None):
        return service().products(query, limit, offset, pharmacy_id, category)

    @router.get("/categories")
    def categories():
        return service().categories()

    @router.get("/products/{product_id}")
    def product(product_id: int, pharmacy_id: int | None = None):
        result = service().product(product_id, pharmacy_id)
        if result is None:
            raise HTTPException(404, detail=f"Unknown product {product_id}.")
        return result

    @router.get("/rules")
    def rules(limit: int = Query(50, ge=1, le=500), min_lift: float = Query(0, ge=0)):
        return service().rules(limit, min_lift)

    app.include_router(router)
    return app


app = create_app()
