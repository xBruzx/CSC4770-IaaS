from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
import uvicorn
import sys
from routes.vms import router as vm_router 

app = FastAPI(title="VM Manager")

#app knows where the css and javascript files are gonna be
app.mount("/static", StaticFiles(directory="static"), name="static")

#app knows where the html file is going to be
templates = Jinja2Templates(directory="templates")

#plugs in endpoints
app.include_router(vm_router)

#shoves the html template onto the web page and we're in there
@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"title": "IaaS"}
    )

#basic page just for testing purposes this will be replaced with the actual thing later
@app.get("/api-test", response_class=HTMLResponse)
async def api_test(request: Request):
    return templates.TemplateResponse(request=request, name="api_test.html")

#launches the app
if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    uvicorn.run("main:app", host="127.0.0.1", port=port, reload=True)