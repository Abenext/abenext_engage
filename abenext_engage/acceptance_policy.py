"""Development inventory; never infer actual acceptance from source code."""
import ast
from pathlib import Path

PHASES=(
    (1,"Database integration","Database rollback verification","Clean v15/v16 install and recovery"),
    (2,"Voice providers","Protected credentials and multiple account-read adapters","Real authorized provider verification and other adapters"),
    (3,"AI configuration","Model and voice configuration","Actual provider session"),
    (4,"Voice Studio","Local microphone and scripted playback","Browser and audio quality verification"),
    (5,"Speech-to-speech","Bounded isolated relay","Live latency, full-duplex and interruption acceptance"),
    (6,"Telephone history","Inbound/outbound isolated proof, private artifacts and review linkage","Authorized call, recording and retention verification"),
    (7,"Automation","Persisted simulation and retry","Worker verification and actual delivery adapter"),
    (8,"Chat and knowledge","Reviewed context, signed channel payload parser and durable fictional exchanges","PDF parser and live chat validation"),
    (9,"Usage and billing","Partial usage and cost scenarios","Reconciliation and approved Server billing contract"),
    (10,"Customer onboarding","Administrator boundaries and setup checklist","Approved signup, portal, entitlement and tenant isolation verification"),
)


def phases():
    return [{"phase":n,"title":t,"developed":d,"remaining":r} for n,t,d,r in PHASES]


def endpoints(root):
    result=[]
    for path in sorted(Path(root).glob("*.py")):
        for node in ast.parse(path.read_text()).body:
            if not isinstance(node,ast.FunctionDef):
                continue
            for dec in node.decorator_list:
                if not (isinstance(dec,ast.Call) and isinstance(dec.func,ast.Attribute)
                        and isinstance(dec.func.value,ast.Name) and dec.func.value.id=="frappe"
                        and dec.func.attr=="whitelist"):
                    continue
                kw={k.arg:ast.literal_eval(k.value) for k in dec.keywords}
                if dec.args or set(kw)-{"methods","allow_guest"} or kw.get("allow_guest",False) is not False or kw.get("methods") not in (["GET"],["POST"]):
                    raise RuntimeError("Unexpected whitelist policy: "+path.stem+"."+node.name)
                result.append((path.stem,node.name,kw["methods"][0]))
    if not result:
        raise RuntimeError("No API inventory found")
    return result
