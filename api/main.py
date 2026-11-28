import os
from typing import Literal

import stripe
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

SITE_URL = os.getenv("SITE_URL", "https://olda-4.github.io/matika-mimo-stresu").rstrip("/")
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "https://olda-4.github.io").split(",")
    if origin.strip()
]
PRICE_IDS = {
    "plus": os.getenv("STRIPE_PRICE_PLUS", ""),
    "complete": os.getenv("STRIPE_PRICE_COMPLETE", ""),
}
PORTAL_CONFIGURATION_ID = os.getenv("STRIPE_PORTAL_CONFIGURATION_ID", "")

app = FastAPI(title="Matika mimo stresu — předplatné API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class CheckoutRequest(BaseModel):
    plan: Literal["plus", "complete"]


class PortalRequest(BaseModel):
    session_id: str


def get_stripe_client() -> stripe.StripeClient:
    secret = os.getenv("STRIPE_SECRET_KEY", "")
    if not secret:
        raise HTTPException(status_code=503, detail="Platební služba ještě není nakonfigurovaná.")
    return stripe.StripeClient(secret)


def get_checkout_and_subscription(session_id: str):
    if not session_id.startswith("cs_"):
        raise HTTPException(status_code=400, detail="Neplatná identifikace objednávky.")
    client = get_stripe_client()
    try:
        session = client.v1.checkout.sessions.retrieve(
            session_id, {"expand": ["subscription"]}
        )
    except stripe.StripeError as exc:
        raise HTTPException(status_code=404, detail="Objednávku se nepodařilo ověřit.") from exc

    if session.get("mode") != "subscription" or not session.get("customer"):
        raise HTTPException(status_code=404, detail="K objednávce se nepodařilo najít předplatné.")
    subscription = session.get("subscription")
    if isinstance(subscription, str):
        try:
            subscription = client.v1.subscriptions.retrieve(subscription)
        except stripe.StripeError as exc:
            raise HTTPException(status_code=404, detail="Předplatné se nepodařilo načíst.") from exc
    if not subscription:
        raise HTTPException(status_code=404, detail="K objednávce se nepodařilo najít předplatné.")
    return client, session, subscription


@app.get("/health")
def health():
    return {
        "ok": True,
        "stripe_configured": bool(os.getenv("STRIPE_SECRET_KEY")),
        "prices_configured": all(PRICE_IDS.values()),
    }


@app.post("/checkout-session")
def create_checkout_session(request: CheckoutRequest):
    price_id = PRICE_IDS[request.plan]
    if not price_id:
        raise HTTPException(status_code=503, detail="Cena tohoto tarifu ještě není nakonfigurovaná.")
    client = get_stripe_client()
    success_url = (
        f"{SITE_URL}/predplatne.html?checkout=success"
        "&session_id={CHECKOUT_SESSION_ID}#sprava-predplatne"
    )
    cancel_url = f"{SITE_URL}/predplatne.html?checkout=cancelled#predplatne"
    try:
        session = client.v1.checkout.sessions.create(
            {
                "mode": "subscription",
                "line_items": [{"price": price_id, "quantity": 1}],
                "success_url": success_url,
                "cancel_url": cancel_url,
                "allow_promotion_codes": True,
                "metadata": {"plan": request.plan},
                "subscription_data": {"metadata": {"plan": request.plan}},
            }
        )
    except stripe.StripeError as exc:
        raise HTTPException(status_code=502, detail="Stripe teď nemohl zahájit platbu.") from exc
    return {"url": session.url}


@app.get("/subscription-status")
def subscription_status(session_id: str = Query(min_length=10, max_length=255)):
    _, session, subscription = get_checkout_and_subscription(session_id)
    active = subscription.get("status") in ("active", "trialing")
    if session.get("status") != "complete":
        active = False
    price_id = ""
    items = subscription.get("items")
    if items and items.get("data"):
        price_id = items["data"][0]["price"].get("id", "")
    plan = next((key for key, value in PRICE_IDS.items() if value and value == price_id), None)
    plan_names = {"plus": "Matika Plus · 500 Kč měsíčně", "complete": "Matika Komplet · 1 000 Kč měsíčně"}
    cancel_at_period_end = bool(subscription.get("cancel_at_period_end"))
    message = None if active else "Předplatné není aktivní. Pokud jsi právě zaplatil/a, zkus stránku za chvíli obnovit."
    return {
        "active": active,
        "plan": plan_names.get(plan),
        "cancel_at_period_end": cancel_at_period_end,
        "current_period_end": subscription.get("current_period_end"),
        "message": message,
    }


@app.post("/portal-session")
def create_portal_session(request: PortalRequest):
    client, session, _ = get_checkout_and_subscription(request.session_id)
    if session.get("status") != "complete":
        raise HTTPException(status_code=403, detail="Správa je dostupná po dokončení platby.")
    params = {
        "customer": session.customer,
        "return_url": f"{SITE_URL}/predplatne.html#sprava-predplatne",
    }
    if PORTAL_CONFIGURATION_ID:
        params["configuration"] = PORTAL_CONFIGURATION_ID
    try:
        portal_session = client.v1.billing_portal.sessions.create(params)
    except stripe.StripeError as exc:
        raise HTTPException(
            status_code=503,
            detail="Zákaznický portál Stripe není připravený. Zkontroluj jeho nastavení v účtu Stripe.",
        ) from exc
    return {"url": portal_session.url}
