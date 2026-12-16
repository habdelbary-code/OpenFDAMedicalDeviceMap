"""Read-only web API and static front-end, served from one origin (decision D1).

    uvicorn device_map.api:app --reload

The app never calls openFDA and never needs the API key: it reads only the database built
by `python -m device_map.load`.
"""

import logging
from collections.abc import Iterator
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated, Literal

import sqlalchemy as sa
from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from device_map import db, queries, settings

logger = logging.getLogger("device_map.api")

STATIC_DIR = settings.PROJECT_ROOT / "static"
ACCESSGUDID = "https://accessgudid.nlm.nih.gov/devices/{di}"
CACHE_CONTROL = "public, max-age=3600"  # data changes only when the image is rebuilt
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
    "img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'"
)
# Sent on every response. Browsers ignore HSTS over plain HTTP, so local runs are unaffected;
# on Cloud Run it stops a later visit being downgraded to HTTP. The page uses no camera,
# microphone, location or payment features, so it asks the browser to refuse them.
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Strict-Transport-Security": "max-age=31536000",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}
# FastAPI's documentation pages load their scripts and styles from a CDN.
NO_CSP_PATHS = ("/docs", "/redoc", "/openapi.json")

Code = Annotated[str, Path(pattern=r"^[A-Z]{3}$", description="FDA product code, e.g. FYA")]


# --- Response models: only these fields leave the server -----------------------------


class CodeSummary(BaseModel):
    code: str
    name: str
    family: str
    role: str
    total: int
    single_use: int
    not_labelled: int
    not_stated: int
    kits: int
    companies: int
    companies_not_labelled: int
    single_use_share: float | None  # null when single_use + not_labelled is zero


class ProductCodeList(BaseModel):
    data_as_of: str | None
    product_codes: list[CodeSummary]


class ProductCodeDetail(BaseModel):
    data_as_of: str | None
    summary: CodeSummary
    family_codes: list[str]  # other codes in the same family


class ExampleProduct(BaseModel):
    brand_name: str | None
    company_name: str | None
    example_di: str
    records: int
    accessgudid_url: str


class ExampleList(BaseModel):
    code: str
    data_as_of: str | None
    label: str
    total_groups: int
    items: list[ExampleProduct]


class CompanyCounts(BaseModel):
    company_name: str | None
    records: int
    single_use: int
    not_labelled: int
    not_stated: int


class CompanyList(BaseModel):
    code: str
    data_as_of: str | None
    total_companies: int
    items: list[CompanyCounts]


class DeviceRecord(BaseModel):
    di: str
    brand_name: str | None
    company_name: str | None
    version_or_model_number: str | None
    is_single_use: bool | None  # null means not stated, never false (D5)
    is_sterile: bool | None
    is_sterilization_prior_use: bool | None
    is_kit: bool
    publish_date: date | None
    accessgudid_url: str


class RecordList(BaseModel):
    code: str
    data_as_of: str | None
    total: int  # records matching the filter
    page: int
    per_page: int
    items: list[DeviceRecord]


def to_model(row: queries.CodeSummary) -> CodeSummary:
    fields = {name: getattr(row, name) for name in CodeSummary.model_fields}
    return CodeSummary(**fields)


# --- App -----------------------------------------------------------------------------


