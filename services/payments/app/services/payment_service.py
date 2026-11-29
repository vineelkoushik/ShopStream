from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models import Payment
from app.schemas import PaymentCreate
from app.services.gateway_sim import (
    charge,
    PaymentDeclinedError,
    LimitExceededError
)
from app.logging_helper import setup_logging


logger = setup_logging("shopstream-payments")


def process_payment(db: Session, payment_in: PaymentCreate) -> Payment:

    existing_payment = db.query(Payment).filter(
        Payment.order_id == payment_in.order_id,
        Payment.status == "COMPLETED"
    ).first()

    if existing_payment:
        logger.info(
            f"Returning existing completed payment for order "
            f"{payment_in.order_id}"
        )
        return existing_payment

    try:
        charge(float(payment_in.amount))
        status = "COMPLETED"

    except LimitExceededError as e:
        logger.error(
            f"Payment amount limit exceeded for order "
            f"{payment_in.order_id}: {e}"
        )
        raise HTTPException(status_code=400, detail=str(e))

    except PaymentDeclinedError as e:
        status = "FAILED"
        logger.warning(
            f"Payment declined for order {payment_in.order_id}: {e}"
        )

    failed_payment = db.query(Payment).filter(
        Payment.order_id == payment_in.order_id,
        Payment.status == "FAILED"
    ).first()

    if failed_payment:
        failed_payment.status = status
        failed_payment.amount = payment_in.amount
        db.commit()
        db.refresh(failed_payment)
        new_payment = failed_payment

    else:
        new_payment = Payment(
            order_id=payment_in.order_id,
            amount=payment_in.amount,
            status=status
        )
        db.add(new_payment)
        db.commit()
        db.refresh(new_payment)

    if status == "FAILED":
        logger.error(
            f"Payment failed for order {payment_in.order_id}"
        )
        raise HTTPException(status_code=402, detail="Payment failed")

    logger.info(
        f"Payment completed for order {payment_in.order_id}"
    )

    return new_payment