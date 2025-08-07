from fastapi import FastAPI
from app.router import ownership_transfer , ownership_portfolio

app = FastAPI(title="Ownership Transfer System")

# Register routers
app.include_router(ownership_transfer.router)
app.include_router(ownership_portfolio.router)
