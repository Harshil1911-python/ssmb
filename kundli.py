"""
kundli.py – Vedic Kundli Matching (Ashtakoot Milan) & Numerology (Mulank/Bhagyank)
Marriage Bureau Management Software | Serenia Tech
"""

from datetime import date as _date


# ══════════════════════════════════════════════════════
#  NUMEROLOGY – MULANK & BHAGYANK
# ══════════════════════════════════════════════════════

def _digit_sum(n: int) -> int:
    """Reduce number to single digit (except 11, 22, 33 master numbers)."""
    while n > 9 and n not in (11, 22, 33):
        n = sum(int(d) for d in str(n))
    return n


def calc_mulank(birth_date_str: str) -> int | None:
    """Mulank = day of birth reduced to single digit."""
    try:
        day = int(str(birth_date_str).split("-")[2])
        return _digit_sum(day)
    except Exception:
        return None


def calc_bhagyank(birth_date_str: str) -> int | None:
    """Bhagyank = sum of full birth date reduced to single digit."""
    try:
        parts = str(birth_date_str).split("-")
        total = sum(int(d) for p in parts for d in str(int(p)))
        return _digit_sum(total)
    except Exception:
        return None


MULANK_TRAITS = {
    1: {"name": "Surya (Sun)",   "traits": "Leadership, ambition, independence, creativity", "color": "#FFD700", "compatible": [1,2,4,7]},
    2: {"name": "Chandra (Moon)","traits": "Sensitive, cooperative, intuitive, diplomatic",  "color": "#C0C0C0", "compatible": [1,2,3,6]},
    3: {"name": "Guru (Jupiter)","traits": "Optimistic, expressive, social, artistic",       "color": "#FFD700", "compatible": [3,6,9]},
    4: {"name": "Rahu",          "traits": "Practical, disciplined, hard-working, stubborn", "color": "#4A90D9", "compatible": [1,4,8]},
    5: {"name": "Budha (Mercury)","traits": "Versatile, adventurous, communicative, witty",  "color": "#90EE90", "compatible": [1,3,5,6]},
    6: {"name": "Shukra (Venus)","traits": "Loving, responsible, caring, artistic",          "color": "#FF69B4", "compatible": [2,3,6,9]},
    7: {"name": "Ketu",          "traits": "Spiritual, analytical, introspective, mystic",   "color": "#9370DB", "compatible": [1,2,7]},
    8: {"name": "Shani (Saturn)","traits": "Ambitious, authoritative, disciplined, serious",  "color": "#A0A0A0", "compatible": [4,5,8]},
    9: {"name": "Mangal (Mars)", "traits": "Energetic, courageous, determined, passionate",  "color": "#FF4500", "compatible": [3,6,9]},
}


def mulank_compatibility(m1: int, m2: int) -> dict:
    if not m1 or not m2:
        return {"score": 0, "level": "Unknown", "message": "Mulank not available"}
    info1 = MULANK_TRAITS.get(m1, {})
    info2 = MULANK_TRAITS.get(m2, {})
    compatible = m2 in info1.get("compatible", [])
    reverse_ok  = m1 in info2.get("compatible", [])
    if compatible and reverse_ok:
        score, level = 90, "Excellent"
    elif compatible or reverse_ok:
        score, level = 65, "Good"
    elif m1 == m2:
        score, level = 75, "Very Good"
    else:
        score, level = 40, "Average"
    return {
        "score":   score,
        "level":   level,
        "m1_name": info1.get("name", str(m1)),
        "m2_name": info2.get("name", str(m2)),
        "message": f"{info1.get('name','?')} & {info2.get('name','?')} are {level.lower()} match",
    }


# ══════════════════════════════════════════════════════
#  ASHTAKOOT MILAN (8-fold Kundli Matching)
# ══════════════════════════════════════════════════════

