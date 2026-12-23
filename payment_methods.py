import unicodedata

STRIPE_PROVIDERS = {"stripe", "stripe checkout", "stripe payment intent", "stripe payment element"}
STRIPE_APPLE_PAY = "Stripe - Apple Pay"
STRIPE_WALLET = {"stripe apple pay", "stripe applepay"}


def normalized(value):
    text = unicodedata.normalize("NFKD", (value or "").strip().casefold())
    return " ".join("".join(c for c in text if not unicodedata.combining(c))
                    .replace("_", " ").replace("-", " ").split())


def payment_label(declared, gateway, instrument, error):
    manual = {
        "Chèque": {"cheque", "cheques", "check", "checks", "cheque bancaire"},
        "Virement": {"virement", "virement bancaire", "bank transfer", "wire transfer", "bacs", "transfer"},
        "Don en nature": {"don en nature", "en nature", "in kind"},
        "Espèces": {"especes", "espece", "liquide", "cash"},
        "Prélèvement": {"prelevement", "prelevement sepa", "sepa debit", "direct debit"},
        "PayPal": {"paypal", "paypal commerce"},
    }
    card = {"cb", "carte", "carte bancaire", "carte bleue", "card", "credit card", "debit card",
            "creditcard", "bank card", "stripe card"}
    declared, gateway, instrument = map(normalized, (declared, gateway, instrument))
    values = {declared, gateway, instrument} - {""}
    matches = [label for label, aliases in manual.items() if aliases & values]
    if len(matches) > 1:
        return "À vérifier"
    if matches:
        return matches[0]
    if values & {"offline", "manual", "manuel", "manual donation"}:
        return "Manuel (non précisé)"
    apple = STRIPE_WALLET | {"apple pay", "applepay"}
    if values & apple:
        # A wallet alone does not identify the provider. Fail closed on conflicts.
        if (values & (STRIPE_PROVIDERS | STRIPE_WALLET)
                and (not gateway or gateway in STRIPE_PROVIDERS | STRIPE_WALLET)
                and values <= card | STRIPE_PROVIDERS | apple):
            return STRIPE_APPLE_PAY
        return "Autre"
    if declared and declared not in card | STRIPE_PROVIDERS:
        return "Autre"
    if instrument and instrument not in card:
        return "Autre"
    if values & card or (gateway in STRIPE_PROVIDERS and error == "card_declined"):
        return "CB"
    if values & STRIPE_PROVIDERS:
        return "Stripe (moyen non précisé)"
    return "Autre" if values else "Non renseigné"


def stripe_verified(declared, gateway, instrument, label):
    if label == STRIPE_APPLE_PAY:
        return payment_label(declared, gateway, instrument, "") == STRIPE_APPLE_PAY
    providers = STRIPE_PROVIDERS | {"stripe card"}
    if label not in {"CB", "Prélèvement", "Autre", "Stripe (moyen non précisé)"}:
        return False
    gateway = normalized(gateway)
    if gateway:
        return gateway in providers
    return bool({normalized(declared), normalized(instrument)} & providers)
