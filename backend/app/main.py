from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from .config import settings
from .routers import auth, users, masters, inventory, sales, purchases, payments, expenses_income, accounting, misc, attachments

_docs = {} if not settings.is_production else {"docs_url": None, "redoc_url": None, "openapi_url": None}
app = FastAPI(title="BusinessFlow ERP API", version="2.3.0", description="Integrated ERP with double-entry accounting", **_docs)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Requested-With"],
)
_DOC_PATHS = ("/docs", "/redoc", "/openapi.json")

@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    if not request.url.path.startswith(_DOC_PATHS):
        resp.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    if settings.is_production:
        resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return resp

@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, exc: IntegrityError):
    return JSONResponse(status_code=409, content={"detail": "Data integrity conflict"})

@app.get("/api/v1/health")
def health(): return {"status": "ok", "environment": settings.environment}

for r in [auth.router, users.router, masters.router, masters.customers_router, masters.suppliers_router, inventory.router, sales.router, purchases.router, payments.router, expenses_income.router, accounting.router, misc.router, attachments.router]:
    app.include_router(r, prefix="/api/v1")