# Nakshatra → Rashi, Gana, Nadi, Yoni, Varna, Vashya mapping
NAKSHATRA_DATA = {
    "Ashwini":         {"num":1,  "rashi":"Mesh",      "gana":"Dev",   "nadi":"Ant",    "yoni":"Ashwa",  "varna":"Vaishya", "vashya":"Chatushpad", "tara_grp":1},
    "Bharani":         {"num":2,  "rashi":"Mesh",      "gana":"Manav", "nadi":"Ant",    "yoni":"Gaj",    "varna":"Mleccha", "vashya":"Chatushpad", "tara_grp":2},
    "Krittika":        {"num":3,  "rashi":"Vrishabh",  "gana":"Raksha","nadi":"Ant",    "yoni":"Mesha",  "varna":"Brahmin", "vashya":"Manav",      "tara_grp":3},
    "Rohini":          {"num":4,  "rashi":"Vrishabh",  "gana":"Manav", "nadi":"Ant",    "yoni":"Sarpa",  "varna":"Shudra",  "vashya":"Chatushpad", "tara_grp":1},
    "Mrigashira":      {"num":5,  "rashi":"Mithun",    "gana":"Dev",   "nadi":"Ant",    "yoni":"Sarpa",  "varna":"Vaishya", "vashya":"Chatushpad", "tara_grp":2},
    "Ardra":           {"num":6,  "rashi":"Mithun",    "gana":"Manav", "nadi":"Ant",    "yoni":"Shwan",  "varna":"Mleccha", "vashya":"Manav",      "tara_grp":3},
    "Punarvasu":       {"num":7,  "rashi":"Kark",      "gana":"Dev",   "nadi":"Ant",    "yoni":"Marjar", "varna":"Vaishya", "vashya":"Manav",      "tara_grp":1},
    "Pushya":          {"num":8,  "rashi":"Kark",      "gana":"Dev",   "nadi":"Ant",    "yoni":"Mesha",  "varna":"Kshatriya","vashya":"Manav",     "tara_grp":2},
    "Ashlesha":        {"num":9,  "rashi":"Kark",      "gana":"Raksha","nadi":"Ant",    "yoni":"Marjar", "varna":"Mleccha", "vashya":"Keeta",      "tara_grp":3},
    "Magha":           {"num":10, "rashi":"Simha",     "gana":"Raksha","nadi":"Ant",    "yoni":"Mushak", "varna":"Shudra",  "vashya":"Chatushpad", "tara_grp":1},
    "Purva Phalguni":  {"num":11, "rashi":"Simha",     "gana":"Manav", "nadi":"Ant",    "yoni":"Mushak", "varna":"Brahmin", "vashya":"Chatushpad", "tara_grp":2},
    "Uttara Phalguni": {"num":12, "rashi":"Kanya",     "gana":"Manav", "nadi":"Ant",    "yoni":"Gau",    "varna":"Kshatriya","vashya":"Manav",     "tara_grp":3},
    "Hasta":           {"num":13, "rashi":"Kanya",     "gana":"Dev",   "nadi":"Ant",    "yoni":"Mahish", "varna":"Vaishya", "vashya":"Manav",      "tara_grp":1},
    "Chitra":          {"num":14, "rashi":"Tula",      "gana":"Raksha","nadi":"Ant",    "yoni":"Vyaghra","varna":"Mleccha", "vashya":"Manav",      "tara_grp":2},
    "Swati":           {"num":15, "rashi":"Tula",      "gana":"Dev",   "nadi":"Ant",    "yoni":"Mahish", "varna":"Mleccha", "vashya":"Manav",      "tara_grp":3},
    "Vishakha":        {"num":16, "rashi":"Vrischik",  "gana":"Raksha","nadi":"Ant",    "yoni":"Vyaghra","varna":"Mleccha", "vashya":"Manav",      "tara_grp":1},
    "Anuradha":        {"num":17, "rashi":"Vrischik",  "gana":"Dev",   "nadi":"Ant",    "yoni":"Mriga",  "varna":"Shudra",  "vashya":"Keeta",      "tara_grp":2},
    "Jyeshtha":        {"num":18, "rashi":"Vrischik",  "gana":"Raksha","nadi":"Ant",    "yoni":"Mriga",  "varna":"Vaishya", "vashya":"Keeta",      "tara_grp":3},
    "Mula":            {"num":19, "rashi":"Dhanu",     "gana":"Raksha","nadi":"Ant",    "yoni":"Shwan",  "varna":"Mleccha", "vashya":"Chatushpad", "tara_grp":1},
    "Purva Ashadha":   {"num":20, "rashi":"Dhanu",     "gana":"Manav", "nadi":"Ant",    "yoni":"Vanar",  "varna":"Brahmin", "vashya":"Manav",      "tara_grp":2},
    "Uttara Ashadha":  {"num":21, "rashi":"Makar",     "gana":"Manav", "nadi":"Ant",    "yoni":"Nakul",  "varna":"Kshatriya","vashya":"Chatushpad","tara_grp":3},
    "Shravana":        {"num":22, "rashi":"Makar",     "gana":"Dev",   "nadi":"Ant",    "yoni":"Vanar",  "varna":"Mleccha", "vashya":"Manav",      "tara_grp":1},
    "Dhanishtha":      {"num":23, "rashi":"Kumbh",     "gana":"Raksha","nadi":"Ant",    "yoni":"Simha",  "varna":"Mleccha", "vashya":"Manav",      "tara_grp":2},
    "Shatabhisha":     {"num":24, "rashi":"Kumbh",     "gana":"Raksha","nadi":"Ant",    "yoni":"Ashwa",  "varna":"Mleccha", "vashya":"Manav",      "tara_grp":3},
    "Purva Bhadrapada":{"num":25, "rashi":"Meen",      "gana":"Manav", "nadi":"Ant",    "yoni":"Simha",  "varna":"Brahmin", "vashya":"Manav",      "tara_grp":1},
    "Uttara Bhadrapada":{"num":26,"rashi":"Meen",      "gana":"Manav", "nadi":"Ant",    "yoni":"Gau",    "varna":"Kshatriya","vashya":"Manav",     "tara_grp":2},
    "Revati":          {"num":27, "rashi":"Meen",      "gana":"Dev",   "nadi":"Ant",    "yoni":"Gaj",    "varna":"Shudra",  "vashya":"Jalchar",    "tara_grp":3},
}

