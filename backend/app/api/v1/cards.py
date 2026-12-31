"""
Bank Card API Routes - Bind, List, Update, Delete
"""

from app.core.db import SessionLocal
from app.core.models import Card, User
from app.core.security import (
    decrypt_sensitive,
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


class CardBind(BaseModel):
    card_number: str = Field(..., description="Full card number (will be encrypted)")
    cardholder_name: str | None = Field(None, max_length=100)
    expiry_month: int = Field(..., ge=1, le=12)
    expiry_year: int = Field(..., ge=2024, le=2050)
    card_type: str = Field(..., pattern=r"^(debit|credit|prepaid)$")
    issuing_bank: str | None = Field(None, max_length=100)
    is_default: bool = False

    @validator("card_number")
    def validate_card_number(cls, v):
        # Luhn algorithm check
        digits = [int(d) for d in v if d.isdigit()]
        if len(digits) < 13 or len(digits) > 19:
            raise ValueError("Invalid card number length")
        checksum = 0
        for i, d in enumerate(reversed(digits)):
            if i % 2 == 1:
                d *= 2
                if d > 9:
                    d -= 9
            checksum += d
        if checksum % 10 != 0:
            raise ValueError("Invalid card number (Luhn check failed)")
        return v


class CardResponse(BaseModel):
    id: int
    card_type: str
    last4: str
    expiry_month: int
    expiry_year: int
    issuing_bank: str | None
    cardholder_name: str | None
    is_default: bool
    status: bool
    created_at: str

    class Config:
        from_attributes = True


class CardUpdate(BaseModel):
    cardholder_name: str | None = Field(None, max_length=100)
    expiry_month: int | None = Field(None, ge=1, le=12)
    expiry_year: int | None = Field(None, ge=2024, le=2050)
    issuing_bank: str | None = Field(None, max_length=100)
    is_default: bool | None = None
    status: bool | None = None


class CardSetDefault(BaseModel):
    is_default: bool = True


# ===================== Helper Functions =====================


def get_last4(card_number: str) -> str:
    """Extract last 4 digits of card number."""
    digits = "".join(filter(str.isdigit, card_number))
    return digits[-4:] if len(digits) >= 4 else "****"


# ===================== Routes =====================


@router.post("/bind", response_model=CardResponse, status_code=status.HTTP_201_CREATED)
async def bind_card(
    card_data: CardBind,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Bind a new bank card (encrypts full card number, stores last4 only in plain)."""
    # Check if user already has too many cards
    existing_count = (
        db.query(Card)
        .filter(Card.user_id == current_user.id, Card.status == True)
        .count()
    )
    if existing_count >= 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum number of cards reached (10)",
        )

    # Check for duplicate card (same last4 + expiry)
    last4 = get_last4(card_data.card_number)
    existing = (
        db.query(Card)
        .filter(
            Card.user_id == current_user.id,
            Card.last4 == last4,
            Card.expiry_month == card_data.expiry_month,
            Card.expiry_year == card_data.expiry_year,
            Card.status == True,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Card with same last 4 digits and expiry already exists",
        )

    # If setting as default, unset other defaults
    if card_data.is_default:
        db.query(Card).filter(
            Card.user_id == current_user.id, Card.is_default == True
        ).update({"is_default": False})

    # Encrypt full card number
    card_number_hash = Card.hash_card_number(card_data.card_number)
    encrypted_card = encrypt_sensitive(card_data.card_number)

    # Encrypt cardholder name if provided
    encrypted_cardholder_name = (
        encrypt_sensitive(card_data.cardholder_name)
        if card_data.cardholder_name
        else None
    )

    # Create card record
    card = Card(
        user_id=current_user.id,
        card_number_hash=card_number_hash,
        card_number_encrypted=encrypted_card,
        cardholder_name_encrypted=encrypted_cardholder_name,
        card_type=card_data.card_type,
        last4=last4,
        expiry_month=card_data.expiry_month,
        expiry_year=card_data.expiry_year,
        issuing_bank=card_data.issuing_bank,
        is_default=card_data.is_default,
        status=True,
    )

    db.add(card)
    db.commit()
    db.refresh(card)

    return CardResponse(
        id=card.id,
        card_type=card.card_type,
        last4=card.last4,
        expiry_month=card.expiry_month,
        expiry_year=card.expiry_year,
        issuing_bank=card.issuing_bank,
        cardholder_name=decrypt_sensitive(card.cardholder_name_encrypted)
        if card.cardholder_name_encrypted
        else None,
        is_default=card.is_default,
        status=card.status,
        created_at=card.created_at.isoformat() if card.created_at else None,
    )


@router.get("/list", response_model=list[CardResponse])
async def list_cards(
    include_inactive: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List user's bank cards."""
    query = db.query(Card).filter(Card.user_id == current_user.id)
    if not include_inactive:
        query = query.filter(Card.status == True)
    cards = query.order_by(Card.is_default.desc(), Card.created_at.desc()).all()

    return [
        CardResponse(
            id=c.id,
            card_type=c.card_type,
            last4=c.last4,
            expiry_month=c.expiry_month,
            expiry_year=c.expiry_year,
            issuing_bank=c.issuing_bank,
            cardholder_name=c.cardholder_name,
            is_default=c.is_default,
            status=c.status,
            created_at=c.created_at.isoformat() if c.created_at else None,
        )
        for c in cards
    ]


@router.get("/{card_id}", response_model=CardResponse)
async def get_card(
    card_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get single card details."""
    card = (
        db.query(Card)
        .filter(Card.id == card_id, Card.user_id == current_user.id)
        .first()
    )
    if not card:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Card not found"
        )

    return CardResponse(
        id=card.id,
        card_type=card.card_type,
        last4=card.last4,
        expiry_month=card.expiry_month,
        expiry_year=card.expiry_year,
        issuing_bank=card.issuing_bank,
        cardholder_name=decrypt_sensitive(card.cardholder_name_encrypted)
        if card.cardholder_name_encrypted
        else None,
        is_default=card.is_default,
        status=card.status,
        created_at=card.created_at.isoformat() if card.created_at else None,
    )


@router.put("/{card_id}", response_model=CardResponse)
async def update_card(
    card_id: int,
    card_data: CardUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update card metadata (not card number)."""
    card = (
        db.query(Card)
        .filter(Card.id == card_id, Card.user_id == current_user.id)
        .first()
    )
    if not card:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Card not found"
        )

    # If setting as default, unset other defaults
    if card_data.is_default is True:
        db.query(Card).filter(
            Card.user_id == current_user.id, Card.is_default == True
        ).update({"is_default": False})

    # Update allowed fields
    update_data = card_data.dict(exclude_unset=True)
    for key, value in update_data.items():
        setattr(card, key, value)

    db.commit()
    db.refresh(card)

    return CardResponse(
        id=card.id,
        card_type=card.card_type,
        last4=card.last4,
        expiry_month=card.expiry_month,
        expiry_year=card.expiry_year,
        issuing_bank=card.issuing_bank,
        cardholder_name=decrypt_sensitive(card.cardholder_name_encrypted)
        if card.cardholder_name_encrypted
        else None,
        is_default=card.is_default,
        status=card.status,
        created_at=card.created_at.isoformat() if card.created_at else None,
    )


@router.post("/{card_id}/set-default", response_model=CardResponse)
async def set_default_card(
    card_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Set a card as the default payment method."""
    card = (
        db.query(Card)
        .filter(
            Card.id == card_id, Card.user_id == current_user.id, Card.status == True
        )
        .first()
    )
    if not card:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Card not found or inactive"
        )

    # Unset other defaults
    db.query(Card).filter(
        Card.user_id == current_user.id, Card.is_default == True
    ).update({"is_default": False})
    card.is_default = True
    db.commit()
    db.refresh(card)

    return CardResponse(
        id=card.id,
        card_type=card.card_type,
        last4=card.last4,
        expiry_month=card.expiry_month,
        expiry_year=card.expiry_year,
        issuing_bank=card.issuing_bank,
        cardholder_name=decrypt_sensitive(card.cardholder_name_encrypted)
        if card.cardholder_name_encrypted
        else None,
        is_default=card.is_default,
        status=card.status,
        created_at=card.created_at.isoformat() if card.created_at else None,
    )


@router.delete("/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_card(
    card_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Soft delete a card (mark as inactive)."""
    card = (
        db.query(Card)
        .filter(Card.id == card_id, Card.user_id == current_user.id)
        .first()
    )
    if not card:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Card not found"
        )

    card.status = False
    if card.is_default:
        card.is_default = False
    db.commit()


@router.post("/{card_id}/verify", response_model=dict)
async def verify_card(
    card_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Verify card by charging a small amount (placeholder for actual verification flow)."""
    card = (
        db.query(Card)
        .filter(
            Card.id == card_id, Card.user_id == current_user.id, Card.status == True
        )
        .first()
    )
    if not card:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Card not found or inactive"
        )

    # TODO: Implement actual card verification (e.g., $1 auth charge with Stripe/payment gateway)
    # For now, return mock verification result
    return {
        "verified": True,
        "message": "Card verification initiated. Please check your bank statement for the verification amount.",
        "card_id": card.id,
    }
