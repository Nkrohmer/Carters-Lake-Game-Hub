# ============================================================
# PROFANITY FILTER FOR 3-LETTER PLAYER NAMES
# Fully offline
# Letters that sound/look the same are folded together before
# comparing, so FUC / FUQ / FUK all become the same code, and
# AZZ / ASS, JIZ / JIS, CUM / KUM do too.
_FOLD = str.maketrans({"C": "K", "Q": "K", "Z": "S"})


def _canonical(text):
    letters = "".join(ch for ch in str(text).upper() if "A" <= ch <= "Z")
    return letters.translate(_FOLD)


# ------------------------------------------------------------
# BLOCKED CODES
# Write them naturally; C/Q/Z are folded automatically, so you
# do not need to list both FUC and FUK. Edit freely.
# ------------------------------------------------------------

_BLOCKED = """
    FUK FAK FUX FCK FKN FKU FKR PHK FOK
    WTF STF GTF FFS MFR MFK
    SHT SHI
    ASS ARS ARZ
    BCH BIH BTH
    DIK DCK DKS DIX DYK
    CUM CNT COK CLT
    SEX SXX SXS XXX
    PNS PRN PSS PIS
    TIT TTS TWT
    HOR HOE HOS WHR SLT
    VAG VJJ VGG
    JIZ JSM
    BJS
    FAP FAG FGT FGG
    NIG NGR NGA NGG
    NAZ NZI
    KKK KYK KYS
    CHK RTD
    RPE
    SUK SUX
    NUD
    GAY DIE
""".split()

_BLOCKED_SET = {_canonical(w) for w in _BLOCKED if len(w) == 3}

def is_name_blocked(code):
    """True if the 3-letter code looks like an explicit word."""

    canonical = _canonical(code)
    if not canonical:
        return False
    if canonical in _BLOCKED_SET:
        return True
    return False


def is_name_allowed(code):
    return not is_name_blocked(code)


def display_name(code, masked="***"):

    code = str(code or "---")
    return masked if is_name_blocked(code) else code
