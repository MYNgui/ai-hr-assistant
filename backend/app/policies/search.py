import re

from sqlalchemy import select

from .encoder import embed
from .models import Passage, Policy


LEAVE_TYPES = {
    "annual leave": r"annual leave|vacation|年假",
    "medical leave": r"medical leave|sick (?:leave|days)|病假",
    "advanced leave": r"advanced? leave|预支假",
}
PERSONAL = r"my .*balance|days? (?:do I have|left)|how much .*do I have|余额|我还[有剩]"


def lookup(db, message: str):
    if re.search(PERSONAL + r"|\b(?:approve|reject)\b|批准|驳回|拒绝|draft|write .*email|check .*status|track .*status|写.*邮件|审批进度", message, re.I):
        return []
    if not db.scalar(select(Policy.id).limit(1)):
        return []
    # Bridge short Chinese leave names and English handbook headings.
    topics = [key for key, pattern in LEAVE_TYPES.items() if re.search(pattern, message, re.I)]
    query = " ".join([message, *(key for key in topics if key not in message.lower())])
    vector = embed([query], query=True)[0]
    distance = Passage.embedding.cosine_distance(vector)
    stmt = select(Policy.filename, Passage.number, Passage.page, Passage.text,
                  distance.label("distance")).join(Passage)
    if topics:
        # Avoid substituting another leave type even if the vectors are close.
        pattern = "|".join(LEAVE_TYPES[key] for key in topics)
        stmt = stmt.where(Passage.text.regexp_match(pattern, flags="i"))
    rows = db.execute(stmt.order_by(distance, Policy.id, Passage.number).limit(3)).all()
    return [dict(filename=r.filename, number=r.number, page=r.page, text=r.text)
            for r in rows if r.distance <= min(0.20, rows[0].distance + 0.018)]
