from fastapi import APIRouter, Depends, FastAPI

from app.auth import get_current_user
from app.routers import (
    auth,
    body,
    calendar,
    gyms,
    insights,
    lifts,
    machines,
    muscle_groups,
    sets,
    settings,
    split,
    today,
)

app = FastAPI(title="Lift Tracker API")

# Every endpoint lives under /api so the frontend can proxy a single prefix.
api = APIRouter(prefix="/api")


@api.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


api.include_router(auth.router)

# Everything else needs a login. Each endpoint also takes `user: CurrentUser`
# to read only that user's rows; this makes a forgotten one fail closed.
data_routers = [
    gyms, muscle_groups, lifts, machines, sets, settings, calendar, split, insights, today, body,
]
for module in data_routers:
    api.include_router(module.router, dependencies=[Depends(get_current_user)])

app.include_router(api)
