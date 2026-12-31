"""
Digital Wallet API Routes - WeChat Pay, Alipay, UnionPay binding and management
"""

from typing import Any

from app.core.db import SessionLocal
from app.core.models import User, Wallet
from app.core.security import (
    encrypt_sensitive,
    get_current_active_user,
)
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, validator
from sqlalchemy.orm import Session

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ===================== Request/Response Models =====================


class WalletBind(BaseModel):
    provider: str = Field(..., pattern=r"^(wechat|alipay|unionpay)$")
    provider_user_id: str = Field(
        ...,
        description="Provider's user ID (open_id for WeChat, user_id for Alipay, etc.)",
    )
    alias: str | None = Field(None, max_length=50, description="User-friendly name")
    is_default: bool = False
    metadata: dict[str, Any] | None = Field(
        default_factory=dict, description="Additional provider-specific data"
    )

    @validator("provider_user_id")
    def validate_provider_user_id(cls, v, values):
        if "provider" in values:
            provider = values["provider"]
            if provider == "wechat" and not v.startswith("o"):
                # WeChat open_id typically starts with 'o'
                pass  # Allow but warn
            elif provider == "alipay" and len(v) < 16:
                # Alipay user_id is typically 16+ digits
                pass  # Allow but warn
        return v


class WalletResponse(BaseModel):
    id: int
    provider: str
    provider_user_id_hash: str
    alias: str | None
    is_default: bool
    status: bool
    metadata: dict[str, Any]
    created_at: str

    class Config:
        from_attributes = True


class WalletUpdate(BaseModel):
    alias: str | None = Field(None, max_length=50)
    is_default: bool | None = None
    status: bool | None = None
    metadata: dict[str, Any] | None = None


# ===================== Routes =====================


