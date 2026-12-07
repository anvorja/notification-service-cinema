"""Composición: conecta cada puerto del dominio con su adaptador. Es el único lugar que conoce a todos."""
from notification.app_service.settings import settings
from notification.domain.usecase.notify_password_reset import NotifyPasswordResetUseCase
from notification.domain.usecase.notify_purchase import NotifyPurchaseUseCase
from notification.domain.usecase.notify_refund import NotifyRefundUseCase
from notification.infrastructure.driven_adapters.smtp_mailer import SmtpMailer
from notification.infrastructure.entry_points.password_reset_events import on_password_reset_requested
from notification.infrastructure.entry_points.purchase_events import on_purchase_confirmed
from notification.infrastructure.entry_points.refund_events import on_order_refunded

mailer = SmtpMailer(settings)
notify_purchase = NotifyPurchaseUseCase(mailer)
purchase_confirmed = on_purchase_confirmed(notify_purchase)
order_refunded = on_order_refunded(NotifyRefundUseCase(mailer))
password_reset_requested = on_password_reset_requested(NotifyPasswordResetUseCase(mailer))
