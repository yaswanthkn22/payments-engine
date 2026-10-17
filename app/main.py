import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, JSONResponse
from app.core.config import settings
from app.core.database import init_db
from app.controllers import (
    app_router,
    plan_router,
    payment_router,
    webhook_router,
    entitlement_router,
    admin_auth_router,
    admin_router
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: initialize database tables for local SQLite development
    try:
        await init_db()
    except Exception:
        # In Cloudflare Workers or serverless environments, schema is managed via Wrangler
        pass
    yield

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description="Multi-Tenant, Multi-Gateway Payment Orchestration Engine (Razorpay, Stripe, PayPal)",
    lifespan=lifespan
)

# Enable CORS for cross-origin frontend calls
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    Transforms Pydantic validation errors into clean, readable text responses
    so frontends and API consumers receive actionable messages instead of raw AST traces.
    """
    errors = exc.errors()
    clean_messages = []
    for err in errors:
        msg = err.get("msg", "")
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, "):]
        loc_parts = [str(l) for l in err.get("loc", []) if l not in ("body",)]
        loc = " -> ".join(loc_parts)
        if loc and not msg.startswith("Input should be a valid list"):
            clean_messages.append(f"{loc}: {msg}" if loc else msg)
        elif not loc:
            clean_messages.append(msg)

    # Filter out union noise if we have more specific errors
    if len(clean_messages) > 1:
        filtered = [m for m in clean_messages if "Input should be a valid list" not in m]
        if filtered:
            clean_messages = filtered

    detail = "; ".join(clean_messages) if clean_messages else "Request validation failed."
    return JSONResponse(status_code=422, content={"detail": detail, "errors": errors})

# Register Controller Routers
app.include_router(admin_auth_router)
app.include_router(admin_router)
app.include_router(app_router)
app.include_router(plan_router)
app.include_router(payment_router)
app.include_router(webhook_router)
app.include_router(entitlement_router)

# Mount Static Files for Admin Dashboard
static_admin_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "admin")
if os.path.exists(static_admin_dir):
    app.mount("/admin", StaticFiles(directory=static_admin_dir, html=True), name="admin")

@app.get("/", tags=["Health Check"])
async def root(request: Request):
    accept = request.headers.get("accept", "")
    if "text/html" in accept:
        return RedirectResponse(url="/admin")
    return {
        "status": "online",
        "service": settings.PROJECT_NAME,
        "docs_url": "/docs"
    }


# Cloudflare Python Workers ASGI Entrypoint
try:
    from workers import asgi
    default = asgi.entrypoint(app)
except ImportError:
    default = None

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