def create_app(engine: Engine | None = None) -> FastAPI:
    """Build the app. Tests pass their own engine; otherwise DATABASE_URL is used."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = engine or db.make_engine()
        yield
        if engine is None:
            app.state.engine.dispose()

    app = FastAPI(
        title="Single-Use Device Map API",
        description=(
            "Counts of US medical device records labelled single-use, by FDA product code, "
            "from openFDA UDI data. Records on the market only. Not labelled single-use "
            "does not mean reusable."
        ),
        version="1.0",
        lifespan=lifespan,
    )
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        path = request.url.path
        response.headers.update(SECURITY_HEADERS)
        if not path.startswith(NO_CSP_PATHS):
            response.headers["Content-Security-Policy"] = CSP
        if path.startswith("/api/") and response.status_code == 200:
            response.headers["Cache-Control"] = CACHE_CONTROL
        return response

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        # Details go to the server log only; the client learns nothing about the database.
        logger.exception("Database error on %s", request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})

    def connection(request: Request) -> Iterator[Connection]:
        with request.app.state.engine.connect() as conn:
            yield conn

    Conn = Annotated[Connection, Depends(connection)]

    def find(conn: Connection, code: str) -> tuple[queries.CodeSummary, list]:
        rows = queries.summary(conn)
        match = next((r for r in rows if r.code == code), None)
        if match is None:
            raise HTTPException(status_code=404, detail=f"Product code {code} is not in the study.")
        return match, rows

    @app.get("/api/product-codes", response_model=ProductCodeList)
    def list_product_codes(conn: Conn) -> ProductCodeList:
        """Every studied product code with its single-use figures."""
        rows = queries.summary(conn)
        return ProductCodeList(
            data_as_of=queries.last_updated(conn), product_codes=[to_model(r) for r in rows]
        )

    @app.get("/api/product-codes/{code}", response_model=ProductCodeDetail)
    def get_product_code(code: Code, conn: Conn) -> ProductCodeDetail:
        """One product code, and the other codes in its family."""
        match, rows = find(conn, code)
        family = [r.code for r in rows if r.family == match.family and r.code != code]
        return ProductCodeDetail(
            data_as_of=queries.last_updated(conn), summary=to_model(match), family_codes=family
        )

    @app.get("/api/product-codes/{code}/examples", response_model=ExampleList)
    def get_examples(
        code: Code, conn: Conn, limit: Annotated[int, Query(ge=1, le=100)] = 20
    ) -> ExampleList:
        """Products on the market that are not labelled single-use, one per brand and
        company. Not labelled single-use does not show that a product can be reused."""
        find(conn, code)
        items, total_groups = queries.examples(conn, code, single_use=False, limit=limit)
        return ExampleList(
            code=code,
            data_as_of=queries.last_updated(conn),
            label="Not labelled single-use",
            total_groups=total_groups,
            items=[
                ExampleProduct(
                    brand_name=i.brand_name,
                    company_name=i.company_name,
                    example_di=i.example_di,
                    records=i.records,
                    accessgudid_url=ACCESSGUDID.format(di=i.example_di),
                )
                for i in items
            ],
        )

    @app.get("/api/product-codes/{code}/companies", response_model=CompanyList)
    def get_companies(
        code: Code, conn: Conn, limit: Annotated[int, Query(ge=1, le=100)] = 10
    ) -> CompanyList:
        """Companies with the most records on the market for this code."""
        find(conn, code)
        items, total = queries.companies(conn, code, limit=limit)
        return CompanyList(
            code=code,
            data_as_of=queries.last_updated(conn),
            total_companies=total,
            items=[CompanyCounts(**vars(i)) for i in items],
        )

    @app.get("/api/product-codes/{code}/records", response_model=RecordList)
    def get_records(
        code: Code,
        conn: Conn,
        q: Annotated[
            str | None, Query(max_length=100, description="Brand, company, model or DI")
        ] = None,
        label: Literal["single_use", "not_labelled", "not_stated"] | None = None,
        kit: bool | None = None,
        company: Annotated[str | None, Query(max_length=300)] = None,
        published_from: date | None = None,
        published_to: date | None = None,
        sort: Literal["brand", "company", "model", "published"] = "brand",
        order: Literal["asc", "desc"] = "asc",
        page: Annotated[int, Query(ge=1, le=10_000)] = 1,
        per_page: Annotated[int, Query(ge=1, le=100)] = 25,
    ) -> RecordList:
        """Records on the market for this code, filtered, sorted and one page at a time."""
        find(conn, code)
        where = queries.RecordFilter(
            text=(q or "").strip() or None,
            label=label,
            kit=kit,
            company=company,
            published_from=published_from,
            published_to=published_to,
        )
        items, total = queries.records(
            conn, code, where, sort=sort, descending=order == "desc", page=page, per_page=per_page
        )
        return RecordList(
            code=code,
            data_as_of=queries.last_updated(conn),
            total=total,
            page=page,
            per_page=per_page,
            items=[
                DeviceRecord(**vars(i), accessgudid_url=ACCESSGUDID.format(di=i.di)) for i in items
            ],
        )

    @app.get("/health", include_in_schema=False)
    def health(request: Request) -> JSONResponse:
        # Not /healthz: Cloud Run reserves some paths ending in z.
        try:
            with request.app.state.engine.connect() as conn:
                conn.execute(sa.text("SELECT 1"))
        except SQLAlchemyError:
            logger.exception("Health check failed")
            return JSONResponse(status_code=503, content={"status": "unavailable"})
        return JSONResponse(content={"status": "ok"})

    # Mounted last: a mount at "/" would otherwise capture the API routes.
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app


app = create_app()
