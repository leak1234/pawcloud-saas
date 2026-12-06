import unittest
from werkzeug.security import generate_password_hash
from app import create_app, db
from app.saas_admin.models import Clinica, Usuario
from app.clinica.clinica_models import Consulta, Dueno, Mascota, Servicio
from app.inventario.models import MovimientoInventario, ProductoInventario
from app.facturacion.models import DetalleFactura, Factura


class FacturacionModuloTestCase(unittest.TestCase):
    """Pruebas de integración para emisión, descuento de stock, anulación, PDF y permisos."""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.client = cls.app.test_client()
        cls.ctx = cls.app.app_context()
        cls.ctx.push()

        cls.c1 = Clinica(nombre_negocio='__Test Fac 1__', nit='TEST-FAC-1')
        cls.c2 = Clinica(nombre_negocio='__Test Fac 2__', nit='TEST-FAC-2')
        db.session.add_all([cls.c1, cls.c2])
        db.session.flush()

        pw = generate_password_hash('Secret123!')
        cls.u_admin = Usuario(
            clinica_id=cls.c1.id, nombre_completo='Admin Fac',
            email='admin@testfac.local', password_hash=pw, rol='admin', activo=True,
        )
        cls.u_cajero = Usuario(
            clinica_id=cls.c1.id, nombre_completo='Cajero Fac',
            email='cajero@testfac.local', password_hash=pw, rol='cajero', activo=True,
        )
        cls.u_vet = Usuario(
            clinica_id=cls.c1.id, nombre_completo='Vet Fac',
            email='vet@testfac.local', password_hash=pw, rol='veterinario', activo=True,
        )
        cls.u_admin2 = Usuario(
            clinica_id=cls.c2.id, nombre_completo='Admin Fac 2',
            email='admin2@testfac.local', password_hash=pw, rol='admin', activo=True,
        )
        db.session.add_all([cls.u_admin, cls.u_cajero, cls.u_vet, cls.u_admin2])
        db.session.commit()

        cls.h_admin = {'Authorization': f'Bearer {cls._login("admin@testfac.local")}'}
        cls.h_cajero = {'Authorization': f'Bearer {cls._login("cajero@testfac.local")}'}
        cls.h_vet = {'Authorization': f'Bearer {cls._login("vet@testfac.local")}'}
        cls.h_admin2 = {'Authorization': f'Bearer {cls._login("admin2@testfac.local")}'}

    @classmethod
    def _login(cls, email):
        res = cls.client.post('/api/admin/login', json={'email': email, 'password': 'Secret123!'})
        if res.status_code != 200:
            raise RuntimeError(f'Fallo login {email}: {res.get_json()}')
        return res.get_json()['token']

    def tearDown(self):
        db.session.rollback()
        ids = [self.c1.id, self.c2.id]
        fac_ids = [f.id for f in Factura.query.filter(Factura.clinica_id.in_(ids)).all()]
        if fac_ids:
            DetalleFactura.query.filter(DetalleFactura.factura_id.in_(fac_ids)).delete(synchronize_session=False)
            Factura.query.filter(Factura.id.in_(fac_ids)).delete(synchronize_session=False)
        dueno_ids = [d.id for d in Dueno.query.filter(Dueno.clinica_id.in_(ids)).all()]
        if dueno_ids:
            mascota_ids = [m.id for m in Mascota.query.filter(Mascota.dueno_id.in_(dueno_ids)).all()]
            if mascota_ids:
                Consulta.query.filter(Consulta.mascota_id.in_(mascota_ids)).delete(synchronize_session=False)
                Mascota.query.filter(Mascota.id.in_(mascota_ids)).delete(synchronize_session=False)
            Dueno.query.filter(Dueno.id.in_(dueno_ids)).delete(synchronize_session=False)
        MovimientoInventario.query.filter(MovimientoInventario.clinica_id.in_(ids)).delete(synchronize_session=False)
        ProductoInventario.query.filter(ProductoInventario.clinica_id.in_(ids)).delete(synchronize_session=False)
        Servicio.query.filter(Servicio.clinica_id.in_(ids)).delete(synchronize_session=False)
        db.session.commit()

    @classmethod
    def tearDownClass(cls):
        db.session.rollback()
        ids = [cls.c1.id, cls.c2.id]
        Usuario.query.filter(Usuario.clinica_id.in_(ids)).delete(synchronize_session=False)
        Clinica.query.filter(Clinica.id.in_(ids)).delete(synchronize_session=False)
        db.session.commit()
        cls.ctx.pop()

    def _preparar_catalogo(self):
        dueno = Dueno(clinica_id=self.c1.id, nombre_completo='Lucia Test', telefono='70012345')
        srv = Servicio(clinica_id=self.c1.id, nombre='Consulta Medica', precio_base=100.0, activo=True)
        prod = ProductoInventario(
            clinica_id=self.c1.id, nombre='Antiparasitario', categoria='Medicamento',
            unidad_medida='tableta', stock_actual=10, stock_minimo=2,
            precio_costo=10.0, precio_venta=25.0, activo=True,
        )
        db.session.add_all([dueno, srv, prod])
        db.session.commit()
        return dueno.id, srv.id, prod.id

    def test_permisos_y_aislamiento(self):
        self.assertEqual(self.client.get(f'/api/clinica/{self.c1.id}/facturacion').status_code, 401)
        self.assertEqual(
            self.client.get(f'/api/clinica/{self.c1.id}/facturacion', headers=self.h_vet).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(f'/api/clinica/{self.c1.id}/facturacion', headers=self.h_admin2).status_code,
            403,
        )

    def test_emitir_descuenta_stock_pdf_y_anular_repone(self):
        dueno_id, srv_id, prod_id = self._preparar_catalogo()

        # 1. Bloqueo por stock insuficiente
        res_insuf = self.client.post(
            f'/api/clinica/{self.c1.id}/facturacion',
            json={
                'dueno_id': dueno_id,
                'items': [{'tipo_item': 'producto', 'producto_id': prod_id, 'cantidad': 50}],
            },
            headers=self.h_cajero,
        )
        self.assertEqual(res_insuf.status_code, 400)

        # 2. Emisión por cajero (1 servicio 100 + 2 productos x 25 - desc 10 = 140)
        res_ok = self.client.post(
            f'/api/clinica/{self.c1.id}/facturacion',
            json={
                'dueno_id': dueno_id,
                'metodo_pago': 'QR / Transferencia',
                'descuento': 10,
                'items': [
                    {'tipo_item': 'servicio', 'servicio_id': srv_id, 'cantidad': 1},
                    {'tipo_item': 'producto', 'producto_id': prod_id, 'cantidad': 2},
                ],
            },
            headers=self.h_cajero,
        )
        self.assertEqual(res_ok.status_code, 201)
        fac = res_ok.get_json()['factura']
        self.assertEqual(fac['numero_factura'], 'FAC-00001')
        self.assertEqual(fac['subtotal'], 150.0)
        self.assertEqual(fac['total'], 140.0)
        self.assertEqual(fac['usuario_nombre'], 'Cajero Fac')

        # Verificar descuento en inventario y Kardex
        prod_db = db.session.get(ProductoInventario, prod_id)
        self.assertEqual(prod_db.stock_actual, 8)
        movs = MovimientoInventario.query.filter_by(producto_id=prod_id).all()
        self.assertEqual(len(movs), 1)
        self.assertEqual(movs[0].tipo, 'salida')

        # 3. Comprobante PDF
        res_pdf = self.client.get(
            f'/api/clinica/{self.c1.id}/facturacion/{fac["id"]}/pdf',
            headers=self.h_cajero,
        )
        self.assertEqual(res_pdf.status_code, 200)
        self.assertEqual(res_pdf.mimetype, 'application/pdf')

        # 4. Anulación solo admin + reposición de stock
        self.assertEqual(
            self.client.patch(
                f'/api/clinica/{self.c1.id}/facturacion/{fac["id"]}/anular',
                headers=self.h_cajero,
            ).status_code,
            403,
        )
        res_anular = self.client.patch(
            f'/api/clinica/{self.c1.id}/facturacion/{fac["id"]}/anular',
            headers=self.h_admin,
        )
        self.assertEqual(res_anular.status_code, 200)
        self.assertEqual(res_anular.get_json()['factura']['estado'], 'anulada')

        db.session.refresh(prod_db)
        self.assertEqual(prod_db.stock_actual, 10)
        movs_despues = MovimientoInventario.query.filter_by(producto_id=prod_id).order_by(MovimientoInventario.id.asc()).all()
        self.assertEqual(len(movs_despues), 2)
        self.assertEqual(movs_despues[1].tipo, 'entrada')

    def test_bloquea_producto_no_vendible_y_vincula_consulta(self):
        from app.clinica.clinica_models import Consulta, Mascota

        dueno_id, srv_id, _ = self._preparar_catalogo()
        mascota = Mascota(dueno_id=dueno_id, nombre='Rex', especie='Perro', genero='Macho', activo=True)
        db.session.add(mascota)
        insumo = ProductoInventario(
            clinica_id=self.c1.id, nombre='Jeringa 5ml', categoria='Insumo Clínico',
            unidad_medida='unidad', stock_actual=20, stock_minimo=5,
            precio_costo=1.0, precio_venta=3.0, vendible=False, activo=True,
        )
        db.session.add(insumo)
        db.session.commit()

        # 1. No vendible no sale con ?vendible=true y falla si se intenta facturar (400)
        inv_vendibles = self.client.get(
            f'/api/clinica/{self.c1.id}/inventario?vendible=true',
            headers=self.h_cajero,
        ).get_json()['productos']
        self.assertFalse(any(p['id'] == insumo.id for p in inv_vendibles))

        res_no_vendible = self.client.post(
            f'/api/clinica/{self.c1.id}/facturacion',
            json={'items': [{'tipo_item': 'producto', 'producto_id': insumo.id, 'cantidad': 1}]},
            headers=self.h_cajero,
        )
        self.assertEqual(res_no_vendible.status_code, 400)

        # 2. Consulta completada consumiendo insumo interno -> aparece en consultas pendientes y se cobra una sola vez
        res_cons = self.client.post(
            f'/api/clinica/{self.c1.id}/mascotas/{mascota.id}/consultas',
            json={
                'motivo': 'Vacunación',
                'servicio_id': srv_id,
                'insumos_usados': [{'producto_id': insumo.id, 'cantidad': 2}],
            },
            headers=self.h_vet,
        )
        self.assertEqual(res_cons.status_code, 201)
        db.session.refresh(insumo)
        self.assertEqual(insumo.stock_actual, 18)

        pendientes = self.client.get(
            f'/api/clinica/{self.c1.id}/facturacion/consultas-pendientes',
            headers=self.h_cajero,
        ).get_json()
        self.assertEqual(len(pendientes), 1)
        consulta_id = pendientes[0]['id']

        res_fac = self.client.post(
            f'/api/clinica/{self.c1.id}/facturacion',
            json={
                'dueno_id': dueno_id,
                'consulta_id': consulta_id,
                'items': [{'tipo_item': 'servicio', 'servicio_id': srv_id, 'cantidad': 1}],
            },
            headers=self.h_cajero,
        )
        self.assertEqual(res_fac.status_code, 201)

        # Ya no aparece en pendientes y no permite doble cobro (409)
        pendientes_despues = self.client.get(
            f'/api/clinica/{self.c1.id}/facturacion/consultas-pendientes',
            headers=self.h_cajero,
        ).get_json()
        self.assertEqual(len(pendientes_despues), 0)

        res_dup = self.client.post(
            f'/api/clinica/{self.c1.id}/facturacion',
            json={
                'dueno_id': dueno_id,
                'consulta_id': consulta_id,
                'items': [{'tipo_item': 'servicio', 'servicio_id': srv_id, 'cantidad': 1}],
            },
            headers=self.h_cajero,
        )
        self.assertEqual(res_dup.status_code, 409)


if __name__ == '__main__':
    unittest.main()
