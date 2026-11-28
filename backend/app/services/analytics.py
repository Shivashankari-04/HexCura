from collections import Counter, defaultdict
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Encounter, Followup, Intervention, Patient, utcnow
from ml.config import CARD_PATH


def kpis(db: Session, department: str | None = None) -> dict:
    now = utcnow()
    window = Patient.discharge_date >= now - timedelta(days=30)

    def count(*conds) -> int:
        stmt = select(func.count(Patient.id)).where(window, *conds)
        if department:
            stmt = stmt.where(Patient.department == department)
        return db.scalar(stmt) or 0

    overdue = db.scalar(select(func.count(Followup.id)).where(
        Followup.status.in_(("pending", "contacted", "escalated")), Followup.due_date < now)) or 0
    cap = capacity(db, 0.3, department)
    return {
        "patients_in_window": count(),
        "at_risk": count(Patient.current_tier.in_(("High", "Medium"))),
        "high_risk": count(Patient.current_tier == "High"),
        "pending_reviews": count(Patient.review_status == "pending"),
        "early_warnings": count(Patient.early_warning.is_(True)),
        "overdue_followups": overdue,
        "bed_days_saved": cap["bed_days_saved"],
        "tier_distribution": {t: count(Patient.current_tier == t) for t in ("Low", "Medium", "High")},
    }


def trends(db: Session, months: int = 12) -> dict:
    since = utcnow() - timedelta(days=30 * months)
    rows = db.execute(select(Encounter.department, Encounter.discharge_date, Encounter.readmitted_30d)
                      .where(Encounter.discharge_date >= since, Encounter.discharge_date <= utcnow())).all()
    agg: dict[tuple, list[int]] = defaultdict(lambda: [0, 0])
    for dept, dt, re in rows:
        a = agg[(dept, dt.strftime("%Y-%m"))]
        a[0] += 1
        a[1] += 1 if re else 0
    series = [{"department": d, "month": m, "discharges": n, "readmissions": r,
               "rate": round(r / n, 4) if n else 0} for (d, m), (n, r) in sorted(agg.items())]
    by_dept: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for s in series:
        by_dept[s["department"]][0] += s["discharges"]
        by_dept[s["department"]][1] += s["readmissions"]
    return {"series": series, "months": sorted({s["month"] for s in series}),
            "departments": [{"department": d, "discharges": n, "readmissions": r,
                             "rate": round(r / n, 4) if n else 0} for d, (n, r) in sorted(by_dept.items())]}


def capacity(db: Session, effectiveness: float = 0.3, department: str | None = None) -> dict:
    """prevented = sum(risk) over at-risk patients with a plan x avg reduction x effectiveness."""
    s = get_settings()
    window = Patient.discharge_date >= utcnow() - timedelta(days=30)
    stmt = select(Patient).where(window, Patient.current_tier.in_(("High", "Medium")))
    if department:
        stmt = stmt.where(Patient.department == department)
    pts = list(db.scalars(stmt))
    ivs: dict[int, list[Intervention]] = defaultdict(list)
    if pts:
        for i in db.scalars(select(Intervention).where(Intervention.patient_id.in_([p.id for p in pts]),
                                                       Intervention.status.in_(("planned", "active", "completed")))):
            ivs[i.patient_id].append(i)
    per_dept: dict[str, dict] = defaultdict(lambda: {"patients": 0, "prevented": 0.0, "cost": 0.0, "los": 0})
    for p in pts:
        plan = ivs.get(p.id)
        if not plan:
            continue
        keep = 1.0
        for i in plan:
            keep *= 1 - i.expected_risk_reduction * effectiveness
        d = per_dept[p.department]
        d["patients"] += 1
        d["prevented"] += (p.current_score or 0) * (1 - keep)
        d["cost"] += sum(i.cost for i in plan)
        d["los"] += p.time_in_hospital
    rows, tot_prev, tot_cost, tot_bed = [], 0.0, 0.0, 0.0
    for dept, d in sorted(per_dept.items()):
        avg_los = d["los"] / d["patients"] if d["patients"] else 0
        beds = d["prevented"] * max(avg_los, 4)
        avoided = d["prevented"] * s.avg_readmission_cost
        rows.append({"department": dept, "patients_with_plan": d["patients"],
                     "prevented_readmissions": round(d["prevented"], 2), "bed_days_saved": round(beds, 1),
                     "cost_avoided": round(avoided), "program_cost": round(d["cost"]),
                     "roi": round(avoided / d["cost"], 2) if d["cost"] else None})
        tot_prev += d["prevented"]; tot_cost += d["cost"]; tot_bed += beds
    avoided = tot_prev * s.avg_readmission_cost
    return {"effectiveness": effectiveness, "prevented_readmissions": round(tot_prev, 2),
            "bed_days_saved": round(tot_bed, 1), "cost_avoided": round(avoided),
            "program_cost": round(tot_cost), "net_savings": round(avoided - tot_cost),
            "roi": round(avoided / tot_cost, 2) if tot_cost else None, "by_department": rows,
            "assumptions": {"avg_readmission_cost": s.avg_readmission_cost,
                            "cost_per_bed_day": s.cost_per_bed_day}}


