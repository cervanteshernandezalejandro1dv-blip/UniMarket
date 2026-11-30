from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from PIL import Image, ImageDraw

from principal.models import (
    Perfil,
    Categoria,
    Publicacion,
    Pedido,
    PedidoDetalle,
    Resena,
    Notificacion,
    MensajeContacto,
    Mensaje,
)

User = get_user_model()

PASSWORD = "unimarket123"

CATEGORIAS = [
    ("Libros", "Libros y material bibliográfico.", "📚"),
    ("Apuntes", "Apuntes, resúmenes y guías.", "📝"),
    ("Electrónicos", "Calculadoras, laptops y accesorios.", "💻"),
    ("Comida", "Comida preparada y snacks.", "🌮"),
    ("Postres", "Repostería y dulces.", "🧁"),
    ("Bebidas", "Café, jugos y bebidas.", "☕"),
    ("Tutorías", "Asesorías y apoyo académico.", "🎓"),
    ("Diseño", "Diseño gráfico y creativo.", "🎨"),
    ("Accesorios", "Mochilas, fundas y accesorios.", "🎒"),
    ("Snacks", "Botanas y antojos.", "🍿"),
    ("Soporte", "Reparación y soporte técnico.", "🛠️"),
]

USUARIOS = [
    # username, nombre, apellido, rol, carrera, verificado
    ("alejandro", "Alejandro", "Cervantes", "COMPRADOR", "Ingeniería en Sistemas", True),
    ("daniel", "Daniel", "Morales", "VENDEDOR", "Ingeniería en Sistemas", True),
    ("ana", "Ana", "Ramírez", "VENDEDOR", "Ingeniería Industrial", True),
    ("luis", "Luis", "Torres", "COMPRADOR", "Ingeniería Mecánica", True),
    ("sofia", "Sofía", "García", "VENDEDOR", "Ingeniería en Sistemas", True),
    ("elena", "Elena", "Vargas", "VENDEDOR", "Matemáticas", True),
    ("maria", "María", "Pérez", "VENDEDOR", "Gastronomía", False),
    ("carlos", "Carlos", "Núñez", "VENDEDOR", "Ingeniería Industrial", False),
    ("ivan", "Iván", "Rojas", "VENDEDOR", "Diseño Gráfico", True),
]

