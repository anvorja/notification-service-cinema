"""Composición: conecta cada puerto del dominio con su adaptador. Es el único lugar que conoce a todos."""
from notification.app_service.settings import settings
from notification.domain.usecase.notify_purchase import NotifyPurchaseUseCase
from notification.infrastructure.driven_adapters.smtp_mailer import SmtpMailer
from notification.infrastructure.entry_points.purchase_events import on_purchase_confirmed

mailer = SmtpMailer(settings)
notify_purchase = NotifyPurchaseUseCase(mailer)
purchase_confirmed = on_purchase_confirmed(notify_purchase)
