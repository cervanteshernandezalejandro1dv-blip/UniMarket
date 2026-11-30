from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models


def _dos_decimales(valor):
    return Decimal(valor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class Perfil(models.Model):
    ROL_CHOICES = [
        ("COMPRADOR", "Comprador"),
        ("VENDEDOR", "Vendedor"),
        ("ADMIN", "Administrador"),
    ]
    ESTADO_VERIFICACION = [
        ("PENDIENTE", "Pendiente"),
        ("APROBADO", "Aprobado"),
        ("RECHAZADO", "Rechazado"),
    ]

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil",
    )
    rol = models.CharField(max_length=15, choices=ROL_CHOICES, default="COMPRADOR")
    matricula = models.CharField(max_length=20, blank=True)
    carrera = models.CharField(max_length=120, blank=True)
    correo_institucional = models.EmailField(blank=True)
    telefono = models.CharField(max_length=20, blank=True)
    credencial = models.ImageField(
        upload_to="credenciales/",
        blank=True,
        null=True,
        help_text="Foto de la credencial del estudiante.",
    )
    estado_verificacion = models.CharField(
        max_length=15,
        choices=ESTADO_VERIFICACION,
        default="PENDIENTE",
    )
    verificado = models.BooleanField(default=False)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "perfiles"
        verbose_name = "Perfil"
        verbose_name_plural = "Perfiles"

    def __str__(self):
        return f"{self.usuario.username} ({self.get_rol_display()})"

    @property
    def nombre(self):
        return self.usuario.get_full_name() or self.usuario.username

    @property
    def inicial(self):
        return (self.nombre or "U")[0].upper()

    @property
    def calificacion(self):
        return self.usuario.resenas_recibidas.aggregate(
            promedio=models.Avg("calificacion")
        )["promedio"]

    @property
    def total_resenas(self):
        return self.usuario.resenas_recibidas.count()

    @property
    def ventas(self):
        return self.usuario.pedidos_vendidos.filter(estado="ENTREGADO").count()

    @property
    def es_vendedor(self):
        return self.rol in ("VENDEDOR", "ADMIN")

    @property
    def es_admin(self):
        return self.rol == "ADMIN" or self.usuario.is_staff


class Categoria(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    descripcion = models.TextField(blank=True)
    icono = models.CharField(max_length=10, default="📦")
    activa = models.BooleanField(default=True)

    class Meta:
        db_table = "categorias"
        verbose_name = "Categoría"
        verbose_name_plural = "Categorías"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Publicacion(models.Model):
    TIPO_CHOICES = [
        ("PRODUCTO", "Producto"),
        ("COMIDA", "Comida"),
        ("SERVICIO", "Servicio"),
    ]
    CONDICION_CHOICES = [
        ("NUEVO", "Nuevo"),
        ("USADO", "Usado"),
        ("NO_APLICA", "No aplica"),
    ]
    PUNTO_CHOICES = [
        ("BIBLIOTECA", "Biblioteca central"),
        ("CAFETERIA", "Cafetería"),
        ("PATIO", "Patio de Ingeniería"),
        ("SISTEMAS", "Edificio de Sistemas"),
        ("OTRO", "Otro punto del campus"),
    ]

    vendedor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="publicaciones",
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="publicaciones",
    )
    titulo = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True)
    tipo = models.CharField(max_length=10, choices=TIPO_CHOICES, default="PRODUCTO")
    condicion = models.CharField(
        max_length=10, choices=CONDICION_CHOICES, default="NO_APLICA"
    )
    emoji = models.CharField(max_length=10, default="📦")
    precio_vendedor = models.DecimalField(max_digits=10, decimal_places=2)
    comision_porcentaje = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("10.00"),
        validators=[MinValueValidator(0), MaxValueValidator(50)],
    )
    stock = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Vacío significa sin límite (servicios).",
    )
    punto_entrega = models.CharField(
        max_length=20, choices=PUNTO_CHOICES, default="BIBLIOTECA"
    )
    activa = models.BooleanField(default=True)
    vistas = models.PositiveIntegerField(default=0)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "publicaciones"
        verbose_name = "Publicación"
        verbose_name_plural = "Publicaciones"
        ordering = ["-creada"]
        indexes = [
            models.Index(fields=["activa", "tipo"], name="idx_pub_activa_tipo"),
            models.Index(fields=["categoria", "activa"], name="idx_pub_categoria"),
            models.Index(fields=["vendedor", "activa"], name="idx_pub_vendedor"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(precio_vendedor__gt=0),
                name="ck_precio_positivo",
            ),
            models.CheckConstraint(
                condition=models.Q(comision_porcentaje__gte=0)
                & models.Q(comision_porcentaje__lt=100),
                name="ck_comision_valida",
            ),
        ]

    def __str__(self):
        return self.titulo

    @property
    def precio_final(self):
        """La comisión es un % del precio final que paga el comprador."""
        factor = Decimal("1") - (self.comision_porcentaje / Decimal("100"))
        if factor <= 0:
            return _dos_decimales(self.precio_vendedor)
        return _dos_decimales(self.precio_vendedor / factor)

    @property
    def monto_comision(self):
        return _dos_decimales(self.precio_final - self.precio_vendedor)

    @property
    def disponible(self):
        return self.activa and (self.stock is None or self.stock > 0)

    @property
    def etiqueta_stock(self):
        if self.stock is None:
            return "Disponible"
        if self.stock == 0:
            return "Agotado"
        return f"{self.stock} disponibles"

    @property
    def portada(self):
        imagen = self.imagenes.first()
        return imagen.imagen.url if imagen else None

    @property
    def rating_vendedor(self):
        return self.vendedor.resenas_recibidas.aggregate(
            promedio=models.Avg("calificacion")
        )["promedio"]


