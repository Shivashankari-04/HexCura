import secrets

from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.config import get_settings
from app.db.docstore import get_docs
from app.models import Patient, utcnow
from app.services import llm
from app.services.i18n import LANGS, TTS, t
from ml.features import diag_group

CARE_PHONE = "1800-000-CARE"


def build_pack(db: Session, p: Patient, lang: str = "en") -> dict:
    """Template-based, grounded only in patient fields. 6th-grade wording."""
    lang = lang if lang in LANGS else "en"
    first = p.name.split()[0]
    ivs = [i for i in repo.patient_interventions(db, p.id) if i.status != "cancelled"]
    diag = t(lang, "d_" + diag_group(p.diag_1))
    plan, home = [], []
    if any(i.resource == "call" for i in ivs) or p.current_tier in ("High", "Medium"):
        plan.append(t(lang, "call"))
    plan.append(t(lang, "visit"))
    if any(i.resource == "home_visit" for i in ivs):
        plan.append(t(lang, "home_visit"))
    home.append(t(lang, "meds", n=p.num_medications))
    if p.insulin in ("Up", "Down"):
        home.append(t(lang, "insulin"))
    home.append(t(lang, "diet"))
    sections = [
        {"heading": t(lang, "title"), "lines": [t(lang, "greeting", name=first),
                                                t(lang, "stay", days=p.time_in_hospital, diag=diag)]},
        {"heading": t(lang, "h_plan"), "lines": plan},
        {"heading": t(lang, "h_home"), "lines": home},
        {"heading": t(lang, "h_warn"), "lines": [t(lang, "warning"), t(lang, "questions", phone=CARE_PHONE)]},
    ]
    return {"language": lang, "language_name": LANGS[lang], "tts_lang": TTS[lang], "sections": sections,
            "disclaimer": t(lang, "disclaimer")}


def generate(db: Session, p: Patient, lang: str = "en") -> dict:
    pack = build_pack(db, p, lang)
    if lang == "en" and get_settings().openai_api_key:
        original = "\n".join(l for s in pack["sections"] for l in s["lines"])
        rewrite = llm.chat(
            "Rewrite patient instructions at a 6th-grade reading level. Keep every fact and "
            "instruction; do not add any medical advice, doses or facts. Return one sentence per line.",
            original)
        if rewrite:
            pack["sections"] = [{"heading": pack["sections"][0]["heading"], "lines": rewrite.splitlines()}]
            pack["llm_rewritten"] = True
    coll = get_docs()["discharge_summaries"]
    existing = coll.find_one({"patient_id": p.id})
    token = existing["token"] if existing else secrets.token_urlsafe(10)
    # Store every language so the QR-code page can switch languages without staff action.
    packs = {code: build_pack(db, p, code) for code in LANGS}
    packs[pack["language"]] = pack
    doc = {"patient_id": p.id, "token": token, "packs": packs, "updated_at": utcnow()}
    coll.replace_one({"patient_id": p.id}, doc, upsert=True)
    pack["token"] = token
    pack["qr_url"] = f"{get_settings().public_app_url.rstrip('/')}/p/{token}"
    return pack


def public_pack(token: str, lang: str | None = None) -> dict | None:
    doc = get_docs()["discharge_summaries"].find_one({"token": token})
    if not doc:
        return None
    packs = doc["packs"]
    chosen = packs.get(lang or "") or next(iter(packs.values()))
    return {"token": token, "available": list(packs), **{k: v for k, v in chosen.items() if k != "_id"}}
