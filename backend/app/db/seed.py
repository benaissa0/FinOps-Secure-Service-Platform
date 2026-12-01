"""Seed (docs 04 s7): products, 300 synthetic customers, sector medians,
14 days of hourly history (sessions/messages/applications/loans/payments),
all flagged seeded=true. random.seed(7) -> fully deterministic. Synthetic only.
"""
import json
import random
from datetime import timedelta

from app.core.clock import utcnow

SECTORS = ["épicerie", "couture", "menuiserie", "café", "vente ambulante",
           "coiffure", "mécanique", "agriculture"]

SECTOR_MEDIANS = {
    "épicerie": 1400, "couture": 1100, "menuiserie": 1300, "café": 1200,
    "vente ambulante": 900, "coiffure": 1150, "mécanique": 1350, "agriculture": 1000,
}


def seed_products(db) -> None:
    from app.config import get_settings
    from app.db.models import Product
    s = get_settings()
    for pid, p in s.products.items():
        if db.get(Product, pid) is None:
            db.add(Product(id=pid, name_fr=p["name_fr"], min_amount=p["min_amount"],
                           max_amount=p["max_amount"], min_term=p["min_term"],
                           max_term=p["max_term"], apr=p["apr"]))
    db.commit()


def seed_customers(db, n: int = 300) -> None:
    from app.db.models import Customer, SectorMedian
    rng = random.Random(7)
    for sector, med in SECTOR_MEDIANS.items():
        if db.get(SectorMedian, sector) is None:
            db.add(SectorMedian(sector=sector, median_income=med))
    for i in range(1, n + 1):
        ref = f"cus_{i:04d}"
        if db.get(Customer, ref) is not None:
            continue
        db.add(Customer(customer_ref=ref,
                        sector=rng.choice(SECTORS),
                        repeat_borrower=rng.random() < 0.40,
                        national_id_hash=f"seedhash{i:06d}"))
    db.commit()


def _peak(hour: int) -> float:
    if 10 <= hour <= 12 or 17 <= hour <= 19:
        return 1.0
    if 9 <= hour <= 16:
        return 0.6
    return 0.2


def seed_history(db, days: int = 14) -> None:
    """Hourly sessions/messages/applications/loans; daytime peak; seeded=true."""
    from app.agents.eligibility import compute_fee, compute_quote
    from app.db.models import Application, LoanRow, Message, PaymentRow, Session
    rng = random.Random(7)
    now = utcnow().replace(minute=0, second=0, microsecond=0)
    start = now - timedelta(days=days)
    seq = 0
    for d in range(days):
        for hour in range(6, 22):
            base = start + timedelta(days=d, hours=hour)
            peak = 1.0 + 1.6 * _peak(hour)
            n_sess = max(0, int(rng.gauss(3.2 * peak, 1.2)))
            for _ in range(n_sess):
                seq += 1
                sid = f"seed_s{seq:06d}"
                ref = f"cus_{rng.randint(1, 300):04d}"
                sector = rng.choice(SECTORS)
                st = "DISBURSED_SIM" if rng.random() < 0.30 else "QUOTED"
                db.add(Session(id=sid, channel="chat", locale="fr", consent=True,
                               loan_status=st,
                               max_rank=9 if st == "DISBURSED_SIM" else 2,
                               customer_ref=ref, device_fp=f"seeddev{seq % 500:04d}",
                               created_at=base, seeded=True))
                db.add(Message(session_id=sid, role="user",
                               text="[seed] bonjour, je veux un micro-crédit",
                               created_at=base))
                if rng.random() < 0.6:
                    amount = rng.choice([500, 800, 1000, 1500, 1800, 2500, 3000])
                    term = rng.choice([6, 9, 12, 18, 24])
                    status = "DISBURSED_SIM" if rng.random() < 0.5 else "PAID"
                    aid = f"seed_a{seq:06d}"
                    db.add(Application(id=aid, session_id=sid, product_id="MA",
                                       amount=amount, term_months=term,
                                       status=status, created_at=base, seeded=True))
                    try:
                        q = compute_quote("MA", amount, term)
                        proj_int = round(q.total_cost - amount, 2)
                        fee = compute_fee(amount)
                    except Exception:
                        proj_int, fee = 0.0, 25
                    paid_at = base + timedelta(minutes=rng.randint(10, 50))
                    db.add(LoanRow(application_id=aid, session_id=sid,
                                   customer_ref=ref, status=status, amount=amount,
                                   term_months=term, product_id="MA", apr=12.0,
                                   installment=round((amount + proj_int) / term, 2),
                                   fee_tnd=fee, projected_interest=proj_int,
                                   sentiment=round(rng.uniform(-0.3, 0.9), 4),
                                   objections_json=json.dumps(
                                       rng.sample(["mensualite_trop_haute", "mensualite_trop_haute",
                                                   "mensualite_trop_haute", "taux_trop_eleve",
                                                   "documents_requis", "delai_decaissement",
                                                   "garanties_exigees"],
                                                  k=rng.choice([1, 1, 2]))),
                                   sector=sector, paid_at=paid_at, disbursed_at=paid_at,
                                   created_at=base, seeded=True))
                    db.add(PaymentRow(application_id=aid, session_id=sid,
                                      status="succeeded",
                                      stripe_session_id=f"seed_cs{seq:06d}",
                                      checkout_url="", fee_tnd=fee, fee_eur_cents=700,
                                      idem_key=f"seed_idem{seq:06d}",
                                      attempts=1, created_at=base))
    db.commit()


def run_full_seed(db, days: int = 14) -> dict:
    seed_products(db)
    seed_customers(db)
    seed_history(db, days=days)
    return {"ok": True}
