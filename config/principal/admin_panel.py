from functools import wraps

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, redirect, render

from .forms_admin import PublicacionForm
from .models import Categoria, MensajeContacto, Pedido, Perfil, Publicacion

User = get_user_model()

NOMBRE_GRUPO_ADMIN = "Encargados administrativos"


def acceso_administrativo(permiso=None):

    def decorador(vista):

        @wraps(vista)
        @login_required(login_url="login")
        def vista_protegida(request, *args, **kwargs):

            usuario = request.user

            autorizado = (
                usuario.is_superuser
                or usuario.is_staff
                or usuario.groups.filter(
                    name=NOMBRE_GRUPO_ADMIN
                ).exists()
            )

            if not autorizado:
                raise PermissionDenied

            if permiso and not usuario.is_superuser:
                if not usuario.has_perm(permiso):
                    raise PermissionDenied

            return vista(request, *args, **kwargs)

        return vista_protegida

    return decorador


@acceso_administrativo("principal.view_publicacion")
def dashboard(request):
    # Aseguramos que todos los usuarios tengan perfil para mostrarlos completos.
    for usuario in User.objects.all():
        Perfil.objects.get_or_create(usuario=usuario)

    publicaciones = (
        Publicacion.objects.select_related("vendedor", "categoria")
        .prefetch_related("imagenes")
        .order_by("-creada")
    )
    pedidos = (
        Pedido.objects.select_related("comprador", "vendedor")
        .prefetch_related("detalles")
        .order_by("-fecha")
    )
    perfiles = Perfil.objects.select_related("usuario").order_by(
        "estado_verificacion",
        "usuario__username",
    )
    usuarios = User.objects.select_related("perfil").annotate(
        compras=Count("pedidos_comprados", distinct=True),
        ventas=Count("pedidos_vendidos", distinct=True),
    ).order_by("username")
    mensajes = MensajeContacto.objects.all()

    contexto = {
        "total_publicaciones": publicaciones.count(),
        "publicaciones_activas": publicaciones.filter(activa=True).count(),
        "total_usuarios": usuarios.count(),
        "total_pedidos": pedidos.count(),
        "pedidos_pendientes": pedidos.exclude(
            estado__in=["ENTREGADO", "CANCELADO"]
        ).count(),
        "ventas_totales": pedidos.filter(
            estado="ENTREGADO"
        ).aggregate(total=Sum("total"))["total"] or 0,
        "comisiones": pedidos.aggregate(
            total=Sum("comision")
        )["total"] or 0,
        "verificaciones_pendientes": perfiles.filter(
            rol="VENDEDOR",
            estado_verificacion="PENDIENTE",
        ).count(),
        "mensajes_nuevos": mensajes.filter(leido=False).count(),
        "publicaciones": publicaciones,
        "pedidos": pedidos,
        "perfiles": perfiles,
        "usuarios": usuarios,
        "mensajes": mensajes,
        "ultimos_pedidos": pedidos[:5],
        "solicitudes_vendedor": perfiles.filter(
            rol="VENDEDOR",
            estado_verificacion="PENDIENTE",
        )[:5],
        "por_estado": pedidos.values("estado").annotate(
            total=Count("id")
        ).order_by("-total"),
        "categorias_populares": Categoria.objects.annotate(
            total=Count("publicaciones")
        ).order_by("-total")[:5],
        "publicaciones_vendidas": publicaciones.annotate(
            vendidos=Count("detalles_pedido")
        ).order_by("-vendidos")[:5],
    }

    return render(
        request,
        "principal/admin_panel/dashboard.html",
        contexto,
    )


@acceso_administrativo("principal.view_publicacion")
def publicaciones_lista(request):
    publicaciones = Publicacion.objects.select_related(
        "vendedor",
        "categoria",
    ).order_by("-creada")

    busqueda = request.GET.get("buscar", "").strip()

    if busqueda:
        publicaciones = publicaciones.filter(
            titulo__icontains=busqueda
        ) | publicaciones.filter(
            vendedor__username__icontains=busqueda
        )

    return render(
        request,
        "principal/admin_panel/publicaciones_lista.html",
        {
            "publicaciones": publicaciones,
            "busqueda": busqueda,
        },
    )


@acceso_administrativo("principal.add_publicacion")
def publicacion_nueva(request):

    if request.method == "POST":
        formulario = PublicacionForm(
            request.POST,
            request.FILES,
        )

        if formulario.is_valid():
            publicacion = formulario.save()
            messages.success(
                request,
                f"La publicación «{publicacion.titulo}» se creó correctamente.",
            )
            return redirect("admin_panel:publicaciones_lista")
    else:
        formulario = PublicacionForm()

    return render(
        request,
        "principal/admin_panel/publicacion_form.html",
        {
            "formulario": formulario,
            "titulo": "Nueva publicación",
        },
    )