class ImagenPublicacion(models.Model):
    publicacion = models.ForeignKey(
        Publicacion, on_delete=models.CASCADE, related_name="imagenes"
    )
    imagen = models.ImageField(upload_to="unimarket/publicaciones/")
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "imagenes_publicacion"
        ordering = ["orden", "id"]
        verbose_name = "Imagen de publicación"
        verbose_name_plural = "Imágenes de publicaciones"

    def __str__(self):
        return f"Imagen de {self.publicacion.titulo}"


class Carrito(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="carrito",
        null=True,
        blank=True,
    )
    session_key = models.CharField(
        max_length=40,
        null=True,
        blank=True,
        unique=True,
        help_text="Se usa para carritos de invitados.",
    )
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "carritos"
        verbose_name = "Carrito"
        verbose_name_plural = "Carritos"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(usuario__isnull=False)
                | models.Q(session_key__isnull=False),
                name="ck_carrito_dueno",
            )
        ]

    def __str__(self):
        dueno = (
            self.usuario.username
            if self.usuario_id
            else f"invitado:{self.session_key[:8] if self.session_key else '?'}"
        )
        return f"Carrito de {dueno}"

    @property
    def cantidad_total(self):
        return sum(detalle.cantidad for detalle in self.detalles.all())

    @property
    def total(self):
        return _dos_decimales(
            sum((detalle.subtotal for detalle in self.detalles.all()), Decimal("0"))
        )


class CarritoDetalle(models.Model):
    carrito = models.ForeignKey(
        Carrito, on_delete=models.CASCADE, related_name="detalles"
    )
    publicacion = models.ForeignKey(
        Publicacion, on_delete=models.CASCADE, related_name="detalles_carrito"
    )
    cantidad = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "carrito_detalles"
        verbose_name = "Detalle del carrito"
        verbose_name_plural = "Detalles del carrito"
        constraints = [
            models.UniqueConstraint(
                fields=["carrito", "publicacion"],
                name="uq_carrito_publicacion",
            ),
            models.CheckConstraint(
                condition=models.Q(cantidad__gt=0),
                name="ck_carrito_cantidad",
            ),
        ]

    def __str__(self):
        return f"{self.publicacion.titulo} x {self.cantidad}"

    @property
    def subtotal(self):
        return _dos_decimales(self.publicacion.precio_final * self.cantidad)