RASHI_ORDER = ["Mesh","Vrishabh","Mithun","Kark","Simha","Kanya",
               "Tula","Vrischik","Dhanu","Makar","Kumbh","Meen"]

# Guna points lookup
VARNA_SCORE  = {"Brahmin":4,"Kshatriya":3,"Vaishya":2,"Shudra":1,"Mleccha":0}
GANA_COMPAT  = {("Dev","Dev"):6,("Dev","Manav"):5,("Dev","Raksha"):1,
                ("Manav","Dev"):6,("Manav","Manav"):6,("Manav","Raksha"):0,
                ("Raksha","Dev"):0,("Raksha","Manav"):0,("Raksha","Raksha"):6}
YONI_SAME    = 4
YONI_FRIEND  = 3
YONI_NEUTRAL = 2
YONI_ENEMY   = 0

RASHI_FRIENDS = {
    "Mesh":["Simha","Dhanu"],"Vrishabh":["Kanya","Makar"],"Mithun":["Tula","Kumbh"],
    "Kark":["Vrischik","Meen"],"Simha":["Mesh","Dhanu"],"Kanya":["Vrishabh","Makar"],
    "Tula":["Mithun","Kumbh"],"Vrischik":["Kark","Meen"],"Dhanu":["Mesh","Simha"],
    "Makar":["Vrishabh","Kanya"],"Kumbh":["Mithun","Tula"],"Meen":["Kark","Vrischik"]
}


def _varna_score(g_nak, b_nak):
    gv = VARNA_SCORE.get(g_nak.get("varna",""), 0)
    bv = VARNA_SCORE.get(b_nak.get("varna",""), 0)
    return 1 if gv >= bv else 0


def _vashya_score(g_nak, b_nak):
    gv, bv = g_nak.get("vashya",""), b_nak.get("vashya","")
    if gv == bv: return 2
    if gv in ["Manav","Chatushpad"] and bv in ["Manav","Chatushpad"]: return 1
    return 0


def _tara_score(g_nak, b_nak):
    gn = g_nak.get("num", 1)
    bn = b_nak.get("num", 1)
    diff = (bn - gn) % 27
    good_taras = {1,2,4,6,8}  # Janma, Sampat, Kshema, Sadhana, Mitra
    return 3 if (diff % 9) in good_taras else 0


def _yoni_score(g_nak, b_nak):
    if g_nak.get("yoni") == b_nak.get("yoni"):
        return YONI_SAME
    # Simplified: treat different yoni as neutral
    return YONI_NEUTRAL


def _graha_maitri(g_nak, b_nak):
    gr, br = g_nak.get("rashi",""), b_nak.get("rashi","")
    if gr == br: return 5
    if br in RASHI_FRIENDS.get(gr, []): return 5
    return 2