@acceso_administrativo("principal.change_publicacion")
def publicacion_editar(request, pk):
    publicacion = get_object_or_404(Publicacion, pk=pk)

    if request.method == "POST":
        formulario = PublicacionForm(
            request.POST,
            request.FILES,
            instance=publicacion,
        )

        if formulario.is_valid():
            formulario.save()
            messages.success(
                request,
                "La publicación se actualizó correctamente.",
            )
            return redirect("admin_panel:publicaciones_lista")
    else:
        formulario = PublicacionForm(instance=publicacion)

    return render(
        request,
        "principal/admin_panel/publicacion_form.html",
        {
            "formulario": formulario,
            "titulo": "Editar publicación",
            "publicacion": publicacion,
        },
    )


@acceso_administrativo("principal.change_publicacion")
def cambiar_estado_publicacion(request, pk):
    publicacion = get_object_or_404(Publicacion, pk=pk)

    publicacion.activa = not publicacion.activa
    publicacion.save(update_fields=["activa"])

    messages.success(
        request,
        "Publicación activada." if publicacion.activa else "Publicación pausada.",
    )

    return redirect("admin_panel:publicaciones_lista")


@acceso_administrativo("principal.view_pedido")
def pedidos_lista(request):
    pedidos = Pedido.objects.select_related(
        "comprador",
        "vendedor",
    ).prefetch_related("detalles").order_by("-fecha")

    return render(
        request,
        "principal/admin_panel/pedidos.html",
        {"pedidos": pedidos},
    )


@acceso_administrativo("principal.view_perfil")
def clientes_lista(request):
    for usuario in User.objects.all():
        Perfil.objects.get_or_create(usuario=usuario)

    usuarios = User.objects.select_related("perfil").annotate(
        compras=Count("pedidos_comprados", distinct=True),
        ventas=Count("pedidos_vendidos", distinct=True),
    ).order_by("username")

    return render(
        request,
        "principal/admin_panel/clientes.html",
        {"usuarios": usuarios},
    )


@acceso_administrativo("principal.view_perfil")
def verificacion(request):
    perfiles = Perfil.objects.select_related("usuario").order_by(
        "verificado",
        "usuario__username",
    )

    return render(
        request,
        "principal/admin_panel/verificacion.html",
        {"perfiles": perfiles},
    )


@acceso_administrativo("principal.change_perfil")
def verificar_usuario(request, pk):
    perfil = get_object_or_404(Perfil, pk=pk)

    accion = request.POST.get("accion", "")

    if accion == "aprobar":
        perfil.verificado = True
        perfil.estado_verificacion = "APROBADO"
        perfil.save(update_fields=["verificado", "estado_verificacion"])
        messages.success(
            request,
            f"{perfil.usuario.username} quedó verificado.",
        )
    elif accion == "rechazar":
        perfil.verificado = False
        perfil.estado_verificacion = "RECHAZADO"
        perfil.save(update_fields=["verificado", "estado_verificacion"])
        messages.warning(
            request,
            f"Se retiró la verificación a {perfil.usuario.username}.",
        )

    return redirect("admin_panel:verificacion")


@acceso_administrativo("principal.view_pedido")
def reportes(request):
    pedidos = Pedido.objects.all()

    contexto = {
        "ventas_totales": pedidos.aggregate(total=Sum("total"))["total"] or 0,
        "comisiones": pedidos.aggregate(total=Sum("comision"))["total"] or 0,
        "total_pedidos": pedidos.count(),
        "total_usuarios": User.objects.count(),
        "por_estado": pedidos.values("estado").annotate(
            total=Count("id")
        ).order_by("-total"),
        "categorias_populares": Categoria.objects.annotate(
            total=Count("publicaciones")
        ).order_by("-total")[:5],
        "publicaciones_vendidas": Publicacion.objects.annotate(
            vendidos=Count("detalles_pedido")
        ).order_by("-vendidos")[:5],
    }

    return render(
        request,
        "principal/admin_panel/reportes.html",
        contexto,
    )


@acceso_administrativo("principal.view_publicacion")
def promociones_admin(request):
    return render(
        request,
        "principal/admin_panel/promociones.html",
    )


@acceso_administrativo("principal.view_mensajecontacto")
def mensajes_lista(request):
    mensajes = MensajeContacto.objects.all()
    no_leidos = mensajes.filter(leido=False).count()
    mensajes.filter(leido=False).update(leido=True)

    return render(
        request,
        "principal/admin_panel/mensajes.html",
        {
            "mensajes": mensajes,
            "no_leidos": no_leidos,
        },
    )
