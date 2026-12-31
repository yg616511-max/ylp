#!/usr/bin/env python3
"""
FastAPI entry point for YLPay backend.
"""

import uvicorn
from app.api.v1 import auth, cards, config, crypto, orders, wallets
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="YLPay API", version="1.0.0")

# CORS middleware (adjust origins as needed)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to your frontend domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(cards.router, prefix="/cards", tags=["cards"])
app.include_router(wallets.router, prefix="/wallets", tags=["wallets"])
app.include_router(crypto.router, prefix="/crypto", tags=["crypto"])
app.include_router(orders.router, prefix="/orders", tags=["orders"])
app.include_router(config.router, prefix="/config", tags=["config"])


@app.on_event("startup")
async def startup_event():
    # Perform any startup tasks (e.g., init connections)
    pass


@app.on_event("shutdown")
async def shutdown_event():
    # Cleanup resources
    pass


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
