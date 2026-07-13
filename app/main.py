from fastapi import FastAPI

from app.api.routes import health, opportunities

app = FastAPI(
    title="AMIOS — Market Scanner + Opportunity Discovery Engine",
    description=(
        "Phase 1 MVP: continuously scans a market universe and progressively "
        "eliminates weak candidates through a multi-stage filter funnel before "
        "any expensive deep analysis would run. See /docs for interactive API."
    ),
    version="0.1.0",
)

app.include_router(health.router, tags=["system"])
app.include_router(opportunities.router, tags=["opportunities"])
