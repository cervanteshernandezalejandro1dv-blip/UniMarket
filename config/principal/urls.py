from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('productos/', views.productos, name='productos'),
    path('categorias/', views.categorias, name='categorias'),
    path('buscar/', views.buscar, name='buscar'),

    path('detalle/', views.detalle, name='detalle'),
    path('detalle/<int:pk>/', views.detalle, name='detalle'),

    path('carrito/', views.carrito, name='carrito'),
    path(
        'carrito/agregar/<int:pk>/',
        views.agregar_carrito,
        name='agregar_carrito',
    ),
    path(
        'carrito/actualizar/<int:pk>/',
        views.actualizar_carrito,
        name='actualizar_carrito',
    ),
    path(
        'carrito/eliminar/<int:pk>/',
        views.eliminar_carrito,
        name='eliminar_carrito',
    ),

    path('checkout/', views.checkout, name='checkout'),
    path('confirmacion/', views.confirmacion, name='confirmacion'),
    path('seguimiento/', views.seguimiento, name='seguimiento'),
    path('seguimiento/<int:pk>/', views.seguimiento, name='seguimiento'),

    path('chat/', views.chat, name='chat'),
    path('chat/enviar/', views.enviar_mensaje, name='enviar_mensaje'),
    path('chat/<str:username>/', views.chat, name='chat'),
    path('perfil/', views.perfil, name='perfil'),
    path('vendedor/', views.perfil_vendedor, name='perfil_vendedor'),
    path('vendedor/<int:pk>/', views.perfil_vendedor, name='perfil_vendedor'),

    path('login/', views.login_view, name='login'),
    path('registro/', views.registro, name='registro'),
    path('logout/', views.logout_view, name='logout'),

    path('promocion/', views.promocion, name='promocion'),

    path('vender/activar/', views.activar_vendedor, name='activar_vendedor'),
    path('vender/publicar/', views.publicar, name='publicar'),
    path('vender/', views.panel_vendedor, name='panel_vendedor'),
    path(
        'vender/horario/',
        views.actualizar_horario,
        name='actualizar_horario',
    ),
    path(
        'vender/publicaciones/',
        views.mis_publicaciones,
        name='mis_publicaciones',
    ),
    path(
        'vender/publicaciones/<int:pk>/estado/',
        views.toggle_publicacion,
        name='toggle_publicacion',
    ),
    path('vender/ganancias/', views.ganancias, name='ganancias'),

    path('notificaciones/', views.notificaciones, name='notificaciones'),
    path('roles/', views.roles, name='roles'),
    path('nosotros/', views.nosotros, name='nosotros'),
    path('contacto/', views.contacto, name='contacto'),

    path(
        'pedidos/<int:pk>/estado/',
        views.cambiar_estado_pedido,
        name='cambiar_estado_pedido',
    ),
    path('pedidos/<int:pk>/resena/', views.crear_resena, name='crear_resena'),
]
