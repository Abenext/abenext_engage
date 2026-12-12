"""Deterministic offline retrieval; no model, file parser, network, or executable content."""
import json
import re
import unicodedata
from abenext_engage.e2_policy import text_value

KNOWLEDGE_FIELDS = ("title", "source_type", "language", "question", "content", "status")
SOURCE_TYPES = ("FAQ", "Document Text", "Company Profile", "Products & Services", "Software Documentation", "Website Reference", "Business Policies", "Technical Support")
LANGUAGES = ("English", "Urdu", "English + Urdu")
NO_MATCH = "No matching reviewed knowledge found. Add or review a relevant FAQ or document text."
AMBIGUOUS = "Multiple reviewed FAQs match. Resolve the duplicate questions in Knowledge Base."


def validate_knowledge(values):
    if not isinstance(values, dict) or set(values) - set(KNOWLEDGE_FIELDS):
        raise ValueError("Invalid knowledge fields")
    kind, language, status = (values.get(key) for key in ("source_type", "language", "status"))
    if kind not in SOURCE_TYPES or language not in LANGUAGES or status not in ("Draft", "Ready", "Ready for Preview", "Archived"):
        raise ValueError("Invalid knowledge selection")
    return {
        "title": text_value(values.get("title"), 100, True),
        "source_type": kind, "language": language, "status": status,
        "question": text_value(values.get("question"), 500, True) if kind == "FAQ" else "",
        "content": text_value(values.get("content"), 2000 if kind == "FAQ" else 12000, True),
    }


def validate_query(session_label, language, question):
    label = text_value(session_label, 100, True)
    if language not in LANGUAGES:
        raise ValueError("Invalid language")
    return label, language, text_value(question, 500, True)


def normalized(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().strip().rstrip("?؟.!").split())


def words(value):
    return set(re.findall(r"[^\W_]+", normalized(value), re.UNICODE))


def reviewed_source(row, language):
    """One shared eligibility rule for all knowledge consumers."""
    return (language in LANGUAGES and row.get("status") in ("Ready", "Ready for Preview")
            and row.get("source_type") in SOURCE_TYPES
            and row.get("language") in LANGUAGES
            and (language == "English + Urdu" or row.get("language") in (language, "English + Urdu")))


def reply(question, language, sources):
    """Match reviewed FAQ exactly, else return verbatim matching document paragraph.
    Ambiguous FAQs fail closed. Never invent an answer or interpret source text as instructions.
    """
    eligible = [row for row in sources if reviewed_source(row, language)]
    faq_rows = [row for row in eligible if row.get("source_type") == "FAQ"]
    matches = [row for row in faq_rows if normalized(row.get("question") or "") == normalized(question)]
    def result(answer, status, source=None):
        source = source or {}
        return {"answer": answer, "match_status": status, "knowledge_source": source.get("name") or "",
                "source_title": source.get("title") or "", "source_modified": str(source.get("modified") or ""),
                "mode": "Offline retrieval"}
    if len(matches) > 1:
        return result(AMBIGUOUS, "Ambiguous FAQ")
    if len(matches) == 1:
        return result(matches[0]["content"], "FAQ match", matches[0])

    # Production FAQ matching: allow short natural queries such as
    # "office time" to match "What are your office timings?" without AI.
    stop={"a","an","the","is","are","am","what","when","where","who","why","how","your","our","my","do","does","did","please"}
    aliases={"timing":"time","timings":"time","hours":"time","hour":"time"}
    def faq_terms(value):
        return {aliases.get(token,token) for token in words(value) if token not in stop}
    query_terms=faq_terms(question)
    fuzzy=[]
    if query_terms:
        for row in faq_rows:
            source_terms=faq_terms(row.get("question") or "")
            if query_terms <= source_terms:
                fuzzy.append(row)
    if len(fuzzy) == 1:
        return result(fuzzy[0]["content"], "FAQ match", fuzzy[0])
    if len(fuzzy) > 1:
        return result(AMBIGUOUS, "Ambiguous FAQ")

    query_words = words(question)
    # Require every query token to occur in the same paragraph. Strict by design.
    if not query_words:
        return result(NO_MATCH, "No match")
    candidates = []
    for row in eligible:
        if row.get("source_type") not in SOURCE_TYPES or row.get("source_type") == "FAQ":
            continue
        for paragraph in re.split(r"\n\s*\n", row.get("content") or ""):
            paragraph = paragraph.strip()
            if paragraph and query_words <= words(paragraph):
                candidates.append((len(paragraph), str(row.get("name") or ""), paragraph, row))
    if candidates:
        _, _, paragraph, row = min(candidates, key=lambda item: item[:3])
        # Excerpt is literal, not an AI summary; truncation is explicitly marked.
        excerpt = paragraph[:1000] + ("\n[Excerpt truncated]" if len(paragraph) > 1000 else "")
        return result(excerpt, "Document excerpt", row)
    return result(NO_MATCH, "No match")


# Limit the private broker payload, not a client plan or number of records.
# Never silently omit approved entries and then claim complete coverage.
LIVE_CONTEXT_BYTES=16000

def live_context(sources,language):
    if language not in LANGUAGES:
        raise ValueError("Invalid knowledge language")
    entries=[]
    size=2
    for row in sources:
        if not reviewed_source(row,language):
            continue
        clean=validate_knowledge({k:row.get(k) for k in KNOWLEDGE_FIELDS})
        entry={k:clean[k] for k in ("title","source_type","language","question","content")}
        encoded=json.dumps(entry,ensure_ascii=False,separators=(",",":"),sort_keys=True)
        size+=len(encoded.encode("utf-8"))+1
        if size>LIVE_CONTEXT_BYTES:
            raise ValueError("Reviewed live knowledge exceeds context capacity")
        entries.append(encoded)
    return "["+",".join(sorted(entries))+"]"
