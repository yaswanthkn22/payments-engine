import uuid
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Sequence
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.payment import Payment
from app.domain.user_entitlement import UserEntitlement
from app.domain.enums import PaymentStatus, EntitlementStatus, GatewayType
from app.dto.payment_dto import (
    CreatePaymentRequest,
    CreatePaymentResponse,
    VerifyPaymentRequest,
    VerifyPaymentResponse,
    UpdatePaymentRequest
)
from app.repositories.payment_repo import PaymentRepository
from app.repositories.plan_repo import PlanRepository
from app.repositories.app_config_repo import AppConfigRepository
from app.repositories.entitlement_repo import EntitlementRepository
from app.gateways.factory import PaymentGatewayFactory

class PaymentService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.payment_repo = PaymentRepository(session)
        self.plan_repo = PlanRepository(session)
        self.config_repo = AppConfigRepository(session)
        self.entitlement_repo = EntitlementRepository(session)

    async def initiate_payment(self, req: CreatePaymentRequest) -> CreatePaymentResponse:
        # 1. Authoritative plan lookup
        plan = await self.plan_repo.get_by_id(req.plan_id)
        if not plan or not plan.is_active or plan.app_id != req.app_id:
            raise ValueError(f"Plan '{req.plan_id}' is invalid or inactive for app '{req.app_id}'.")

        # 2. Get App's encrypted credentials for this gateway
        config = await self.config_repo.get_by_app_and_gateway(req.app_id, req.gateway.value)
        if not config:
            raise ValueError(f"Gateway '{req.gateway.value}' is not configured or inactive for app '{req.app_id}'.")

        # 3. Instantiate Gateway using Factory
        gateway = PaymentGatewayFactory.get_gateway(req.gateway, config.credentials)

        # 4. Generate Internal Payment ID & Call Gateway
        internal_payment_id = f"pay_{uuid.uuid4().hex[:20]}"
        checkout_data = await gateway.create_order(
            internal_payment_id=internal_payment_id,
            amount=plan.amount,
            currency=plan.currency,
            plan_name=plan.name,
            return_url=req.return_url,
            cancel_url=req.cancel_url
        )

        # 5. Persist Payment in Database (PENDING)
        payment = Payment(
            id=internal_payment_id,
            app_id=req.app_id,
            user_id=req.user_id,
            plan_id=req.plan_id,
            gateway=req.gateway.value,
            amount=plan.amount,
            currency=plan.currency,
            gateway_order_id=checkout_data.gateway_order_id,
            status=PaymentStatus.PENDING.value,
            meta_data=req.metadata or {}
        )
        await self.payment_repo.create(payment)
        await self.session.commit()

        # 6. Return Normalized Response
        return CreatePaymentResponse(
            payment_id=internal_payment_id,
            app_id=req.app_id,
            user_id=req.user_id,
            plan_id=req.plan_id,
            amount=plan.amount,
            currency=plan.currency,
            gateway=req.gateway,
            status=payment.status,
            metadata=payment.meta_data or {},
            checkout=checkout_data
        )

    async def verify_payment(self, req: VerifyPaymentRequest) -> VerifyPaymentResponse:
        payment = await self.payment_repo.get_by_id(req.payment_id)
        if not payment or payment.app_id != req.app_id:
            raise ValueError(f"Payment '{req.payment_id}' not found.")

        if payment.status == PaymentStatus.SUCCESS.value:
            entitlement = await self.entitlement_repo.get_user_entitlement(payment.app_id, payment.user_id)
            return VerifyPaymentResponse(
                payment_id=payment.id,
                status=payment.status,
                is_valid=True,
                plan_id=payment.plan_id,
                expires_at=entitlement.expires_at if entitlement else None,
                message="Payment already verified and fulfilled."
            )

        config = await self.config_repo.get_by_app_and_gateway(req.app_id, req.gateway.value)
        if not config:
            raise ValueError(f"Gateway configuration for '{req.gateway.value}' not found.")

        gateway = PaymentGatewayFactory.get_gateway(req.gateway, config.credentials)

        is_valid = await gateway.verify_payment(req.payload)
        if not is_valid:
            payment.status = PaymentStatus.FAILED.value
            await self.payment_repo.update(payment)
            await self.session.commit()
            return VerifyPaymentResponse(
                payment_id=payment.id,
                status=payment.status,
                is_valid=False,
                plan_id=payment.plan_id,
                message="Payment verification failed or signature mismatch."
            )

        # Fulfill entitlement
        gateway_payment_id = req.payload.get("razorpay_payment_id") or req.payload.get("payment_intent") or req.payload.get("capture_id")
        entitlement = await self.fulfill_payment(payment, gateway_payment_id)

        return VerifyPaymentResponse(
            payment_id=payment.id,
            status=payment.status,
            is_valid=True,
            plan_id=payment.plan_id,
            expires_at=entitlement.expires_at,
            message="Payment successfully verified and plan activated."
        )

    async def process_webhook(self, gateway_type: str, app_id: str, raw_body: bytes, headers: Dict[str, str]) -> Dict[str, Any]:
        config = await self.config_repo.get_by_app_and_gateway(app_id, gateway_type)
        if not config:
            raise ValueError(f"Gateway config not found for app '{app_id}' and gateway '{gateway_type}'.")

        gateway = PaymentGatewayFactory.get_gateway(gateway_type, config.credentials)

        result = await gateway.parse_webhook(raw_body, headers)
        if result.get("is_paid"):
            gateway_order_id = result.get("gateway_order_id")
            if gateway_order_id:
                payment = await self.payment_repo.get_by_gateway_order_id(gateway_order_id)
                if payment and payment.status != PaymentStatus.SUCCESS.value:
                    await self.fulfill_payment(payment, result.get("gateway_payment_id"))

        return result

    async def fulfill_payment(self, payment: Payment, gateway_payment_id: Optional[str] = None) -> UserEntitlement:
        """Atomic fulfillment: updates payment status to SUCCESS and grants/extends user entitlement."""
        payment.status = PaymentStatus.SUCCESS.value
        if gateway_payment_id:
            payment.gateway_payment_id = gateway_payment_id
        await self.payment_repo.update(payment)

        # Calculate new validity window
        plan = await self.plan_repo.get_by_id(payment.plan_id)
        duration_days = plan.duration_days if plan else 30

        existing_entitlement = await self.entitlement_repo.get_user_entitlement(payment.app_id, payment.user_id)
        now = datetime.utcnow()

        if existing_entitlement and existing_entitlement.expires_at > now:
            base_date = existing_entitlement.expires_at
        else:
            base_date = now

        new_expires_at = base_date + timedelta(days=duration_days)

        if existing_entitlement:
            existing_entitlement.plan_id = payment.plan_id
            existing_entitlement.starts_at = now
            existing_entitlement.expires_at = new_expires_at
            existing_entitlement.status = EntitlementStatus.ACTIVE.value
            await self.entitlement_repo.update(existing_entitlement)
            entitlement = existing_entitlement
        else:
            entitlement = UserEntitlement(
                app_id=payment.app_id,
                user_id=payment.user_id,
                plan_id=payment.plan_id,
                starts_at=now,
                expires_at=new_expires_at,
                status=EntitlementStatus.ACTIVE.value
            )
            await self.entitlement_repo.create(entitlement)

        await self.session.commit()
        return entitlement

    async def get_payment(self, payment_id: str) -> Optional[Payment]:
        return await self.payment_repo.get_by_id(payment_id)

    async def get_user_payments(self, app_id: str, user_id: str) -> Sequence[Payment]:
        return await self.payment_repo.get_user_payments(app_id, user_id)

    async def get_paginated_payments(
        self,
        page: int = 1,
        page_size: int = 20,
        app_id: Optional[str] = None,
        user_id: Optional[str] = None,
        gateway: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None
    ) -> tuple[Sequence[Payment], int]:
        filters = []
        if app_id:
            filters.append(Payment.app_id == app_id)
        if user_id:
            filters.append(Payment.user_id == user_id)
        if gateway:
            filters.append(Payment.gateway == gateway)
        if status:
            filters.append(Payment.status == status)
        if search:
            filters.append(Payment.id.ilike(f"%{search}%") | Payment.user_id.ilike(f"%{search}%"))

        skip = (page - 1) * page_size
        total = await self.payment_repo.count(where_clauses=filters)
        items = await self.payment_repo.get_paginated(skip=skip, limit=page_size, order_by=Payment.created_at.desc(), where_clauses=filters)
        return items, total

    async def update_payment(self, payment_id: str, req: UpdatePaymentRequest) -> Payment:
        payment = await self.payment_repo.get_by_id(payment_id)
        if not payment:
            raise ValueError(f"Payment '{payment_id}' not found.")
        if req.status is not None:
            payment.status = req.status
        if req.metadata is not None:
            payment.meta_data = req.metadata
        await self.payment_repo.update(payment)
        await self.session.commit()
        return payment

    async def update_payment_status(self, payment_id: str, new_status: str) -> Payment:
        return await self.update_payment(payment_id, UpdatePaymentRequest(status=new_status))