class Pedido(models.Model):
    ESTADO_CHOICES = [
        ("PENDIENTE", "Pendiente"),
        ("EN_PREPARACION", "En preparación"),
        ("LISTO", "Listo para entrega"),
        ("ENTREGADO", "Entregado"),
        ("CANCELADO", "Cancelado"),
    ]
    PAGO_CHOICES = [
        ("TARJETA", "Tarjeta de débito o crédito"),
        ("PAYPAL", "PayPal"),
        ("EFECTIVO", "Efectivo al recibir"),
    ]
    ESTADO_PAGO_CHOICES = [
        ("PENDIENTE", "Pendiente"),
        ("PAGADO", "Pagado"),
        ("REEMBOLSADO", "Reembolsado"),
    ]

    comprador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pedidos_comprados",
    )
    comprador_nombre = models.CharField(
        max_length=150,
        blank=True,
        help_text="Se usa cuando la compra se hace como invitado.",
    )
    comprador_email = models.EmailField(
        blank=True,
        help_text="Correo de contacto para pedidos de invitado.",
    )
    comprador_telefono = models.CharField(max_length=20, blank=True)
    vendedor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="pedidos_vendidos",
    )
    folio = models.CharField(max_length=20, unique=True)
    grupo = models.CharField(max_length=20, db_index=True)
    estado = models.CharField(
        max_length=20, choices=ESTADO_CHOICES, default="PENDIENTE"
    )
    punto_entrega = models.CharField(max_length=20, choices=Publicacion.PUNTO_CHOICES)
    metodo_pago = models.CharField(max_length=20, choices=PAGO_CHOICES)
    estado_pago = models.CharField(
        max_length=15, choices=ESTADO_PAGO_CHOICES, default="PENDIENTE"
    )
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    comision = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    referencia_pago = models.CharField(
        max_length=120,
        blank=True,
        help_text="Últimos 4 dígitos de la tarjeta o correo de PayPal (pago simulado).",
    )
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pedidos"
        verbose_name = "Pedido"
        verbose_name_plural = "Pedidos"
        ordering = ["-fecha"]
        indexes = [
            models.Index(fields=["comprador", "fecha"], name="idx_pedido_comprador"),
            models.Index(fields=["vendedor", "estado"], name="idx_pedido_vendedor"),
            models.Index(fields=["grupo"], name="idx_pedido_grupo"),
        ]

    def __str__(self):
        return f"{self.folio} · {self.vendedor.username}"

    @property
    def nombre_comprador(self):
        if self.comprador_id:
            return (
                self.comprador.get_full_name()
                or self.comprador.username
            )
        return self.comprador_nombre or "Invitado"

    @property
    def email_contacto(self):
        return self.comprador_email or (
            self.comprador.email if self.comprador_id else ""
        )

    @property
    def es_invitado(self):
        return self.comprador_id is None


class PedidoDetalle(models.Model):
    pedido = models.ForeignKey(
        Pedido, on_delete=models.CASCADE, related_name="detalles"
    )
    publicacion = models.ForeignKey(
        Publicacion, on_delete=models.SET_NULL, null=True, related_name="detalles_pedido"
    )
    titulo = models.CharField(max_length=150)
    cantidad = models.PositiveIntegerField()
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    monto_vendedor = models.DecimalField(max_digits=10, decimal_places=2)
    monto_comision = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        db_table = "pedido_detalles"
        verbose_name = "Detalle del pedido"
        verbose_name_plural = "Detalles del pedido"
        constraints = [
            models.UniqueConstraint(
                fields=["pedido", "publicacion"],
                name="uq_pedido_publicacion",
            ),
            models.CheckConstraint(
                condition=models.Q(cantidad__gt=0),
                name="ck_pedido_cantidad",
            ),
        ]

    def __str__(self):
        return f"{self.titulo} x {self.cantidad}"

    @property
    def subtotal(self):
        return _dos_decimales(self.precio_unitario * self.cantidad)

    @property
    def vendedor(self):
        """El vendedor se deriva del pedido para no duplicar el dato."""
        return self.pedido.vendedor


class Resena(models.Model):
    pedido = models.OneToOneField(
        Pedido, on_delete=models.CASCADE, related_name="resena"
    )
    comprador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="resenas_hechas",
    )
    vendedor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="resenas_recibidas",
    )
    calificacion = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comentario = models.TextField(blank=True)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "resenas"
        verbose_name = "Reseña"
        verbose_name_plural = "Reseñas"
        ordering = ["-fecha"]

    def __str__(self):
        return f"{self.vendedor.username} · {self.calificacion}/5"


class Notificacion(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notificaciones",
    )
    titulo = models.CharField(max_length=150)
    mensaje = models.TextField(blank=True)
    url = models.CharField(max_length=200, blank=True)
    leida = models.BooleanField(default=False)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notificaciones"
        verbose_name = "Notificación"
        verbose_name_plural = "Notificaciones"
        ordering = ["-fecha"]

    def __str__(self):
        return self.titulo


class MensajeContacto(models.Model):
    nombre = models.CharField(max_length=150)
    correo = models.EmailField()
    asunto = models.CharField(max_length=200)
    mensaje = models.TextField()
    leido = models.BooleanField(default=False)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "mensajes_contacto"
        verbose_name = "Mensaje de contacto"
        verbose_name_plural = "Mensajes de contacto"
        ordering = ["-fecha"]

    def __str__(self):
        return f"{self.asunto} · {self.nombre}"


class Mensaje(models.Model):
    emisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mensajes_enviados",
    )
    receptor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mensajes_recibidos",
    )
    publicacion = models.ForeignKey(
        Publicacion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mensajes_chat",
    )
    texto = models.TextField()
    leido = models.BooleanField(default=False)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "mensajes_chat"
        verbose_name = "Mensaje de chat"
        verbose_name_plural = "Mensajes de chat"
        ordering = ["fecha"]

    def __str__(self):
        return f"{self.emisor.username} → {self.receptor.username}: {self.texto[:30]}"

