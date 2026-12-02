from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
import uvicorn
import sys
from routes.vms import router as vm_router 
from services.hypervisor import HypervisorError

app = FastAPI(title="VM Manager")

#app knows where the css and javascript files are gonna be
app.mount("/static", StaticFiles(directory="static"), name="static")

#app knows where the html file is going to be
templates = Jinja2Templates(directory="templates")

#plugs in endpoints
app.include_router(vm_router)

#if a VM operation fails, send JSON error
@app.exception_handler(HypervisorError)
async def hypervisor_error(request: Request, exc: HypervisorError):
    return JSONResponse(status_code=500, content={"detail": str(exc)})

#shoves the html template onto the web page and we're in there
@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"title": "IaaS"}
    )

#launches the app
if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)
