from .models import Carrito, Notificacion


def resumen(request):
    cantidad = 0
    no_leidas = 0
    perfil = None

    if request.user.is_authenticated:
        carrito = (
            Carrito.objects.filter(usuario=request.user)
            .prefetch_related("detalles")
            .first()
        )
        no_leidas = Notificacion.objects.filter(
            usuario=request.user, leida=False
        ).count()
        perfil = getattr(request.user, "perfil", None)
    else:
        session_key = request.session.session_key
        carrito = None
        if session_key:
            carrito = (
                Carrito.objects.filter(session_key=session_key)
                .prefetch_related("detalles")
                .first()
            )

    if carrito:
        cantidad = carrito.cantidad_total

    return {
        "carrito_cantidad": cantidad,
        "notificaciones_no_leidas": no_leidas,
        "perfil_usuario": perfil,
    }
