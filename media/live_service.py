"""Operator-started loopback service, locked deployment mode only.
No secret export, provider adapter or production entitlement in this entrypoint."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from abenext_engage import __version__
from abenext_engage.live_call_ledger import Ledger
from abenext_engage.live_media_service import create_app
from abenext_engage.live_runtime_policy import locked_health,port,site_name

async def locked_route():
    raise PermissionError("Approved production entitlement and activation not installed")

def no_provider(*args,**kwargs):
    raise PermissionError("Locked deployment cannot contact providers")

def application(private,site):
    from starlette.responses import JSONResponse
    from starlette.routing import Route
    app=create_app(Ledger(private),locked_route,no_provider,no_provider)
    async def health(request):
        return JSONResponse(locked_health(site,__version__),headers={"Cache-Control":"no-store"})
    # Replace generic media liveness response with an explicit locked-mode identity.
    app.router.routes=[Route("/engage-live/health",health)]+[
        route for route in app.router.routes if route.path!="/engage-live/health"]
    return app

def main():
    import uvicorn
    p=argparse.ArgumentParser()
    p.add_argument("--site",required=True)
    p.add_argument("--private",type=Path,required=True)
    p.add_argument("--port",type=int,required=True)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--locked",action="store_true")
    mode.add_argument("--production",action="store_true")
    p.add_argument("--standby",action="store_true",help="Explicit local-owner dormant listener; authorization still required")
    p.add_argument("--central-standby",action="store_true",help="Dormant central-only listener; signed authorization required for dispatch")
    a=p.parse_args()
    if a.central_standby and (not a.production or a.standby):p.error("Central standby requires production mode only")
    if a.standby and (not a.production or a.site!="abenext.com"):p.error("Standby is limited to the owner installation")
    site_name(a.site);port(a.port)
    if a.private.is_symlink() or not a.private.is_dir() or a.private.name!="private" or a.private.parent.name!=a.site:
        raise ValueError("Expected exact site private directory")
    if a.production:
        import asyncio
        from live_production import serve
        asyncio.run(serve(a.private.resolve(),a.site,a.port,standby=a.standby,central_standby=a.central_standby))
        return
    uvicorn.run(application(a.private,a.site),host="127.0.0.1",port=a.port,workers=1,
                proxy_headers=False,access_log=False,log_level="warning",
                ws_max_size=65536,timeout_graceful_shutdown=10)

if __name__=="__main__":
    main()
