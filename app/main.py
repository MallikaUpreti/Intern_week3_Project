
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session

from app.schemas.user import UserCreate
from app.schemas.wallet import WalletCreate
from app.schemas.transaction import (
    DepositRequest,
    WithdrawRequest,
    TransferRequest
)

from app.database.connection import Base, engine, get_db

from app.models.user import User
from app.models.wallet import Wallet
from app.models.transaction import Transaction


app = FastAPI(title="Digital Wallet API")

Base.metadata.create_all(bind=engine)


@app.get("/")
def home():
    return {"message": "Welcome to Digital Wallet API"}


@app.get("/about")
def about():
    return {"message": "A simple Digital Wallet Management System"}


# CREATE USER
@app.post("/users/", status_code=201)
def create_user(user: UserCreate, db: Session = Depends(get_db)):

    existing_user = db.query(User).filter(
        User.email == user.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    new_user = User(
        name=user.name,
        email=user.email
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "message": "User created successfully",
        "user": {
            "id": new_user.id,
            "name": new_user.name,
            "email": new_user.email
        }
    }


# GET ALL USERS
@app.get("/users/")
def get_users(db: Session = Depends(get_db)):

    users = db.query(User).all()

    return users


# GET USER BY ID
@app.get("/users/{user_id}")
def get_user(user_id: int, db: Session = Depends(get_db)):

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    return user


# CREATE WALLET
@app.post("/wallets/", status_code=201)
def create_wallet(wallet: WalletCreate, db: Session = Depends(get_db)):

    user = db.query(User).filter(
        User.id == wallet.user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    existing_wallet = db.query(Wallet).filter(
        Wallet.user_id == wallet.user_id
    ).first()

    if existing_wallet:
        raise HTTPException(
            status_code=409,
            detail="User already has a wallet"
        )

    new_wallet = Wallet(
        user_id=wallet.user_id,
        balance=0.0
    )

    db.add(new_wallet)
    db.commit()
    db.refresh(new_wallet)

    return {
        "message": "Wallet created successfully",
        "wallet": {
            "id": new_wallet.id,
            "user_id": new_wallet.user_id,
            "balance": new_wallet.balance
        }
    }


# CHECK WALLET BALANCE
@app.get("/wallets/{wallet_id}/balance")
def get_balance(wallet_id: int, db: Session = Depends(get_db)):

    wallet = db.query(Wallet).filter(
        Wallet.id == wallet_id
    ).first()

    if not wallet:
        raise HTTPException(
            status_code=404,
            detail="Wallet not found"
        )

    return {
        "wallet_id": wallet.id,
        "user_id": wallet.user_id,
        "balance": wallet.balance
    }


# DEPOSIT MONEY
@app.post("/wallets/{wallet_id}/deposit")
def deposit_money(
    wallet_id: int,
    deposit: DepositRequest,
    db: Session = Depends(get_db)
):

    wallet = db.query(Wallet).filter(
        Wallet.id == wallet_id
    ).first()

    if not wallet:
        raise HTTPException(
            status_code=404,
            detail="Wallet not found"
        )

    wallet.balance += deposit.amount

    transaction = Transaction(
        wallet_id=wallet.id,
        transaction_type="deposit",
        amount=deposit.amount,
        balance_after=wallet.balance
    )

    try:
        db.add(transaction)
        db.commit()
        db.refresh(wallet)
        db.refresh(transaction)

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Deposit failed"
        )

    return {
        "message": "Money deposited successfully",
        "wallet_id": wallet.id,
        "deposited_amount": deposit.amount,
        "new_balance": wallet.balance
    }


# WITHDRAW MONEY
@app.post("/wallets/{wallet_id}/withdraw")
def withdraw_money(
    wallet_id: int,
    withdraw: WithdrawRequest,
    db: Session = Depends(get_db)
):

    wallet = db.query(Wallet).filter(
        Wallet.id == wallet_id
    ).first()

    if not wallet:
        raise HTTPException(
            status_code=404,
            detail="Wallet not found"
        )

    if wallet.balance < withdraw.amount:
        raise HTTPException(
            status_code=400,
            detail="Insufficient balance"
        )

    wallet.balance -= withdraw.amount

    transaction = Transaction(
        wallet_id=wallet.id,
        transaction_type="withdrawal",
        amount=withdraw.amount,
        balance_after=wallet.balance
    )

    try:
        db.add(transaction)
        db.commit()
        db.refresh(wallet)
        db.refresh(transaction)

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Withdrawal failed"
        )

    return {
        "message": "Money withdrawn successfully",
        "wallet_id": wallet.id,
        "withdrawn_amount": withdraw.amount,
        "remaining_balance": wallet.balance
    }


# TRANSFER MONEY
@app.post("/wallets/{wallet_id}/transfer")
def transfer_money(
    wallet_id: int,
    transfer: TransferRequest,
    db: Session = Depends(get_db)
):

    sender = db.query(Wallet).filter(
        Wallet.id == wallet_id
    ).first()

    receiver = db.query(Wallet).filter(
        Wallet.id == transfer.receiver_wallet_id
    ).first()

    if not sender or not receiver:
        raise HTTPException(
            status_code=404,
            detail="Wallet not found"
        )

    if sender.id == receiver.id:
        raise HTTPException(
            status_code=400,
            detail="Cannot transfer money to the same wallet"
        )

    if sender.balance < transfer.amount:
        raise HTTPException(
            status_code=400,
            detail="Insufficient balance"
        )

    sender.balance -= transfer.amount
    receiver.balance += transfer.amount

    sender_transaction = Transaction(
        wallet_id=sender.id,
        transaction_type="transfer_sent",
        amount=transfer.amount,
        balance_after=sender.balance,
        related_wallet_id=receiver.id
    )

    receiver_transaction = Transaction(
        wallet_id=receiver.id,
        transaction_type="transfer_received",
        amount=transfer.amount,
        balance_after=receiver.balance,
        related_wallet_id=sender.id
    )

    try:
        db.add(sender_transaction)
        db.add(receiver_transaction)

        db.commit()

        db.refresh(sender)
        db.refresh(receiver)

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Transfer failed"
        )

    return {
        "message": "Money transferred successfully",
        "sender_wallet_id": sender.id,
        "receiver_wallet_id": receiver.id,
        "transferred_amount": transfer.amount,
        "sender_balance": sender.balance,
        "receiver_balance": receiver.balance
    }


# GET TRANSACTION HISTORY
@app.get("/wallets/{wallet_id}/transactions")
def get_transaction_history(
    wallet_id: int,
    db: Session = Depends(get_db)
):

    wallet = db.query(Wallet).filter(
        Wallet.id == wallet_id
    ).first()

    if not wallet:
        raise HTTPException(
            status_code=404,
            detail="Wallet not found"
        )

    transactions = db.query(Transaction).filter(
        Transaction.wallet_id == wallet_id
    ).order_by(
        Transaction.created_at.desc()
    ).all()

    return {
        "wallet_id": wallet_id,
        "total_transactions": len(transactions),
        "transactions": [
            {
                "id": transaction.id,
                "transaction_type": transaction.transaction_type,
                "amount": transaction.amount,
                "balance_after": transaction.balance_after,
                "related_wallet_id": transaction.related_wallet_id,
                "created_at": transaction.created_at
            }
            for transaction in transactions
        ]
    }
