from django.urls import path

from . import admin_panel


app_name = "admin_panel"


urlpatterns = [
    path("", admin_panel.dashboard, name="dashboard"),
    path(
        "productos/",
        admin_panel.publicaciones_lista,
        name="publicaciones_lista",
    ),
    path(
        "productos/nuevo/",
        admin_panel.publicacion_nueva,
        name="publicacion_nueva",
    ),
    path(
        "productos/editar/<int:pk>/",
        admin_panel.publicacion_editar,
        name="publicacion_editar",
    ),
    path(
        "productos/<int:pk>/estado/",
        admin_panel.cambiar_estado_publicacion,
        name="publicacion_estado",
    ),
    path("pedidos/", admin_panel.pedidos_lista, name="pedidos"),
    path("clientes/", admin_panel.clientes_lista, name="clientes"),
    path("verificacion/", admin_panel.verificacion, name="verificacion"),
    path(
        "verificacion/<int:pk>/",
        admin_panel.verificar_usuario,
        name="verificar_usuario",
    ),
    path("reportes/", admin_panel.reportes, name="reportes"),
    path("mensajes/", admin_panel.mensajes_lista, name="mensajes"),
    path(
        "promociones/",
        admin_panel.promociones_admin,
        name="promociones",
    ),
]
