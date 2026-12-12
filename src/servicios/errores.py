from contextlib import contextmanager

from azure.core.exceptions import AzureError, HttpResponseError


class ErrorServicio(Exception):
    pass


def mensaje_http(servicio, estado):
    if estado in (401, 403):
        return f"{servicio}: revisa la clave, los permisos y la región del recurso."
    if estado == 404:
        return f"{servicio}: revisa el punto de conexión y que el recurso, contenedor o despliegue exista."
    if estado == 429:
        return f"{servicio}: límite de peticiones o cuota agotada. Espera y revisa la cuota en Azure."
    if estado in (400, 413, 415):
        return f"{servicio}: revisa la región, el formato y los límites de entrada del recurso."
    return f"{servicio}: el servicio no está disponible en este momento. Inténtalo de nuevo."


@contextmanager
def capturar_errores_azure(servicio):
    try:
        yield
    except HttpResponseError as error:
        raise ErrorServicio(mensaje_http(servicio, error.status_code)) from None
    except AzureError:
        raise ErrorServicio(mensaje_http(servicio, None)) from None
    except ValueError:
        raise ErrorServicio(f"{servicio}: revisa la configuración del recurso.") from None
