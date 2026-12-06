import unittest
from werkzeug.security import generate_password_hash
from app import create_app, db
from app.saas_admin.models import Clinica, Usuario
from app.inventario.models import ProductoInventario, MovimientoInventario


class InventarioModuloTestCase(unittest.TestCase):
    """Pruebas de integración para CRUD, movimientos, JWT y aislamiento de inventario."""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.client = cls.app.test_client()
        cls.ctx = cls.app.app_context()
        cls.ctx.push()

        cls.c1 = Clinica(nombre_negocio='__Test Inv Clinica 1__', nit='TEST-INV-C1')
        cls.c2 = Clinica(nombre_negocio='__Test Inv Clinica 2__', nit='TEST-INV-C2')
        db.session.add_all([cls.c1, cls.c2])
        db.session.flush()

        pw = generate_password_hash('Secret123!')
        cls.u_admin1 = Usuario(
            clinica_id=cls.c1.id,
            nombre_completo='Admin Uno',
            email='admin1@testinv.local',
            password_hash=pw,
            rol='admin',
            activo=True,
        )
        cls.u_vet1 = Usuario(
            clinica_id=cls.c1.id,
            nombre_completo='Vet Uno',
            email='vet1@testinv.local',
            password_hash=pw,
            rol='veterinario',
            activo=True,
        )
        cls.u_admin2 = Usuario(
            clinica_id=cls.c2.id,
            nombre_completo='Admin Dos',
            email='admin2@testinv.local',
            password_hash=pw,
            rol='admin',
            activo=True,
        )
        db.session.add_all([cls.u_admin1, cls.u_vet1, cls.u_admin2])
        db.session.commit()

        cls.headers_admin1 = {'Authorization': f'Bearer {cls._login("admin1@testinv.local")}'}
        cls.headers_vet1 = {'Authorization': f'Bearer {cls._login("vet1@testinv.local")}'}
        cls.headers_admin2 = {'Authorization': f'Bearer {cls._login("admin2@testinv.local")}'}

    @classmethod
    def _login(cls, email):
        res = cls.client.post('/api/admin/login', json={'email': email, 'password': 'Secret123!'})
        if res.status_code != 200:
            raise RuntimeError(f'Fallo login de prueba para {email}: {res.get_json()}')
        return res.get_json()['token']

    def tearDown(self):
        db.session.rollback()
        ids = [self.c1.id, self.c2.id]
        MovimientoInventario.query.filter(MovimientoInventario.clinica_id.in_(ids)).delete(synchronize_session=False)
        ProductoInventario.query.filter(ProductoInventario.clinica_id.in_(ids)).delete(synchronize_session=False)
        db.session.commit()

    @classmethod
    def tearDownClass(cls):
        db.session.rollback()
        ids = [cls.c1.id, cls.c2.id]
        MovimientoInventario.query.filter(MovimientoInventario.clinica_id.in_(ids)).delete(synchronize_session=False)
        ProductoInventario.query.filter(ProductoInventario.clinica_id.in_(ids)).delete(synchronize_session=False)
        Usuario.query.filter(Usuario.clinica_id.in_(ids)).delete(synchronize_session=False)
        Clinica.query.filter(Clinica.id.in_(ids)).delete(synchronize_session=False)
        db.session.commit()
        cls.ctx.pop()

    def _crear_producto(self, clinica_id, headers, **overrides):
        payload = {
            'codigo_sku': 'SKU-TEST-1',
            'nombre': 'Vacuna Sextuple Test',
            'categoria': 'Vacuna',
            'unidad_medida': 'frasco',
            'stock_actual': 10,
            'stock_minimo': 5,
            'precio_costo': 30.0,
            'precio_venta': 60.0,
        }
        payload.update(overrides)
        return self.client.post(f'/api/clinica/{clinica_id}/inventario', json=payload, headers=headers)

    def test_requiere_token_jwt(self):
        res = self.client.get(f'/api/clinica/{self.c1.id}/inventario')
        self.assertEqual(res.status_code, 401)

    def test_creacion_y_sku_unico_por_clinica(self):
        res_vet = self._crear_producto(self.c1.id, self.headers_vet1)
        self.assertEqual(res_vet.status_code, 403)

        res_ok = self._crear_producto(self.c1.id, self.headers_admin1)
        self.assertEqual(res_ok.status_code, 201)

        res_dup = self._crear_producto(self.c1.id, self.headers_admin1)
        self.assertEqual(res_dup.status_code, 409)

        res_otra_clinica = self._crear_producto(self.c2.id, self.headers_admin2)
        self.assertEqual(res_otra_clinica.status_code, 201)

    def test_aislamiento_clinicas_y_ocultacion_de_costos(self):
        self._crear_producto(self.c1.id, self.headers_admin1, codigo_sku='SKU-C1')
        self._crear_producto(self.c2.id, self.headers_admin2, codigo_sku='SKU-C2')

        res_admin = self.client.get(f'/api/clinica/{self.c1.id}/inventario', headers=self.headers_admin1)
        self.assertEqual(res_admin.status_code, 200)
        data_admin = res_admin.get_json()
        self.assertEqual(len(data_admin['productos']), 1)
        self.assertEqual(data_admin['productos'][0]['codigo_sku'], 'SKU-C1')
        self.assertIn('precio_costo', data_admin['productos'][0])
        self.assertIn('valor_costo', data_admin['resumen'])

        res_vet = self.client.get(f'/api/clinica/{self.c1.id}/inventario', headers=self.headers_vet1)
        self.assertEqual(res_vet.status_code, 200)
        data_vet = res_vet.get_json()
        self.assertNotIn('precio_costo', data_vet['productos'][0])
        self.assertNotIn('valor_costo', data_vet['resumen'])

        res_cross = self.client.get(f'/api/clinica/{self.c1.id}/inventario', headers=self.headers_admin2)
        self.assertEqual(res_cross.status_code, 403)

    def test_edicion_precios_solo_admin(self):
        p_id = self._crear_producto(self.c1.id, self.headers_admin1).get_json()['producto']['id']

        res_vet = self.client.put(
            f'/api/clinica/{self.c1.id}/inventario/{p_id}',
            json={'precio_venta': 75.0},
            headers=self.headers_vet1,
        )
        self.assertEqual(res_vet.status_code, 403)

        res_admin = self.client.put(
            f'/api/clinica/{self.c1.id}/inventario/{p_id}',
            json={'precio_venta': 75.0},
            headers=self.headers_admin1,
        )
        self.assertEqual(res_admin.status_code, 200)
        self.assertEqual(res_admin.get_json()['producto']['precio_venta'], 75.0)

    def test_movimientos_y_kardex(self):
        p_id = self._crear_producto(self.c1.id, self.headers_admin1).get_json()['producto']['id']

        res_salida = self.client.post(
            f'/api/clinica/{self.c1.id}/inventario/{p_id}/movimiento',
            json={'tipo': 'salida', 'cantidad': 3, 'motivo': 'Consulta'},
            headers=self.headers_vet1,
        )
        self.assertEqual(res_salida.status_code, 201)
        self.assertEqual(res_salida.get_json()['producto']['stock_actual'], 7)

        res_insuf = self.client.post(
            f'/api/clinica/{self.c1.id}/inventario/{p_id}/movimiento',
            json={'tipo': 'salida', 'cantidad': 99},
            headers=self.headers_vet1,
        )
        self.assertEqual(res_insuf.status_code, 400)

        res_entrada = self.client.post(
            f'/api/clinica/{self.c1.id}/inventario/{p_id}/movimiento',
            json={'tipo': 'entrada', 'cantidad': 5},
            headers=self.headers_vet1,
        )
        self.assertEqual(res_entrada.status_code, 201)
        self.assertEqual(res_entrada.get_json()['producto']['stock_actual'], 12)

        res_ajuste = self.client.post(
            f'/api/clinica/{self.c1.id}/inventario/{p_id}/movimiento',
            json={'tipo': 'ajuste', 'cantidad': 9, 'motivo': 'Conteo físico'},
            headers=self.headers_admin1,
        )
        self.assertEqual(res_ajuste.status_code, 201)
        self.assertEqual(res_ajuste.get_json()['producto']['stock_actual'], 9)

        movs = self.client.get(
            f'/api/clinica/{self.c1.id}/inventario/{p_id}/movimientos',
            headers=self.headers_vet1,
        ).get_json()
        self.assertEqual(len(movs), 4)
        self.assertEqual(movs[0]['usuario_nombre'], 'Admin Uno')
        self.assertEqual(movs[1]['usuario_nombre'], 'Vet Uno')

    def test_papelera_y_restauracion_solo_admin(self):
        p_id = self._crear_producto(self.c1.id, self.headers_admin1).get_json()['producto']['id']

        self.assertEqual(
            self.client.delete(f'/api/clinica/{self.c1.id}/inventario/{p_id}', headers=self.headers_vet1).status_code,
            403,
        )
        self.assertEqual(
            self.client.delete(f'/api/clinica/{self.c1.id}/inventario/{p_id}', headers=self.headers_admin1).status_code,
            200,
        )

        activos = self.client.get(f'/api/clinica/{self.c1.id}/inventario', headers=self.headers_admin1).get_json()
        inactivos = self.client.get(
            f'/api/clinica/{self.c1.id}/inventario?estado=inactivos',
            headers=self.headers_admin1,
        ).get_json()
        self.assertEqual(len(activos['productos']), 0)
        self.assertEqual(len(inactivos['productos']), 1)

        self.assertEqual(
            self.client.patch(
                f'/api/clinica/{self.c1.id}/inventario/{p_id}/restaurar',
                headers=self.headers_vet1,
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.patch(
                f'/api/clinica/{self.c1.id}/inventario/{p_id}/restaurar',
                headers=self.headers_admin1,
            ).status_code,
            200,
        )

        activos_despues = self.client.get(
            f'/api/clinica/{self.c1.id}/inventario',
            headers=self.headers_admin1,
        ).get_json()
        self.assertEqual(len(activos_despues['productos']), 1)


if __name__ == '__main__':
    unittest.main()