# titulo, categoria, tipo, condicion, emoji, precio, stock, vendedor, punto, descripcion
PUBLICACIONES = [
    ("Calculadora científica", "Electrónicos", "PRODUCTO", "USADO", "🧮", "150", 2, "daniel", "BIBLIOTECA", "Casio fx-991 con estuche y manual. Se usó un semestre."),
    ("Cálculo de Stewart", "Libros", "PRODUCTO", "USADO", "📘", "200", 1, "luis", "BIBLIOTECA", "Edición usada, con subrayado ligero. Sirve para Cálculo I y II."),
    ("Laptop para prácticas", "Electrónicos", "PRODUCTO", "USADO", "💻", "5000", 1, "sofia", "SISTEMAS", "i5, 8 GB de RAM y SSD. Lista para programar y llevar a laboratorio."),
    ("Apuntes de Cálculo II", "Apuntes", "PRODUCTO", "USADO", "📎", "120", 0, "daniel", "BIBLIOTECA", "Resumen de las unidades 1 a 5, con ejercicios resueltos."),
    ("Tacos de guisado", "Comida", "COMIDA", "NO_APLICA", "🌮", "45", 8, "ana", "PATIO", "Orden de 4 tacos. Entrego en el patio durante el receso."),
    ("Café de olla", "Bebidas", "COMIDA", "NO_APLICA", "☕", "25", 20, "ana", "CAFETERIA", "Vaso de 355 ml, recién hecho."),
    ("Brownies de chocolate", "Postres", "COMIDA", "NO_APLICA", "🧁", "32", 12, "maria", "CAFETERIA", "Pieza recién horneada, con nuez opcional."),
    ("Sándwich de pavo", "Comida", "COMIDA", "NO_APLICA", "🥪", "36", 10, "carlos", "PATIO", "Pan integral, pavo, lechuga y jitomate. Listo para llevar."),
    ("Tutoría de Estructura de datos", "Tutorías", "SERVICIO", "NO_APLICA", "🎓", "180", None, "elena", "BIBLIOTECA", "Sesión de una hora, ejemplos y ejercicios de árboles y grafos."),
    ("Logo para prototipo", "Diseño", "SERVICIO", "NO_APLICA", "🎨", "225", None, "ivan", "SISTEMAS", "Identidad visual para proyectos de clase, entrega en PNG y SVG."),
    ("Apoyo en Django", "Tutorías", "SERVICIO", "NO_APLICA", "💻", "160", None, "elena", "BIBLIOTECA", "Revisión de modelos, vistas, URLs y plantillas de tu proyecto."),
    ("Asesoría de dibujo técnico", "Diseño", "SERVICIO", "NO_APLICA", "📐", "145", None, "sofia", "SISTEMAS", "Planos, normas básicas y corrección de láminas."),
    ("Libro de física usado", "Libros", "PRODUCTO", "USADO", "📘", "160", 1, "luis", "BIBLIOTECA", "Serway, cubiertas en buen estado."),
    ("Audífonos inalámbricos", "Electrónicos", "PRODUCTO", "USADO", "🎧", "290", 1, "sofia", "CAFETERIA", "Para estudiar en la biblioteca, con estuche de carga."),
    ("Pay de queso", "Postres", "COMIDA", "NO_APLICA", "🧁", "36", 6, "maria", "CAFETERIA", "Rebanada individual, receta de la abuela."),
    ("Mix de botana", "Comida", "COMIDA", "NO_APLICA", "🥨", "27", 15, "carlos", "PATIO", "Bolsa para compartir en el taller."),
    ("Diseño de cartel", "Diseño", "SERVICIO", "NO_APLICA", "🎨", "225", None, "ivan", "SISTEMAS", "Cartel para feria de proyectos, entrega digital."),
    ("Asesoría de circuitos", "Tutorías", "SERVICIO", "NO_APLICA", "📐", "155", None, "sofia", "SISTEMAS", "Práctica de laboratorio y revisión de cálculos."),

    # Más productos
    ("Calculadora gráfica", "Electrónicos", "PRODUCTO", "USADO", "🧮", "350", 2, "sofia", "BIBLIOTECA", "Calculadora graficadora con cable y estuche."),
    ("Memoria USB 64 GB", "Electrónicos", "PRODUCTO", "NUEVO", "💾", "120", 6, "daniel", "SISTEMAS", "Memoria USB 3.0, nueva y sellada."),
    ("Mochila para laptop", "Accesorios", "PRODUCTO", "USADO", "🎒", "280", 3, "ivan", "SISTEMAS", "Mochila acolchada para laptop de 14 pulgadas."),
    ("Libro de álgebra", "Libros", "PRODUCTO", "USADO", "📘", "140", 2, "luis", "BIBLIOTECA", "Álgebra de Baldor, pasta blanda y buen estado."),
    ("Apuntes de Física", "Apuntes", "PRODUCTO", "USADO", "📝", "90", 5, "elena", "BIBLIOTECA", "Apuntes completos de mecánica y laboratorio."),
    ("Laptop HP 14", "Electrónicos", "PRODUCTO", "USADO", "💻", "4200", 1, "sofia", "SISTEMAS", "Laptop HP con 8 GB de RAM y SSD, ideal para clases."),
    ("Funda para tablet", "Accesorios", "PRODUCTO", "NUEVO", "👜", "150", 4, "ivan", "CAFETERIA", "Funda protectora con espacio para lápiz."),

    # Más comida
    ("Torta de jamón", "Comida", "COMIDA", "NO_APLICA", "🥪", "35", 10, "ana", "PATIO", "Torta recién hecha con jamón, queso y verduras."),
    ("Tamales de rajas", "Comida", "COMIDA", "NO_APLICA", "🫔", "20", 15, "maria", "CAFETERIA", "Tamal caliente con rajas y queso."),
    ("Pizza personal", "Comida", "COMIDA", "NO_APLICA", "🍕", "45", 8, "carlos", "PATIO", "Pizza individual recién horneada."),
    ("Sushi 8 piezas", "Comida", "COMIDA", "NO_APLICA", "🍣", "70", 5, "carlos", "PATIO", "Orden de 8 piezas surtidas, preparada al momento."),
    ("Gelatina de fresa", "Postres", "COMIDA", "NO_APLICA", "🍮", "15", 12, "maria", "CAFETERIA", "Gelatina individual con crema."),
    ("Frappé de café", "Bebidas", "COMIDA", "NO_APLICA", "🧋", "35", 10, "ana", "CAFETERIA", "Frappé frío de café con leche."),

    # Más servicios
    ("Tutoría de Física", "Tutorías", "SERVICIO", "NO_APLICA", "🧪", "170", None, "elena", "BIBLIOTECA", "Repaso de mecánica, energía y ejercicios de examen."),
    ("Asesoría de tesis", "Tutorías", "SERVICIO", "NO_APLICA", "📄", "250", None, "elena", "BIBLIOTECA", "Acompañamiento para estructurar y revisar tu proyecto."),
    ("Edición de video", "Diseño", "SERVICIO", "NO_APLICA", "🎬", "300", None, "ivan", "SISTEMAS", "Edición de video para proyectos o exposiciones."),
    ("Reparación de laptop", "Soporte", "SERVICIO", "NO_APLICA", "🛠️", "220", None, "sofia", "SISTEMAS", "Diagnóstico, limpieza y mantenimiento básico."),
    ("Diseño de presentación", "Diseño", "SERVICIO", "NO_APLICA", "📊", "180", None, "ivan", "SISTEMAS", "Presentaciones limpias para clases y proyectos."),
    ("Instalación de software", "Soporte", "SERVICIO", "NO_APLICA", "💽", "130", None, "daniel", "SISTEMAS", "Instalación y configuración de programas escolares."),
    ("Logo para negocio", "Diseño", "SERVICIO", "NO_APLICA", "🎨", "280", None, "ivan", "SISTEMAS", "Identidad visual para emprendimientos del campus."),
]