@router.post(
    "/bind", response_model=WalletResponse, status_code=status.HTTP_201_CREATED
)
async def bind_wallet(
    wallet_data: WalletBind,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Bind a digital wallet (encrypts provider_user_id)."""
    # Check if user already has this provider bound
    provider_hash = Wallet.hash_provider_user_id(
        wallet_data.provider, wallet_data.provider_user_id
    )
    existing = (
        db.query(Wallet)
        .filter(
            Wallet.user_id == current_user.id,
            Wallet.provider == wallet_data.provider,
            Wallet.provider_user_id_hash == provider_hash,
            Wallet.status == True,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{wallet_data.provider} wallet already bound",
        )

    # Check max wallets per provider
    provider_count = (
        db.query(Wallet)
        .filter(
            Wallet.user_id == current_user.id,
            Wallet.provider == wallet_data.provider,
            Wallet.status == True,
        )
        .count()
    )
    if provider_count >= 3:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum {wallet_data.provider} wallets reached (3)",
        )

    # If setting as default, unset other defaults for this provider
    if wallet_data.is_default:
        db.query(Wallet).filter(
            Wallet.user_id == current_user.id,
            Wallet.provider == wallet_data.provider,
            Wallet.is_default == True,
        ).update({"is_default": False})

    # Encrypt provider_user_id
    encrypted_provider_id = encrypt_sensitive(wallet_data.provider_user_id)

    import json

    # Create wallet record
    wallet = Wallet(
        user_id=current_user.id,
        provider=wallet_data.provider,
        provider_user_id_hash=provider_hash,
        provider_user_id_encrypted=encrypted_provider_id,
        alias=wallet_data.alias,
        is_default=wallet_data.is_default,
        status=True,
        wallet_metadata=json.dumps(wallet_data.metadata)
        if wallet_data.metadata
        else None,
    )

    db.add(wallet)
    db.commit()
    db.refresh(wallet)

    import json

    return WalletResponse(
        id=wallet.id,
        provider=wallet.provider,
        provider_user_id_hash=wallet.provider_user_id_hash,
        alias=wallet.alias,
        is_default=wallet.is_default,
        status=wallet.status,
        metadata=json.loads(wallet.wallet_metadata) if wallet.wallet_metadata else {},
        created_at=wallet.created_at.isoformat() if wallet.created_at else None,
    )


@router.get("/list", response_model=list[WalletResponse])
async def list_wallets(
    provider: str | None = Query(None, pattern=r"^(wechat|alipay|unionpay)$"),
    include_inactive: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List user's digital wallets."""
    query = db.query(Wallet).filter(Wallet.user_id == current_user.id)
    if provider:
        query = query.filter(Wallet.provider == provider)
    if not include_inactive:
        query = query.filter(Wallet.status == True)
    wallets = query.order_by(Wallet.is_default.desc(), Wallet.created_at.desc()).all()

    import json

    return [
        WalletResponse(
            id=w.id,
            provider=w.provider,
            provider_user_id_hash=w.provider_user_id_hash,
            alias=w.alias,
            is_default=w.is_default,
            status=w.status,
            metadata=json.loads(w.wallet_metadata) if w.wallet_metadata else {},
            created_at=w.created_at.isoformat() if w.created_at else None,
        )
        for w in wallets
    ]


@router.get("/{wallet_id}", response_model=WalletResponse)
async def get_wallet(
    wallet_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get single wallet details."""
    wallet = (
        db.query(Wallet)
        .filter(Wallet.id == wallet_id, Wallet.user_id == current_user.id)
        .first()
    )
    if not wallet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Wallet not found"
        )

    import json

    return WalletResponse(
        id=wallet.id,
        provider=wallet.provider,
        provider_user_id_hash=wallet.provider_user_id_hash,
        alias=wallet.alias,
        is_default=wallet.is_default,
        status=wallet.status,
        metadata=json.loads(wallet.wallet_metadata) if wallet.wallet_metadata else {},
        created_at=wallet.created_at.isoformat() if wallet.created_at else None,
    )


@router.put("/{wallet_id}", response_model=WalletResponse)
async def update_wallet(
    wallet_id: int,
    wallet_data: WalletUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update wallet metadata."""
    wallet = (
        db.query(Wallet)
        .filter(Wallet.id == wallet_id, Wallet.user_id == current_user.id)
        .first()
    )
    if not wallet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Wallet not found"
        )

    # If setting as default, unset other defaults for this provider
    if wallet_data.is_default is True:
        db.query(Wallet).filter(
            Wallet.user_id == current_user.id,
            Wallet.provider == wallet.provider,
            Wallet.is_default == True,
        ).update({"is_default": False})

    import json

    # Update allowed fields
    update_data = wallet_data.dict(exclude_unset=True)
    for key, value in update_data.items():
        if key == "metadata" and value is not None:
            # Merge metadata
            existing = (
                json.loads(wallet.wallet_metadata) if wallet.wallet_metadata else {}
            )
            wallet.wallet_metadata = json.dumps({**existing, **value})
        else:
            setattr(wallet, key, value)

    db.commit()
    db.refresh(wallet)

    import json

    return WalletResponse(
        id=wallet.id,
        provider=wallet.provider,
        provider_user_id_hash=wallet.provider_user_id_hash,
        alias=wallet.alias,
        is_default=wallet.is_default,
        status=wallet.status,
        metadata=json.loads(wallet.wallet_metadata) if wallet.wallet_metadata else {},
        created_at=wallet.created_at.isoformat() if wallet.created_at else None,
    )


@router.post("/{wallet_id}/set-default", response_model=WalletResponse)
async def set_default_wallet(
    wallet_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Set a wallet as the default for its provider."""
    wallet = (
        db.query(Wallet)
        .filter(
            Wallet.id == wallet_id,
            Wallet.user_id == current_user.id,
            Wallet.status == True,
        )
        .first()
    )
    if not wallet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Wallet not found or inactive"
        )

    # Unset other defaults for this provider
    db.query(Wallet).filter(
        Wallet.user_id == current_user.id,
        Wallet.provider == wallet.provider,
        Wallet.is_default == True,
    ).update({"is_default": False})
    wallet.is_default = True
    db.commit()
    db.refresh(wallet)

    import json

    return WalletResponse(
        id=wallet.id,
        provider=wallet.provider,
        provider_user_id_hash=wallet.provider_user_id_hash,
        alias=wallet.alias,
        is_default=wallet.is_default,
        status=wallet.status,
        metadata=json.loads(wallet.wallet_metadata) if wallet.wallet_metadata else {},
        created_at=wallet.created_at.isoformat() if wallet.created_at else None,
    )


@router.delete("/{wallet_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_wallet(
    wallet_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Soft delete a wallet (mark as inactive)."""
    wallet = (
        db.query(Wallet)
        .filter(Wallet.id == wallet_id, Wallet.user_id == current_user.id)
        .first()
    )
    if not wallet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Wallet not found"
        )

    wallet.status = False
    if wallet.is_default:
        wallet.is_default = False
    db.commit()


@router.post("/{wallet_id}/verify", response_model=dict)
async def verify_wallet(
    wallet_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Verify wallet ownership (placeholder for actual verification flow)."""
    wallet = (
        db.query(Wallet)
        .filter(
            Wallet.id == wallet_id,
            Wallet.user_id == current_user.id,
            Wallet.status == True,
        )
        .first()
    )
    if not wallet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Wallet not found or inactive"
        )

    # TODO: Implement actual wallet verification
    # For WeChat Pay: call WeChat Pay API to verify open_id
    # For Alipay: call Alipay API to verify user_id
    # For UnionPay: call UnionPay API to verify account
    return {
        "verified": True,
        "message": f"{wallet.provider} wallet verification initiated",
        "wallet_id": wallet.id,
        "provider": wallet.provider,
    }


@router.get("/providers/supported", response_model=list[dict])
async def get_supported_providers():
    """Get list of supported wallet providers."""
    return [
        {
            "provider": "wechat",
            "name": "WeChat Pay",
            "description": "微信支付",
            "verification_method": "oauth_openid",
            "required_fields": ["provider_user_id"],
        },
        {
            "provider": "alipay",
            "name": "Alipay",
            "description": "支付宝",
            "verification_method": "oauth_userid",
            "required_fields": ["provider_user_id"],
        },
        {
            "provider": "unionpay",
            "name": "UnionPay",
            "description": "银联云闪付",
            "verification_method": "oauth_account",
            "required_fields": ["provider_user_id"],
        },
    ]
