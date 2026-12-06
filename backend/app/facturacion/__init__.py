from flask import Blueprint

facturacion_bp = Blueprint('facturacion', __name__)

from . import facturas_routes
from . import reportes_routes