class Command(BaseCommand):
    help = "Carga usuarios, categorías, publicaciones y pedidos de ejemplo de UniMarket."

    @transaction.atomic
    def handle(self, *args, **options):
        # Administrador
        admin_user, creado = User.objects.get_or_create(
            username="admin",
            defaults={"email": "admin@itp.edu.mx", "is_staff": True, "is_superuser": True},
        )
        if creado:
            admin_user.set_password("admin123")
            admin_user.save()
        Perfil.objects.get_or_create(
            usuario=admin_user,
            defaults={"rol": "ADMIN", "carrera": "Administración", "verificado": True},
        )

        usuarios = {}
        for username, nombre, apellido, rol, carrera, verificado in USUARIOS:
            user, creado = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": nombre,
                    "last_name": apellido,
                    "email": f"{username}@itp.edu.mx",
                },
            )
            if creado:
                user.set_password(PASSWORD)
                user.save()
            Perfil.objects.update_or_create(
                usuario=user,
                defaults={
                    "rol": rol,
                    "carrera": carrera,
                    "correo_institucional": f"{username}@itp.edu.mx",
                    "verificado": verificado,
                    "estado_verificacion": "APROBADO" if verificado else "PENDIENTE",
                },
            )
            usuarios[username] = user

        # Credenciales de ejemplo para que el admin tenga solicitudes visibles
        for username in ("maria", "carlos"):
            perfil_ejemplo = Perfil.objects.get(usuario=usuarios[username])

            if not perfil_ejemplo.credencial:
                imagen = Image.new("RGB", (640, 400), (232, 246, 238))
                dibujo = ImageDraw.Draw(imagen)
                dibujo.rectangle((18, 18, 622, 382), outline=(15, 122, 83), width=4)
                dibujo.text((40, 45), "INSTITUTO TECNOLOGICO DE PACHUCA", fill=(11, 61, 42))
                dibujo.text((40, 95), "CREDENCIAL DE ESTUDIANTE", fill=(15, 122, 83))
                dibujo.text(
                    (40, 165),
                    perfil_ejemplo.usuario.get_full_name() or username,
                    fill=(23, 32, 51),
                )
                dibujo.text((40, 215), perfil_ejemplo.carrera or "Estudiante", fill=(23, 32, 51))
                dibujo.text((40, 265), f"Matricula: {username.upper()}-2026", fill=(23, 32, 51))
                dibujo.text((40, 330), "Credencial de demostracion", fill=(93, 109, 132))

                buffer = BytesIO()
                imagen.save(buffer, format="JPEG")
                perfil_ejemplo.credencial.save(
                    f"credencial_{username}.jpg",
                    ContentFile(buffer.getvalue()),
                    save=False,
                )
                perfil_ejemplo.estado_verificacion = "PENDIENTE"
                perfil_ejemplo.verificado = False
                perfil_ejemplo.save()

        categorias = {}
        for nombre, descripcion, icono in CATEGORIAS:
            cat, _ = Categoria.objects.update_or_create(
                nombre=nombre,
                defaults={"descripcion": descripcion, "icono": icono, "activa": True},
            )
            categorias[nombre] = cat

        publicaciones = {}
        for (
            titulo,
            categoria,
            tipo,
            condicion,
            emoji,
            precio,
            stock,
            vendedor,
            punto,
            descripcion,
        ) in PUBLICACIONES:
            pub, _ = Publicacion.objects.update_or_create(
                titulo=titulo,
                vendedor=usuarios[vendedor],
                defaults={
                    "categoria": categorias[categoria],
                    "tipo": tipo,
                    "condicion": condicion,
                    "emoji": emoji,
                    "precio_vendedor": Decimal(precio),
                    "stock": stock,
                    "punto_entrega": punto,
                    "descripcion": descripcion,
                    "activa": True,
                },
            )
            publicaciones[titulo] = pub

        # Pedidos de ejemplo
        pedidos_demo = [
            ("UM-1042", "luis", "daniel", "Calculadora científica", "PENDIENTE", "BIBLIOTECA", "TARJETA", "PAGADO"),
            ("UM-1050", "alejandro", "ana", "Tacos de guisado", "LISTO", "PATIO", "EFECTIVO", "PENDIENTE"),
            ("UM-1030", "alejandro", "daniel", "Apuntes de Cálculo II", "ENTREGADO", "BIBLIOTECA", "TARJETA", "PAGADO"),
        ]

        for folio, comprador, vendedor, titulo, estado, punto, metodo, pago in pedidos_demo:
            pub = publicaciones[titulo]
            pedido, creado = Pedido.objects.get_or_create(
                folio=folio,
                defaults={
                    "comprador": usuarios[comprador],
                    "vendedor": usuarios[vendedor],
                    "grupo": f"SEED-{folio[-4:]}",
                    "estado": estado,
                    "punto_entrega": punto,
                    "metodo_pago": metodo,
                    "estado_pago": pago,
                    "subtotal": pub.precio_vendedor,
                    "comision": pub.monto_comision,
                    "total": pub.precio_final,
                },
            )
            if creado:
                PedidoDetalle.objects.create(
                    pedido=pedido,
                    publicacion=pub,
                    titulo=pub.titulo,
                    cantidad=1,
                    precio_unitario=pub.precio_final,
                    monto_vendedor=pub.precio_vendedor,
                    monto_comision=pub.monto_comision,
                )

        pedido_entregado = Pedido.objects.filter(folio="UM-1030").first()
        if pedido_entregado:
            Resena.objects.get_or_create(
                pedido=pedido_entregado,
                defaults={
                    "comprador": usuarios["alejandro"],
                    "vendedor": usuarios["daniel"],
                    "calificacion": 5,
                    "comentario": "Entregó justo a tiempo y en buen estado.",
                },
            )

        Notificacion.objects.get_or_create(
            usuario=usuarios["daniel"],
            titulo="Tienes un pedido pendiente",
            defaults={
                "mensaje": "Luis compró tu calculadora. Confirma la entrega en biblioteca.",
                "url": "/vender/",
            },
        )
        Notificacion.objects.get_or_create(
            usuario=usuarios["alejandro"],
            titulo="Tu pedido va en camino",
            defaults={
                "mensaje": "Los tacos de Ana están listos para entrega en el patio.",
                "url": "/perfil/",
            },
        )

        MensajeContacto.objects.get_or_create(
            nombre="Ana López",
            correo="ana.lopez@itp.edu.mx",
            asunto="Duda con mi pedido",
            defaults={
                "mensaje": "Hola, compré unos apuntes y quiero saber si puedo recogerlos en la biblioteca.",
            },
        )
        MensajeContacto.objects.get_or_create(
            nombre="Profesor Martínez",
            correo="martinez@itp.edu.mx",
            asunto="Solicitud de factura",
            defaults={
                "mensaje": "Buen día, necesito una factura de la compra realizada por un alumno.",
                "leido": True,
            },
        )

        Mensaje.objects.get_or_create(
            emisor=usuarios["alejandro"],
            receptor=usuarios["daniel"],
            texto="Hola, ¿sigue disponible la calculadora?",
            defaults={"publicacion": publicaciones["Calculadora científica"]},
        )
        Mensaje.objects.get_or_create(
            emisor=usuarios["daniel"],
            receptor=usuarios["alejandro"],
            texto="Sí, todavía la tengo. ¿Te la dejo en la biblioteca?",
            defaults={"publicacion": publicaciones["Calculadora científica"]},
        )
        Mensaje.objects.get_or_create(
            emisor=usuarios["alejandro"],
            receptor=usuarios["daniel"],
            texto="Perfecto, a las 2 p.m. en la entrada.",
            defaults={"publicacion": publicaciones["Calculadora científica"]},
        )

        self.stdout.write(
            self.style.SUCCESS(
                "UniMarket listo: "
                f"{len(USUARIOS)} usuarios, {len(CATEGORIAS)} categorías, "
                f"{len(PUBLICACIONES)} publicaciones."
            )
        )
        self.stdout.write(
            "Cuentas demo: alejandro / daniel / ana · contraseña: unimarket123"
        )
        self.stdout.write("Admin: admin / admin123")
