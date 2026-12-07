"""Lo que puede salir mal al avisar, en el idioma del negocio: el adaptador traduce el error técnico a uno de estos."""


class MailUnavailable(Exception):
    """El correo no salió, pero puede salir más tarde: el proveedor está caído o se agotó su cupo del día."""


class MailRejected(Exception):
    """Este correo nunca va a salir, por ejemplo porque la dirección no existe: reintentar no sirve."""
