"""Read-only verification of an explicitly approved Facebook Login Instagram binding."""
import json
import re
import urllib.request
import urllib.error
from abenext_engage.channel_verify import GRAPH_VERSION,MAX_BODY

def verified_page(profile,page_id,opener):
    """Require a Page token whose /me and linked IG account match the approval."""
    try:
        if profile["channel"]!="instagram":
            return False
        account=profile["account"]
        token=profile["token"]
        if not all(isinstance(value,str) and re.fullmatch(r"[1-9][0-9]{0,31}",value) for value in (account,page_id)) or account==page_id:
            return False
        if not isinstance(token,str) or not re.fullmatch(r"[!-~]{8,900}",token):
            return False
        request=urllib.request.Request("https://graph.facebook.com/"+GRAPH_VERSION+"/me?fields=id,instagram_business_account",
            headers={"Authorization":"Bearer "+token,"Accept":"application/json","Accept-Encoding":"identity"},method="GET")
        with opener.open(request,timeout=10) as response:
            raw=response.read(MAX_BODY+1)
            if response.status!=200 or not raw or len(raw)>MAX_BODY:
                return False
            data=json.loads(raw)
        if not isinstance(data,dict) or data.get("error") or str(data.get("id"))!=page_id:
            return False
        linked=data.get("instagram_business_account")
        return isinstance(linked,dict) and str(linked.get("id"))==account
    except urllib.error.HTTPError as exc:
        exc.close()
        return False
    except Exception:
        return False
