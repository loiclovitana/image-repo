from logging.config import dictConfig

from imarepo.api.settings import settings


def setup_logging() -> None:
    log_format = "%(asctime)s [%(levelname)s %(name)s] %(message)s"

    config = {
        "version": 1,
        "disable_existing_loggers": True,
        "formatters": {
            "standard": {"format": log_format, "datefmt": "%Y-%m-%d %H:%M:%S"}
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "level": settings.server.log_level,
                "formatter": "standard",
                "stream": "ext://sys.stdout",
            }
        },
        "loggers": {
            "imarepo": {
                "level": settings.server.log_level,
                "handlers": ["console"],
                "propagate": False,
            }
        },
        "root": {"level": settings.server.log_level, "handlers": ["console"]},
    }

    dictConfig(config)
