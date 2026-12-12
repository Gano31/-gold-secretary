# ข่าวด่วน (ยังไม่เสร็จ ดู docs/ROADMAP.md)

KEYWORDS = ("fed", "federal reserve", "inflation", "interest rate", "dollar", "treasury yield",
            "gold", "geopolitic", "war", "tariff", "powell")


def is_relevant(headline):
    text = headline.lower()
    return any(k in text for k in KEYWORDS)


def fetch_headlines():
    """TODO: เลือกแหล่งข่าว"""
    raise NotImplementedError("ยังไม่ได้เลือกแหล่งข่าว")


def summarize_with_llm(headline):
    """TODO: เลือก LLM"""
    raise NotImplementedError("ยังไม่ได้เลือก LLM")
