from flask import Blueprint

inventario_bp = Blueprint('inventario', __name__)

from . import productos_routes
from . import movimientos_routes
