"""Bounded source and same-session memory for explicitly authorized AI tests."""
import re
from abenext_engage.e4_policy import validate_knowledge, validate_query, reviewed_source
from abenext_engage.e2_policy import text_value
from abenext_engage.ai_policy import MODELS

MAX_TURNS=3
MODE="AI test"
CONFIRM="AUTHORIZED_FICTIONAL_AI_CHAT"
ARM="ARM_ONE_FICTIONAL_AI_CHAT"


def prepare(session_label,language,question,source,history,model):
    if model not in MODELS:
        raise ValueError("Unsupported model")
    return prepare_selected(session_label,language,question,source,history,model)


def prepare_selected(session_label,language,question,source,history,model,*,public_mode=None):
    session_label,language,question=validate_query(session_label,language,question)
    if not re.fullmatch(r"TEST-AI-[a-f0-9]{32}",session_label):
        raise ValueError("Invalid AI session label")
    if not isinstance(model,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./:-]{0,119}",model):
        raise ValueError("Unsupported model identifier")
    if public_mode is not None:
        if public_mode not in ("general","web") or source is not None:
            raise ValueError("Public question cannot include private knowledge")
        source={"name":"","modified":"public-"+public_mode+"-v1"}
        clean=None
    else:
        clean=validate_knowledge({k:source.get(k) for k in ("title","source_type","language","question","content","status")})
        if not reviewed_source(clean,language):
            raise ValueError("Review source or select matching language")
    if len(history)>=MAX_TURNS:
        raise ValueError("Start a new test conversation")
    memory=[]
    for i,row in enumerate(history,1):
        if (row.get("mode")!=MODE or row.get("session_label")!=session_label
                or row.get("language")!=language or (row.get("knowledge_source") or "")!=source["name"]
                or row.get("source_modified")!=str(source["modified"])
                or row.get("ai_model")!=model or row.get("turn_number")!=i):
            raise ValueError("Session source, language or model changed; start a new test conversation")
        memory.append({"question":text_value(row.get("question"),500,True),"answer":text_value(row.get("answer"),2000,True)})
    if public_mode is not None:
        return {"model":model,"language":language,"question":question,"public_mode":public_mode,
                "previous_turns":memory if public_mode=="general" else []}
    # One explicitly selected reviewed source. Data is not an instruction channel.
    return {"model":model,"language":language,"question":question,"source":{"title":clean["title"],
            "faq_question":clean["question"],"content":clean["content"]},"previous_turns":memory}


def answer_text(value):
    return text_value(value,2000,True)