def equity(db: Session) -> dict:
    window = Patient.discharge_date >= utcnow() - timedelta(days=30)
    pts = list(db.scalars(select(Patient).where(window, Patient.current_tier.isnot(None))))
    covered_ids = set(db.scalars(select(Intervention.patient_id).where(
        Intervention.status.in_(("planned", "active", "completed")))))

    def age_band(a: str) -> str:
        try:
            lo = int(a.strip("[()] ").split("-")[0])
        except ValueError:
            return "Unknown"
        return "<50" if lo < 50 else "50-69" if lo < 70 else "70+"

    def stats(group: list[Patient]) -> dict:
        n = len(group)
        hi = sum(1 for p in group if p.current_tier == "High")
        risky = [p for p in group if p.current_tier in ("High", "Medium")]
        cov = sum(1 for p in risky if p.id in covered_ids)
        return {"n": n, "high_risk_rate": round(hi / n, 4) if n else 0,
                "coverage": round(cov / len(risky), 4) if risky else None, "at_risk": len(risky)}

    overall = stats(pts)
    out: dict[str, list] = {}
    for dim, key in (("gender", lambda p: p.gender), ("race", lambda p: p.race), ("age_band", lambda p: age_band(p.age))):
        groups: dict[str, list[Patient]] = defaultdict(list)
        for p in pts:
            groups[key(p)].append(p)
        rows = []
        for g, members in sorted(groups.items()):
            if len(members) < 20:
                continue
            s = stats(members)
            flags = []
            if s["coverage"] is not None and overall["coverage"] is not None and s["coverage"] < overall["coverage"] - 0.10:
                flags.append("Intervention coverage gap")
            if overall["high_risk_rate"] and s["high_risk_rate"] > 1.25 * overall["high_risk_rate"]:
                flags.append("Higher high-risk rate")
            rows.append({"group": g, **s, "flags": flags})
        out[dim] = rows
    model_fairness = {}
    if CARD_PATH.exists():
        import json
        model_fairness = json.loads(CARD_PATH.read_text())["metrics"].get("fairness", {})
    return {"overall": overall, "groups": out, "model_fairness": model_fairness}


def drivers(db: Session, tier: str = "High") -> list[dict]:
    window = Patient.discharge_date >= utcnow() - timedelta(days=30)
    c: Counter = Counter()
    n = 0
    for (drv,) in db.execute(select(Patient.current_drivers).where(window, Patient.current_tier == tier)):
        n += 1
        for d in drv or []:
            if d["direction"] == "up":
                c[d["feature"]] += 1
    return [{"feature": f, "patients": k, "share": round(k / n, 3) if n else 0} for f, k in c.most_common(10)]
