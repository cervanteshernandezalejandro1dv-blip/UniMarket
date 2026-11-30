from django.contrib import admin

from .models import (
    Perfil,
    Categoria,
    Publicacion,
    ImagenPublicacion,
    Carrito,
    CarritoDetalle,
    Pedido,
    PedidoDetalle,
    Resena,
    Notificacion,
    MensajeContacto,
)


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = (
        "usuario",
        "rol",
        "carrera",
        "estado_verificacion",
        "verificado",
    )
    list_filter = ("rol", "estado_verificacion", "verificado")
    search_fields = ("usuario__username", "usuario__first_name", "matricula")
    readonly_fields = ("credencial",)


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "icono", "activa")
    list_editable = ("icono", "activa")
    search_fields = ("nombre",)


class ImagenPublicacionInline(admin.TabularInline):
    model = ImagenPublicacion
    extra = 0


@admin.register(Publicacion)
class PublicacionAdmin(admin.ModelAdmin):
    list_display = (
        "titulo",
        "vendedor",
        "categoria",
        "tipo",
        "precio_vendedor",
        "precio_final",
        "stock",
        "activa",
    )
    list_filter = ("tipo", "categoria", "activa", "condicion")
    search_fields = ("titulo", "descripcion", "vendedor__username")
    list_editable = ("activa",)
    inlines = [ImagenPublicacionInline]
    readonly_fields = ("vistas", "creada")


class CarritoDetalleInline(admin.TabularInline):
    model = CarritoDetalle
    extra = 0
    readonly_fields = ("publicacion", "cantidad")


@admin.register(Carrito)
class CarritoAdmin(admin.ModelAdmin):
    list_display = ("usuario", "creado", "actualizado")
    search_fields = ("usuario__username",)
    inlines = [CarritoDetalleInline]


class PedidoDetalleInline(admin.TabularInline):
    model = PedidoDetalle
    extra = 0
    readonly_fields = (
        "publicacion",
        "titulo",
        "cantidad",
        "precio_unitario",
        "monto_vendedor",
        "monto_comision",
    )


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = (
        "folio",
        "comprador",
        "vendedor",
        "total",
        "estado",
        "estado_pago",
        "fecha",
    )
    list_filter = ("estado", "estado_pago", "metodo_pago")
    search_fields = ("folio", "comprador__username", "vendedor__username")
    inlines = [PedidoDetalleInline]
    readonly_fields = ("folio", "grupo", "fecha")


@admin.register(Resena)
class ResenaAdmin(admin.ModelAdmin):
    list_display = ("vendedor", "comprador", "calificacion", "fecha")
    list_filter = ("calificacion",)
    search_fields = ("vendedor__username", "comprador__username", "comentario")


@admin.register(Notificacion)
class NotificacionAdmin(admin.ModelAdmin):
    list_display = ("usuario", "titulo", "leida", "fecha")
    list_filter = ("leida",)
    search_fields = ("usuario__username", "titulo", "mensaje")


@admin.register(MensajeContacto)
class MensajeContactoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "correo", "asunto", "leido", "fecha")
    list_filter = ("leido",)
    search_fields = ("nombre", "correo", "asunto", "mensaje")
