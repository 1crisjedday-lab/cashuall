from fastapi import APIRouter

from app.api.v1 import auth, business, dashboard, intelligence, inventory, transactions

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(business.router)
api_router.include_router(dashboard.router)
api_router.include_router(inventory.router)
api_router.include_router(transactions.router)
api_router.include_router(intelligence.router)

