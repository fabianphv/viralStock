import logging
import re


PRIVATE_PATH = re.compile(
    r"(/cuenta/fuentes/mercadolibre/retorno/)\?[^\s]*"
    r"|(/cuenta/recuperar/)[^/?\s]+/[^/?\s]+[^\s]*"
    r"|(/negocios/cotizaciones/[^\s?]*)\?[^\s]*"
)


class RedactOAuthReturn(logging.Filter):
    def filter(self, record):
        if isinstance(record.args, tuple):
            record.args = tuple(
                PRIVATE_PATH.sub(lambda match: next(group for group in match.groups() if group) + "[privado]", value)
                if isinstance(value, str) else value
                for value in record.args
            )
        return True

