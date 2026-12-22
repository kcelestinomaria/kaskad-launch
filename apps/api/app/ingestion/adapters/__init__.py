from .attack import Attack
from .csaf import CisaCsaf
from .epss import Epss
from .eurepoc import Eurepoc
from .feeds import AGENCIES, NEWS, CertSeDigest
from .kev import Kev
from .log4j import Log4j
from .nvd import Nvd
from .synthetic import Synthetic


def registry() -> dict:
    """Fresh adapters in dependency order: catalogues first, then sources queried by what is already known."""
    items = [Synthetic(), Kev(), Attack(), Eurepoc(), Log4j(), CisaCsaf(), *AGENCIES, CertSeDigest(), *NEWS, Nvd(), Epss()]
    return {a.info.id: a for a in items}
