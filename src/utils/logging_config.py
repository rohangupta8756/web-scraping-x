
import structlog, logging
def configure():
    logging.basicConfig(level=logging.INFO)
    structlog.configure(processors=[structlog.processors.JSONRenderer()])
