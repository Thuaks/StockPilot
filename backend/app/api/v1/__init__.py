from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.businesses import router as businesses_router
from app.api.v1.categories import router as categories_router
from app.api.v1.customers import router as customers_router
from app.api.v1.expenses import router as expenses_router
from app.api.v1.inventory import router as inventory_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.product import router as product_router
from app.api.v1.purchases import router as purchases_router
from app.api.v1.sales import router as sales_router
from app.api.v1.suppliers import router as suppliers_router


api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(businesses_router)
api_router.include_router(categories_router)
api_router.include_router(product_router)
api_router.include_router(inventory_router)
api_router.include_router(notifications_router)
api_router.include_router(suppliers_router)
api_router.include_router(customers_router)
api_router.include_router(purchases_router)
api_router.include_router(sales_router)
api_router.include_router(expenses_router)
