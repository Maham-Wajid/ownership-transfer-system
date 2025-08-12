from fastapi import FastAPI
from app.router import ownership_transfer , ownership_portfolio
from app.router import joint_ownership

app = FastAPI(title="Ownership Transfer System")

# Register routers
app.include_router(ownership_transfer.router)
app.include_router(ownership_portfolio.router)
app.include_router(joint_ownership.router)
