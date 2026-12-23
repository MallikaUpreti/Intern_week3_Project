
from sqlalchemy import Column, Integer, Float, String, ForeignKey, DateTime
from sqlalchemy.sql import func

from app.database.connection import Base


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)

    wallet_id = Column(
        Integer,
        ForeignKey("wallets.id"),
        nullable=False
    )

    transaction_type = Column(String(30), nullable=False)

    amount = Column(Float, nullable=False)

    balance_after = Column(Float, nullable=False)

    related_wallet_id = Column(Integer, nullable=True)

    created_at = Column(DateTime, server_default=func.now())
