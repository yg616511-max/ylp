"""
Configuration API Routes - System and User Settings
"""

from typing import Any

from app.core.db import SessionLocal
from app.core.models import Config, User
from app.core.security import get_current_active_user
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ===================== Request/Response Models =====================


class ConfigResponse(BaseModel):
    key: str
    value: str
    description: str | None
    is_sensitive: bool
    category: str | None
    updated_at: str | None

    class Config:
        from_attributes = True


class ConfigUpdate(BaseModel):
    value: str
    description: str | None = None


class ConfigCreate(BaseModel):
    key: str = Field(..., pattern=r"^[a-zA-Z][a-zA-Z0-9_]*$", max_length=100)
    value: str
    description: str | None = None
    is_sensitive: bool = False
    category: str | None = Field(None, max_length=50)


class DepositAddressResponse(BaseModel):
    network: str
    address: str
    tag: str | None = None
    qr_code_url: str | None = None


class SystemConfigResponse(BaseModel):
    deposit_addresses: list[DepositAddressResponse]
    supported_networks: list[str]
    min_deposit_amounts: dict[str, str]
    fees: dict[str, Any]
    maintenance_mode: bool
    version: str


# ===================== Admin Config Routes =====================


@router.get("/admin/configs", response_model=list[ConfigResponse])
async def list_configs(
    category: str | None = Query(None, max_length=50),
    include_sensitive: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List all system configurations (admin only)."""
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Admin access required")

    query = db.query(Config)
    if category:
        query = query.filter(Config.category == category)

    configs = query.order_by(Config.category, Config.key).all()

    return [
        ConfigResponse(
            key=c.key,
            value=c.value
            if not c.is_sensitive or include_sensitive
            else "***HIDDEN***",
            description=c.description,
            is_sensitive=c.is_sensitive,
            category=c.category,
            updated_at=c.updated_at.isoformat() if c.updated_at else None,
        )
        for c in configs
    ]


@router.get("/admin/configs/{key}", response_model=ConfigResponse)
async def get_config(
    key: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get a specific configuration (admin only)."""
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Admin access required")

    config = db.query(Config).filter(Config.key == key).first()
    if not config:
        raise HTTPException(status_code=404, detail="Config not found")

    return ConfigResponse(
        key=config.key,
        value=config.value,
        description=config.description,
        is_sensitive=config.is_sensitive,
        category=config.category,
        updated_at=config.updated_at.isoformat() if config.updated_at else None,
    )


@router.post(
    "/admin/configs", response_model=ConfigResponse, status_code=status.HTTP_201_CREATED
)
async def create_config(
    config_data: ConfigCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Create a new configuration (admin only)."""
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Admin access required")

    existing = db.query(Config).filter(Config.key == config_data.key).first()
    if existing:
        raise HTTPException(status_code=409, detail="Config key already exists")

    config = Config(
        key=config_data.key,
        value=config_data.value,
        description=config_data.description,
        is_sensitive=config_data.is_sensitive,
        category=config_data.category,
    )

    db.add(config)
    db.commit()
    db.refresh(config)

    return ConfigResponse(
        key=config.key,
        value=config.value,
        description=config.description,
        is_sensitive=config.is_sensitive,
        category=config.category,
        updated_at=config.updated_at.isoformat() if config.updated_at else None,
    )


@router.put("/admin/configs/{key}", response_model=ConfigResponse)
async def update_config(
    key: str,
    config_data: ConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update a configuration (admin only)."""
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Admin access required")

    config = db.query(Config).filter(Config.key == key).first()
    if not config:
        raise HTTPException(status_code=404, detail="Config not found")

    config.value = config_data.value
    if config_data.description is not None:
        config.description = config_data.description

    db.commit()
    db.refresh(config)

    return ConfigResponse(
        key=config.key,
        value=config.value,
        description=config.description,
        is_sensitive=config.is_sensitive,
        category=config.category,
        updated_at=config.updated_at.isoformat() if config.updated_at else None,
    )


@router.delete("/admin/configs/{key}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_config(
    key: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Delete a configuration (admin only)."""
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Admin access required")

    config = db.query(Config).filter(Config.key == key).first()
    if not config:
        raise HTTPException(status_code=404, detail="Config not found")

    db.delete(config)
    db.commit()


# ===================== Public/User Config Routes =====================


@router.get("/deposit-address", response_model=DepositAddressResponse)
async def get_deposit_address(
    network: str = Query("ERC20", pattern=r"^(ERC20|TRC20|BEP20)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get user's deposit address for a specific network."""
    # Get address from config
    key = f"deposit_address_{network.lower()}"
    config = db.query(Config).filter(Config.key == key).first()

    if not config or not config.value:
        # Fallback to default
        default_addresses = {
            "ERC20": "0x0000000000000000000000000000000000000000",
            "TRC20": "T00000000000000000000000000000000000",
            "BEP20": "0x0000000000000000000000000000000000000000",
        }
        address = default_addresses.get(network, default_addresses["ERC20"])
    else:
        address = config.value

    # Get tag for networks that need it (e.g., XRP, EOS, BEP2)
    tag_key = f"deposit_tag_{network.lower()}"
    tag_config = db.query(Config).filter(Config.key == tag_key).first()
    tag = tag_config.value if tag_config else None

    return DepositAddressResponse(
        network=network,
        address=address,
        tag=tag,
        qr_code_url=f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={address}",
    )


@router.get("/system-config", response_model=SystemConfigResponse)
async def get_system_config(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)
):
    """Get public system configuration for frontend."""
    # Fetch all deposit addresses
    deposit_addresses = []
    for network in ["ERC20", "TRC20", "BEP20"]:
        key = f"deposit_address_{network.lower()}"
        config = db.query(Config).filter(Config.key == key).first()
        address = config.value if config else None

        tag_key = f"deposit_tag_{network.lower()}"
        tag_config = db.query(Config).filter(Config.key == tag_key).first()
        tag = tag_config.value if tag_config else None

        if address:
            deposit_addresses.append(
                DepositAddressResponse(
                    network=network,
                    address=address,
                    tag=tag,
                    qr_code_url=f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={address}",
                )
            )

    # Fetch min deposit amounts
    min_deposits = {}
    for network in ["ERC20", "TRC20", "BEP20"]:
        key = f"min_deposit_{network.lower()}"
        config = db.query(Config).filter(Config.key == key).first()
        min_deposits[network] = config.value if config else "10.00"

    # Fetch fees
    fee_config = db.query(Config).filter(Config.key == "withdrawal_fees").first()
    fees = {}
    if fee_config and fee_config.value:
        import json

        try:
            fees = json.loads(fee_config.value)
        except:
            pass

    # Maintenance mode
    maint_config = db.query(Config).filter(Config.key == "maintenance_mode").first()
    maintenance_mode = maint_config.value.lower() == "true" if maint_config else False

    # Version
    version_config = db.query(Config).filter(Config.key == "app_version").first()
    version = version_config.value if version_config else "1.0.0"

    return SystemConfigResponse(
        deposit_addresses=deposit_addresses,
        supported_networks=["ERC20", "TRC20", "BEP20"],
        min_deposit_amounts=min_deposits,
        fees=fees,
        maintenance_mode=maintenance_mode,
        version=version,
    )


# ===================== User Preferences =====================


class UserPreferences(BaseModel):
    language: str = Field("zh-CN", pattern=r"^(zh-CN|en-US)$")
    currency: str = Field("CNY", pattern=r"^(CNY|USD|USDT|USDC)$")
    notifications: dict[str, bool] = Field(
        default_factory=lambda: {
            "email": True,
            "push": True,
            "sms": False,
            "order_updates": True,
            "promotions": False,
            "security_alerts": True,
        }
    )
    display: dict[str, Any] = Field(
        default_factory=lambda: {
            "theme": "system",
            "compact_mode": False,
            "show_balance": True,
        }
    )


@router.get("/preferences", response_model=UserPreferences)
async def get_preferences(current_user: User = Depends(get_current_active_user)):
    """Get user preferences (stored in user metadata or separate table)."""
    # TODO: Implement actual preferences storage
    # For now return defaults
    return UserPreferences()


@router.put("/preferences", response_model=UserPreferences)
async def update_preferences(
    preferences: UserPreferences,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Update user preferences."""
    # TODO: Implement actual preferences storage
    # Could store in User.metadata JSON field or separate UserPreferences table
    return preferences


# ===================== Health/Status =====================


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "ylpay-api", "version": "1.0.0"}


@router.get("/status")
async def system_status(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)
):
    """System status (admin only for detailed info)."""
    if current_user.is_superuser:
        # Detailed status for admin
        maint_config = db.query(Config).filter(Config.key == "maintenance_mode").first()
        maintenance_mode = (
            maint_config.value.lower() == "true" if maint_config else False
        )

        return {
            "status": "maintenance" if maintenance_mode else "operational",
            "maintenance_mode": maintenance_mode,
            "database": "connected",
            "version": "1.0.0",
            "uptime_seconds": 0,  # TODO: Track actual uptime
        }

    # Basic status for regular users
    return {"status": "operational", "version": "1.0.0"}