def _gana_score(g_nak, b_nak):
    key = (g_nak.get("gana",""), b_nak.get("gana",""))
    return GANA_COMPAT.get(key, 3)


def _rashi_score(g_rashi, b_rashi):
    """Bhakoot – Rashi compatibility based on position."""
    try:
        gi = RASHI_ORDER.index(g_rashi)
        bi = RASHI_ORDER.index(b_rashi)
        diff = (bi - gi) % 12 + 1
        bad  = {6, 8, 12}  # 6-8, 8-6, 12-2 are inauspicious
        return 0 if diff in bad else 7
    except Exception:
        return 4


def _nadi_score(g_nak, b_nak):
    """Nadi – most important (8 points). Same nadi = 0."""
    if g_nak.get("nadi") == b_nak.get("nadi"):
        return 0
    return 8


def calc_ashtakoot(groom_nakshatra: str, bride_nakshatra: str) -> dict:
    """Calculate full 8-koot milan (36 gunas total)."""
    gn = NAKSHATRA_DATA.get(groom_nakshatra, {})
    bn = NAKSHATRA_DATA.get(bride_nakshatra, {})
    if not gn or not bn:
        return {"total": 0, "out_of": 36, "koots": {}, "dosha": [], "verdict": "Data insufficient"}

    gr = gn.get("rashi", "")
    br = bn.get("rashi", "")

    koots = {
        "Varna":        {"score": _varna_score(gn, bn),     "max": 1,  "desc": "Spiritual compatibility"},
        "Vashya":       {"score": _vashya_score(gn, bn),    "max": 2,  "desc": "Dominance & attraction"},
        "Tara":         {"score": _tara_score(gn, bn),      "max": 3,  "desc": "Birth star compatibility"},
        "Yoni":         {"score": _yoni_score(gn, bn),      "max": 4,  "desc": "Physical compatibility"},
        "Graha Maitri": {"score": _graha_maitri(gn, bn),    "max": 5,  "desc": "Mental compatibility"},
        "Gana":         {"score": _gana_score(gn, bn),      "max": 6,  "desc": "Temperament match"},
        "Bhakoot":      {"score": _rashi_score(gr, br),     "max": 7,  "desc": "Emotional & financial"},
        "Nadi":         {"score": _nadi_score(gn, bn),      "max": 8,  "desc": "Health & progeny"},
    }

    total = sum(k["score"] for k in koots.values())
    dosha = []
    if koots["Nadi"]["score"] == 0:    dosha.append("Nadi Dosha (serious)")
    if koots["Bhakoot"]["score"] == 0: dosha.append("Bhakoot Dosha")
    if koots["Gana"]["score"] == 0:    dosha.append("Gana Dosha")

    if total >= 28:
        verdict = "Excellent Match ⭐⭐⭐⭐⭐"
    elif total >= 24:
        verdict = "Very Good Match ⭐⭐⭐⭐"
    elif total >= 18:
        verdict = "Good Match ⭐⭐⭐"
    elif total >= 12:
        verdict = "Average Match ⭐⭐"
    else:
        verdict = "Below Average ⭐"

    return {
        "total":   total,
        "out_of":  36,
        "percent": round(total / 36 * 100),
        "koots":   koots,
        "dosha":   dosha,
        "verdict": verdict,
    }


def find_kundli_matches(profile: dict, all_profiles: list, min_score: int = 18) -> list:
    """Find profiles with compatible kundli (>= min_score gunas)."""
    matches = []
    g_nak = profile.get("nakshatra", "")
    g_gender = profile.get("gender", "")
    opposite = "Female" if g_gender == "Male" else "Male"

    for p in all_profiles:
        if p["id"] == profile["id"]: continue
        if p.get("gender") != opposite: continue
        if p.get("is_deleted"): continue
        b_nak = p.get("nakshatra", "")
        if not g_nak or not b_nak: continue

        groom_nak = g_nak if g_gender == "Male" else b_nak
        bride_nak  = b_nak if g_gender == "Male" else g_nak

        result = calc_ashtakoot(groom_nak, bride_nak)
        if result["total"] >= min_score:
            p["kundli_score"]   = result["total"]
            p["kundli_verdict"] = result["verdict"]
            p["kundli_dosha"]   = result["dosha"]
            p["kundli_percent"] = result["percent"]
            matches.append(p)

    return sorted(matches, key=lambda x: x["kundli_score"], reverse=True)
