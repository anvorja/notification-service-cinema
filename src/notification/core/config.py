# src/notification/core/config.py — LEGADO: la configuración vive ahora en app_service/settings.py. Se queda este
# alias mientras quede código de antes que la importe desde aquí; se borra cuando migre el último.
from notification.app_service.settings import Settings, settings

__all__ = ["Settings", "settings"]
