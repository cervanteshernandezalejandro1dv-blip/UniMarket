import re
import secrets
from decimal import Decimal, InvalidOperation
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Avg, Count, F, Q
from django.shortcuts import get_object_or_404, redirect, render, reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import ContactoForm, RegistroClienteForm
from .models import (
    Carrito,
    CarritoDetalle,
    Categoria,
    Mensaje,
    Notificacion,
    Pedido,
    PedidoDetalle,
    Perfil,
    Publicacion,
    Resena,
)

User = get_user_model()

ESTADOS_ACTIVOS = ["PENDIENTE", "EN_PREPARACION", "LISTO"]
TRANSICIONES = {
    "PENDIENTE": ["EN_PREPARACION", "CANCELADO"],
    "EN_PREPARACION": ["LISTO", "CANCELADO"],
    "LISTO": ["ENTREGADO"],
}


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _perfil(user):
    perfil, _ = Perfil.objects.get_or_create(usuario=user)
    return perfil


def vendedor_required(view):
    """Permite el acceso solo a compradores que ya activaron su perfil de vendedor."""

    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        perfil = _perfil(request.user)
        if not perfil.es_vendedor:
            messages.info(
                request,
                "Activa tu perfil de vendedor para publicar y recibir pedidos.",
            )
            return redirect("perfil")
        return view(request, *args, **kwargs)

    return wrapper


def _session_key(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def _carrito(request):
    if request.user.is_authenticated:
        carrito_obj, _ = Carrito.objects.get_or_create(usuario=request.user)
        return carrito_obj

    carrito_obj, _ = Carrito.objects.get_or_create(
        session_key=_session_key(request)
    )
    return carrito_obj


def _merge_guest_cart(user, session_key):
    """Pasa el carrito de invitado al carrito del usuario al iniciar sesión."""
    if not session_key:
        return

    invitado = Carrito.objects.filter(session_key=session_key).first()
    if not invitado:
        return

    carrito_obj, _ = Carrito.objects.get_or_create(usuario=user)

    for detalle in invitado.detalles.select_related("publicacion"):
        publicacion = detalle.publicacion
        if not publicacion.activa or publicacion.vendedor_id == user.id:
            continue

        destino, creado = CarritoDetalle.objects.get_or_create(
            carrito=carrito_obj,
            publicacion=publicacion,
            defaults={"cantidad": detalle.cantidad},
        )

        if not creado:
            cantidad = destino.cantidad + detalle.cantidad
            if publicacion.stock is not None:
                cantidad = min(cantidad, publicacion.stock)
            destino.cantidad = cantidad
            destino.save(update_fields=["cantidad"])

    invitado.delete()


def _publicaciones():
    return (
        Publicacion.objects.filter(activa=True)
        .select_related("vendedor", "categoria")
        .prefetch_related("imagenes")
    )


def _filtrar_publicaciones(request):
    publicaciones = _publicaciones()
    q = request.GET.get("q", "").strip()
    categoria_id = request.GET.get("categoria", "").strip()
    tipo = request.GET.get("tipo", "").strip()

    if q:
        publicaciones = publicaciones.filter(
            Q(titulo__icontains=q)
            | Q(descripcion__icontains=q)
            | Q(categoria__nombre__icontains=q)
            | Q(vendedor__username__icontains=q)
            | Q(vendedor__first_name__icontains=q)
        )
    if categoria_id.isdigit():
        publicaciones = publicaciones.filter(categoria_id=int(categoria_id))
    if tipo in dict(Publicacion.TIPO_CHOICES):
        publicaciones = publicaciones.filter(tipo=tipo)

    return publicaciones, {
        "q": q,
        "categoria_sel": categoria_id,
        "tipo_sel": tipo,
        "categorias": Categoria.objects.filter(activa=True),
        "tipos": Publicacion.TIPO_CHOICES,
    }


def _nuevo_folio():
    for _ in range(50):
        folio = f"UM-{secrets.randbelow(9000) + 1000}"
        if not Pedido.objects.filter(folio=folio).exists():
            return folio
    return f"UM-{secrets.token_hex(3).upper()}"


def _nuevo_grupo():
    return f"G{timezone.now():%y%m%d%H%M}{secrets.randbelow(90) + 10}"


def _notificar(usuario, titulo, mensaje="", url=""):
    Notificacion.objects.create(
        usuario=usuario, titulo=titulo, mensaje=mensaje, url=url
    )


def _tarjeta_luhn(numero):
    if not numero.isdigit() or len(numero) < 13:
        return False
    total = 0
    for posicion, digito in enumerate(reversed(numero)):
        valor = int(digito)
        if posicion % 2 == 1:
            valor *= 2
            if valor > 9:
                valor -= 9
        total += valor
    return total % 10 == 0


def _tarjeta_vigente(fecha):
    coincidencia = re.fullmatch(r"(\d{2})/(\d{2})", fecha.strip())
    if not coincidencia:
        return False
    mes = int(coincidencia.group(1))
    anio = 2000 + int(coincidencia.group(2))
    if mes < 1 or mes > 12:
        return False
    ahora = timezone.now()
    return (anio, mes) >= (ahora.year, ahora.month)


# ---------------------------------------------------------------------------
# Tienda
# ---------------------------------------------------------------------------

def home(request):
    publicaciones = _publicaciones()
    categorias = Categoria.objects.filter(activa=True).annotate(
        total=Count(
            "publicaciones",
            filter=Q(publicaciones__activa=True),
        )
    )

    return render(
        request,
        "principal/home.html",
        {
            "destacadas": publicaciones[:8],
            "productos": publicaciones.filter(tipo="PRODUCTO")[:4],
            "comida": publicaciones.filter(tipo="COMIDA")[:4],
            "servicios": publicaciones.filter(tipo="SERVICIO")[:4],
            "categorias": categorias,
            "total_publicaciones": publicaciones.count(),
            "total_categorias": categorias.count(),
            "total_vendedores": publicaciones.values("vendedor").distinct().count(),
        },
    )


def productos(request):
    publicaciones, filtros = _filtrar_publicaciones(request)
    contexto = {"publicaciones": publicaciones, **filtros}
    return render(request, "principal/productos.html", contexto)


def buscar(request):
    publicaciones, filtros = _filtrar_publicaciones(request)
    contexto = {"publicaciones": publicaciones, **filtros}
    return render(request, "principal/buscar.html", contexto)


def categorias(request):
    categorias_qs = Categoria.objects.filter(activa=True).annotate(
        total=Count(
            "publicaciones",
            filter=Q(publicaciones__activa=True),
        )
    )
    return render(
        request,
        "principal/categorias.html",
        {"categorias": categorias_qs},
    )


def detalle(request, pk=None):
    if pk is None:
        primera = _publicaciones().first()
        if primera is None:
            return redirect("productos")
        return redirect("detalle", pk=primera.pk)

    publicacion = get_object_or_404(_publicaciones(), pk=pk)
    Publicacion.objects.filter(pk=publicacion.pk).update(vistas=F("vistas") + 1)
    publicacion.refresh_from_db(fields=["vistas"])

    resenas = (
        Resena.objects.filter(vendedor=publicacion.vendedor)
        .select_related("comprador")
        .order_by("-fecha")[:8]
    )
    relacionadas = (
        _publicaciones()
        .filter(vendedor=publicacion.vendedor)
        .exclude(pk=publicacion.pk)[:4]
    )
    similares = (
        _publicaciones()
        .filter(categoria=publicacion.categoria)
        .exclude(pk=publicacion.pk)
        .exclude(vendedor=publicacion.vendedor)[:4]
    )

    return render(
        request,
        "principal/detalle.html",
        {
            "publicacion": publicacion,
            "resenas": resenas,
            "relacionadas": relacionadas,
            "similares": similares,
            "perfil_vendedor": _perfil(publicacion.vendedor),
        },
    )


def perfil_vendedor(request, pk=None):
    if pk:
        vendedor = get_object_or_404(User, pk=pk)
    elif request.user.is_authenticated and request.user.publicaciones.exists():
        vendedor = request.user
    else:
        vendedor = (
            User.objects.filter(publicaciones__activa=True)
            .annotate(total=Count("publicaciones"))
            .order_by("-total")
            .first()
        )

    if vendedor is None:
        return redirect("productos")

    return render(
        request,
        "principal/perfil_vendedor.html",
        {
            "vendedor": vendedor,
            "perfil_vendedor": _perfil(vendedor),
            "publicaciones": vendedor.publicaciones.filter(activa=True)
            .select_related("categoria")
            .prefetch_related("imagenes"),
            "resenas": vendedor.resenas_recibidas.select_related("comprador"),
        },
    )


# ---------------------------------------------------------------------------
# Carrito
# ---------------------------------------------------------------------------

@login_required
def carrito(request):
    carrito_obj = _carrito(request)
    detalles = (
        carrito_obj.detalles.select_related(
            "publicacion", "publicacion__vendedor", "publicacion__categoria"
        )
        .prefetch_related("publicacion__imagenes")
    )
    return render(
        request,
        "principal/carrito.html",
        {
            "carrito": carrito_obj,
            "detalles": detalles,
            "total": carrito_obj.total,
        },
    )


@require_POST
def agregar_carrito(request, pk):
    if not request.user.is_authenticated:
        messages.info(
            request,
            "Inicia sesión o crea una cuenta para agregar productos al carrito.",
        )
        return redirect(
            f"{reverse('login')}?next={reverse('detalle', args=[pk])}"
        )

    publicacion = get_object_or_404(Publicacion, pk=pk, activa=True)
    destino = request.POST.get("next") or "carrito"

    if publicacion.vendedor_id == request.user.id:
        messages.error(request, "No puedes comprar tu propia publicación.")
        return redirect(destino)

    if not publicacion.disponible:
        messages.error(request, "Esa publicación está agotada.")
        return redirect(destino)

    carrito_obj = _carrito(request)
    detalle, creado = CarritoDetalle.objects.get_or_create(
        carrito=carrito_obj,
        publicacion=publicacion,
        defaults={"cantidad": 1},
    )

    nueva_cantidad = 1 if creado else detalle.cantidad + 1

    if publicacion.stock is not None and nueva_cantidad > publicacion.stock:
        messages.error(
            request,
            f"Solo hay {publicacion.stock} unidades disponibles.",
        )
        return redirect(destino)

    if not creado:
        detalle.cantidad = nueva_cantidad
        detalle.save(update_fields=["cantidad"])

    messages.success(request, f"{publicacion.titulo} se agregó al carrito.")
    return redirect(destino)


@login_required
@require_POST
def actualizar_carrito(request, pk):
    detalle = get_object_or_404(
        CarritoDetalle, pk=pk, carrito=_carrito(request)
    )

    try:
        cantidad = int(request.POST.get("cantidad", 1))
    except (TypeError, ValueError):
        cantidad = 1

    cantidad = max(1, cantidad)
    stock = detalle.publicacion.stock

    if stock is not None and cantidad > stock:
        messages.error(
            request,
            f"Solo hay {stock} unidades de {detalle.publicacion.titulo}.",
        )
    else:
        detalle.cantidad = cantidad
        detalle.save(update_fields=["cantidad"])
        messages.success(request, "Cantidad actualizada.")

    return redirect("carrito")


@login_required
@require_POST
def eliminar_carrito(request, pk):
    detalle = get_object_or_404(
        CarritoDetalle, pk=pk, carrito=_carrito(request)
    )
    detalle.delete()
    messages.success(request, "Producto eliminado del carrito.")
    return redirect("carrito")


# ---------------------------------------------------------------------------
# Compra
# ---------------------------------------------------------------------------

@login_required
def checkout(request):
    carrito_obj = _carrito(request)
    detalles = list(
        carrito_obj.detalles.select_related(
            "publicacion", "publicacion__vendedor"
        )
    )

    if not detalles:
        messages.info(request, "Tu carrito está vacío.")
        return redirect("carrito")

    total = carrito_obj.total

    if request.method == "POST":
        punto = request.POST.get("punto_entrega", "")
        metodo = request.POST.get("metodo_pago", "")
        nombre_invitado = request.POST.get("nombre", "").strip()
        email_invitado = request.POST.get("email", "").strip()
        telefono_invitado = request.POST.get("telefono", "").strip()

        error_datos = ""

        if not request.user.is_authenticated:
            if not nombre_invitado or not email_invitado:
                error_datos = "Escribe tu nombre y correo para comprar como invitado."
            elif "@" not in email_invitado:
                error_datos = "Escribe un correo válido."

        numero_tarjeta = re.sub(
            r"\D", "", request.POST.get("card_number", "")
        )
        vencimiento = request.POST.get("card_exp", "").strip()
        cvv = request.POST.get("card_cvv", "").strip()
        paypal_email = request.POST.get("paypal_email", "").strip()
        referencia_pago = ""
        error_pago = ""

        if metodo == "TARJETA":
            if not _tarjeta_luhn(numero_tarjeta):
                error_pago = "El número de tarjeta no es válido."
            elif not _tarjeta_vigente(vencimiento):
                error_pago = "La fecha de vencimiento no es válida. Usa MM/AA."
            elif not re.fullmatch(r"\d{3,4}", cvv):
                error_pago = "El CVV debe tener 3 o 4 dígitos."
            else:
                referencia_pago = f"Tarjeta terminación {numero_tarjeta[-4:]}"
        elif metodo == "PAYPAL":
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", paypal_email):
                error_pago = "Escribe un correo válido de PayPal."
            else:
                referencia_pago = f"PayPal: {paypal_email}"
        elif metodo == "EFECTIVO":
            referencia_pago = "Pago en efectivo al recibir"

        if (
            error_datos
            or error_pago
            or punto not in dict(Publicacion.PUNTO_CHOICES)
            or metodo not in dict(Pedido.PAGO_CHOICES)
        ):
            messages.error(
                request,
                error_datos
                or error_pago
                or "Elige un punto de entrega y un método de pago.",
            )
            return render(
                request,
                "principal/checkout.html",
                {
                    "detalles": detalles,
                    "total": total,
                    "puntos": Publicacion.PUNTO_CHOICES,
                    "metodos": Pedido.PAGO_CHOICES,
                },
            )

        try:
            with transaction.atomic():
                por_vendedor = {}
                for detalle in detalles:
                    por_vendedor.setdefault(
                        detalle.publicacion.vendedor_id, []
                    ).append(detalle)

                grupo = _nuevo_grupo()
                estado_pago = "PENDIENTE" if metodo == "EFECTIVO" else "PAGADO"

                for vendedor_id, items in por_vendedor.items():
                    pedido = Pedido.objects.create(
                        comprador=request.user
                        if request.user.is_authenticated
                        else None,
                        comprador_nombre=nombre_invitado,
                        comprador_email=email_invitado,
                        comprador_telefono=telefono_invitado,
                        vendedor_id=vendedor_id,
                        folio=_nuevo_folio(),
                        grupo=grupo,
                        punto_entrega=punto,
                        metodo_pago=metodo,
                        estado_pago=estado_pago,
                        referencia_pago=referencia_pago,
                    )

                    subtotal = Decimal("0")
                    comision = Decimal("0")
                    total_pedido = Decimal("0")

                    for detalle in items:
                        publicacion = Publicacion.objects.select_for_update().get(
                            pk=detalle.publicacion_id
                        )

                        if not publicacion.activa:
                            raise ValueError(
                                f"{publicacion.titulo} ya no está disponible."
                            )
                        if (
                            publicacion.stock is not None
                            and publicacion.stock < detalle.cantidad
                        ):
                            raise ValueError(
                                f"Ya no hay suficientes unidades de {publicacion.titulo}."
                            )

                        PedidoDetalle.objects.create(
                            pedido=pedido,
                            publicacion=publicacion,
                            titulo=publicacion.titulo,
                            cantidad=detalle.cantidad,
                            precio_unitario=publicacion.precio_final,
                            monto_vendedor=publicacion.precio_vendedor,
                            monto_comision=publicacion.monto_comision,
                        )

                        subtotal += publicacion.precio_vendedor * detalle.cantidad
                        comision += publicacion.monto_comision * detalle.cantidad
                        total_pedido += publicacion.precio_final * detalle.cantidad

                        if publicacion.stock is not None:
                            publicacion.stock -= detalle.cantidad
                            publicacion.save(update_fields=["stock"])

                        detalle.delete()

                    pedido.subtotal = subtotal
                    pedido.comision = comision
                    pedido.total = total_pedido
                    pedido.save(update_fields=["subtotal", "comision", "total"])

                    _notificar(
                        pedido.vendedor,
                        f"Nuevo pedido {pedido.folio}",
                        f"{pedido.nombre_comprador} compró {len(items)} artículo(s).",
                        reverse("panel_vendedor"),
                    )

            request.session["ultimo_grupo"] = grupo
            messages.success(request, "¡Pedido confirmado!")
            return redirect(f"{reverse('confirmacion')}?grupo={grupo}")

        except ValueError as error:
            messages.error(request, str(error))
            return redirect("carrito")

    return render(
        request,
        "principal/checkout.html",
        {
            "detalles": detalles,
            "total": total,
            "puntos": Publicacion.PUNTO_CHOICES,
            "metodos": Pedido.PAGO_CHOICES,
        },
    )


@login_required
def confirmacion(request):
    grupo = request.GET.get("grupo", "").strip() or request.session.get(
        "ultimo_grupo", ""
    )

    pedidos = (
        Pedido.objects.select_related("vendedor")
        .prefetch_related("detalles")
        .order_by("folio")
    )

    if request.user.is_authenticated:
        pedidos = pedidos.filter(comprador=request.user)
    else:
        if not grupo:
            messages.info(
                request,
                "Guarda tu número de pedido para poder consultarlo.",
            )
            return redirect("home")
        pedidos = pedidos.filter(comprador__isnull=True)

    if grupo:
        pedidos = pedidos.filter(grupo=grupo)
    else:
        ultimo = pedidos.first()
        pedidos = pedidos.filter(grupo=ultimo.grupo) if ultimo else pedidos.none()

    return render(
        request,
        "principal/confirmacion.html",
        {
            "pedidos": pedidos,
            "total": sum((p.total for p in pedidos), Decimal("0")),
        },
    )


@login_required
def seguimiento(request, pk=None):
    visibles = Pedido.objects.filter(
        Q(comprador=request.user) | Q(vendedor=request.user)
    ).select_related("comprador", "vendedor").prefetch_related("detalles")

    if request.user.is_staff:
        visibles = Pedido.objects.all().select_related(
            "comprador", "vendedor"
        ).prefetch_related("detalles")

    if pk:
        pedido = get_object_or_404(visibles, pk=pk)
    else:
        pedido = visibles.first()

    if pedido is None:
        messages.info(request, "Todavía no tienes pedidos.")
        return redirect("productos")

    resena = getattr(pedido, "resena", None)
    puede_resenar = (
        pedido.comprador_id == request.user.id
        and pedido.estado == "ENTREGADO"
        and resena is None
    )

    secuencia = [
        ("PENDIENTE", "Pedido recibido"),
        ("EN_PREPARACION", "En preparación"),
        ("LISTO", "Listo para entrega"),
        ("ENTREGADO", "Entregado"),
    ]
    claves = [clave for clave, _ in secuencia]
    indice = claves.index(pedido.estado) if pedido.estado in claves else -1
    pasos = [
        {
            "clave": clave,
            "etiqueta": etiqueta,
            "estado": (
                "completado"
                if indice >= 0 and posicion < indice
                else "activo"
                if posicion == indice
                else "pendiente"
            ),
        }
        for posicion, (clave, etiqueta) in enumerate(secuencia)
    ]

    return render(
        request,
        "principal/seguimiento.html",
        {
            "pedido": pedido,
            "resena": resena,
            "puede_resenar": puede_resenar,
            "pasos": pasos,
        },
    )


# ---------------------------------------------------------------------------
# Cuenta
# ---------------------------------------------------------------------------

def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    next_url = request.POST.get("next") or request.GET.get("next") or ""

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)

        if user is not None:
            guest_key = request.session.session_key
            auth_login(request, user)
            _merge_guest_cart(user, guest_key)
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}
            ):
                return redirect(next_url)
            return redirect("home")

        messages.error(request, "Usuario o contraseña incorrectos.")

    return render(request, "principal/login.html", {"next": next_url})


def registro(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        formulario = RegistroClienteForm(request.POST, request.FILES)

        if formulario.is_valid():
            user = formulario.save()

            Perfil.objects.create(
                usuario=user,
                rol="VENDEDOR"
                if formulario.cleaned_data.get("quiere_vender")
                else "COMPRADOR",
                carrera=formulario.cleaned_data.get("carrera", ""),
                correo_institucional=user.email,
                credencial=formulario.cleaned_data.get("credencial"),
                estado_verificacion="PENDIENTE",
                verificado=False,
            )

            _notificar(
                user,
                "¡Bienvenido a UniMarket!",
                "Explora el catálogo o publica tu primer producto.",
                reverse("home"),
            )

            guest_key = request.session.session_key
            auth_login(request, user)
            _merge_guest_cart(user, guest_key)
            messages.success(request, "Tu cuenta se creó correctamente.")
            return redirect("home")
    else:
        formulario = RegistroClienteForm()

    return render(
        request,
        "principal/registro.html",
        {"form": formulario},
    )


@require_POST
def logout_view(request):
    auth_logout(request)
    messages.success(request, "Sesión cerrada.")
    return redirect("home")


@login_required
def perfil(request):
    perfil_obj = _perfil(request.user)

    if request.method == "POST":
        request.user.first_name = request.POST.get("nombre", "").strip()
        request.user.last_name = request.POST.get("apellido", "").strip()
        request.user.email = request.POST.get("email", "").strip()
        request.user.save(update_fields=["first_name", "last_name", "email"])
        perfil_obj.carrera = request.POST.get("carrera", "").strip()
        perfil_obj.telefono = request.POST.get("telefono", "").strip()
        perfil_obj.correo_institucional = request.POST.get("email", "").strip()

        credencial = request.FILES.get("credencial")
        if credencial:
            perfil_obj.credencial = credencial
            perfil_obj.estado_verificacion = "PENDIENTE"
            perfil_obj.verificado = False
            messages.info(
                request,
                "Tu credencial se envió. El administrador la revisará.",
            )

        perfil_obj.save()
        messages.success(request, "Tus datos se actualizaron.")
        return redirect("perfil")

    pedidos = (
        Pedido.objects.filter(comprador=request.user)
        .select_related("vendedor")
        .prefetch_related("detalles")
    )

    return render(
        request,
        "principal/perfil.html",
        {
            "perfil": perfil_obj,
            "pedidos": pedidos,
            "pedidos_vendidos": Pedido.objects.filter(vendedor=request.user).count(),
        },
    )


@login_required
def notificaciones(request):
    notificaciones_qs = request.user.notificaciones.all()
    lista = list(notificaciones_qs)
    notificaciones_qs.filter(leida=False).update(leida=True)
    return render(
        request,
        "principal/notificaciones.html",
        {"notificaciones": lista},
    )


# ---------------------------------------------------------------------------
# Vendedor
# ---------------------------------------------------------------------------

@login_required
@require_POST
def activar_vendedor(request):
    perfil_obj = _perfil(request.user)
    if not perfil_obj.es_vendedor:
        perfil_obj.rol = "VENDEDOR"
        perfil_obj.save(update_fields=["rol"])
        messages.success(
            request,
            "Tu perfil de vendedor está activo. Ya puedes publicar.",
        )
    return redirect("publicar")


@vendedor_required
def panel_vendedor(request):
    perfil_obj = _perfil(request.user)
    publicaciones = request.user.publicaciones.select_related("categoria")
    pedidos = (
        Pedido.objects.filter(vendedor=request.user)
        .select_related("comprador")
        .prefetch_related("detalles")
    )

    inicio_mes = timezone.now().replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )

    entregados = [p for p in pedidos if p.estado == "ENTREGADO"]
    ventas_mes = sum(
        d.monto_vendedor
        for p in entregados
        if p.fecha >= inicio_mes
        for d in p.detalles.all()
    )
    aportaciones = sum(
        d.monto_comision for p in entregados for d in p.detalles.all()
    )
    activos = pedidos.filter(estado__in=ESTADOS_ACTIVOS).count()

    return render(
        request,
        "principal/panel_vendedor.html",
        {
            "perfil": perfil_obj,
            "publicaciones": publicaciones,
            "pedidos": pedidos,
            "ventas_mes": ventas_mes,
            "aportaciones": aportaciones,
            "activos": activos,
            "calificacion": perfil_obj.calificacion,
        },
    )


@vendedor_required
def publicar(request):
    categorias_qs = Categoria.objects.filter(activa=True)

    if request.method == "POST":
        titulo = request.POST.get("titulo", "").strip()
        categoria_id = request.POST.get("categoria", "")
        tipo = request.POST.get("tipo", "PRODUCTO")
        condicion = request.POST.get("condicion", "NO_APLICA")
        descripcion = request.POST.get("descripcion", "").strip()
        punto = request.POST.get("punto_entrega", "BIBLIOTECA")
        stock_raw = request.POST.get("stock", "").strip()

        try:
            precio = Decimal(request.POST.get("precio", "0"))
            comision = Decimal(request.POST.get("comision", "10"))
        except InvalidOperation:
            precio = Decimal("0")
            comision = Decimal("10")

        errores = []
        if not titulo:
            errores.append("El título es obligatorio.")
        if not categoria_id.isdigit() or not Categoria.objects.filter(
            pk=categoria_id
        ).exists():
            errores.append("Elige una categoría válida.")
        if precio <= 0:
            errores.append("El precio debe ser mayor a cero.")
        if comision < 0 or comision >= 100:
            errores.append("La comisión debe estar entre 0 y 99 %.")
        if tipo not in dict(Publicacion.TIPO_CHOICES):
            errores.append("Tipo de publicación inválido.")
        if condicion not in dict(Publicacion.CONDICION_CHOICES):
            errores.append("Condición inválida.")
        if punto not in dict(Publicacion.PUNTO_CHOICES):
            errores.append("Punto de entrega inválido.")

        stock = None
        if stock_raw:
            try:
                stock = int(stock_raw)
                if stock < 0:
                    errores.append("El stock no puede ser negativo.")
            except ValueError:
                errores.append("El stock debe ser un número entero.")

        if errores:
            for error in errores:
                messages.error(request, error)
        else:
            emoji = {"PRODUCTO": "📦", "COMIDA": "🌮", "SERVICIO": "🎓"}[tipo]
            publicacion = Publicacion.objects.create(
                vendedor=request.user,
                categoria_id=int(categoria_id),
                titulo=titulo,
                descripcion=descripcion,
                tipo=tipo,
                condicion=condicion,
                emoji=emoji,
                precio_vendedor=precio,
                comision_porcentaje=comision,
                stock=stock,
                punto_entrega=punto,
                activa=True,
            )

            imagen = request.FILES.get("imagen")
            if imagen:
                from .models import ImagenPublicacion

                ImagenPublicacion.objects.create(
                    publicacion=publicacion, imagen=imagen
                )

            messages.success(request, "Tu publicación ya está en el catálogo.")
            return redirect("mis_publicaciones")

    return render(
        request,
        "principal/publicar.html",
        {"categorias": categorias_qs},
    )


@vendedor_required
def mis_publicaciones(request):
    publicaciones = request.user.publicaciones.select_related("categoria")
    return render(
        request,
        "principal/mis_publicaciones.html",
        {"publicaciones": publicaciones},
    )


@vendedor_required
@require_POST
def toggle_publicacion(request, pk):
    publicacion = get_object_or_404(
        Publicacion, pk=pk, vendedor=request.user
    )
    publicacion.activa = not publicacion.activa
    publicacion.save(update_fields=["activa"])
    messages.success(
        request,
        "Publicación activada." if publicacion.activa else "Publicación pausada.",
    )
    return redirect("mis_publicaciones")


@vendedor_required
def ganancias(request):
    detalles = (
        PedidoDetalle.objects.filter(pedido__vendedor=request.user)
        .select_related("pedido", "publicacion")
        .order_by("-pedido__fecha")
    )

    recibido = sum(
        d.monto_vendedor
        for d in detalles
        if d.pedido.estado == "ENTREGADO" and d.pedido.estado_pago == "PAGADO"
    )
    por_cobrar = sum(
        d.monto_vendedor
        for d in detalles
        if not (
            d.pedido.estado == "ENTREGADO"
            and d.pedido.estado_pago == "PAGADO"
        )
    )
    aportado = sum(d.monto_comision for d in detalles)

    return render(
        request,
        "principal/ganancias.html",
        {
            "detalles": detalles,
            "recibido": recibido,
            "por_cobrar": por_cobrar,
            "aportado": aportado,
        },
    )


@vendedor_required
@require_POST
def cambiar_estado_pedido(request, pk):
    pedido = get_object_or_404(Pedido, pk=pk, vendedor=request.user)
    nuevo = request.POST.get("estado", "")

    if nuevo not in TRANSICIONES.get(pedido.estado, []):
        messages.error(request, "Ese cambio de estado no es válido.")
        return redirect("panel_vendedor")

    pedido.estado = nuevo
    pedido.save(update_fields=["estado"])

    if pedido.comprador:
        _notificar(
            pedido.comprador,
            f"Tu pedido {pedido.folio} cambió de estado",
            f"Ahora está: {pedido.get_estado_display()}.",
            reverse("seguimiento", args=[pedido.pk]),
        )

    messages.success(request, "Estado del pedido actualizado.")
    return redirect("panel_vendedor")


@login_required
@require_POST
def crear_resena(request, pk):
    pedido = get_object_or_404(
        Pedido,
        pk=pk,
        comprador=request.user,
        estado="ENTREGADO",
    )

    if hasattr(pedido, "resena"):
        messages.error(request, "Ya calificaste este pedido.")
        return redirect("seguimiento", pk=pedido.pk)

    try:
        calificacion = int(request.POST.get("calificacion", "5"))
    except ValueError:
        calificacion = 5
    calificacion = min(5, max(1, calificacion))

    Resena.objects.create(
        pedido=pedido,
        comprador=request.user,
        vendedor=pedido.vendedor,
        calificacion=calificacion,
        comentario=request.POST.get("comentario", "").strip(),
    )

    _notificar(
        pedido.vendedor,
        "Recibiste una nueva reseña",
        f"{request.user.username} te calificó con {calificacion}/5.",
        reverse("perfil_vendedor", args=[pedido.vendedor.pk]),
    )

    messages.success(request, "¡Gracias por calificar!")
    return redirect("seguimiento", pk=pedido.pk)


# ---------------------------------------------------------------------------
# Páginas informativas y paneles que siguen siendo visuales
# ---------------------------------------------------------------------------

@login_required
@login_required
def chat(request, username=None):
    if username:
        otro_usuario = get_object_or_404(User, username=username)
    else:
        # Última persona con la que conversó
        ultimo = (
            Mensaje.objects.filter(
                Q(emisor=request.user) | Q(receptor=request.user)
            )
            .order_by("-fecha")
            .first()
        )
        if ultimo:
            otro_usuario = (
                ultimo.receptor
                if ultimo.emisor_id == request.user.id
                else ultimo.emisor
            )
        else:
            otro_usuario = None

    mensajes = []
    conversaciones = []

    if otro_usuario and otro_usuario != request.user:
        mensajes = (
            Mensaje.objects.filter(
                Q(emisor=request.user, receptor=otro_usuario)
                | Q(emisor=otro_usuario, receptor=request.user)
            )
            .select_related("emisor", "receptor", "publicacion")
            .order_by("fecha")
        )
        mensajes.filter(
            receptor=request.user, leido=False
        ).update(leido=True)

        ids = set(
            Mensaje.objects.filter(emisor=request.user).values_list(
                "receptor_id", flat=True
            )
        ) | set(
            Mensaje.objects.filter(receptor=request.user).values_list(
                "emisor_id", flat=True
            )
        )
        ids.add(otro_usuario.id)
        conversaciones = User.objects.filter(id__in=ids).exclude(
            id=request.user.id
        )

    publicacion = None
    publicacion_id = request.GET.get("publicacion")
    if publicacion_id and publicacion_id.isdigit():
        publicacion = Publicacion.objects.filter(pk=publicacion_id).first()

    return render(
        request,
        "principal/chat.html",
        {
            "otro_usuario": otro_usuario,
            "mensajes": mensajes,
            "conversaciones": conversaciones,
            "publicacion": publicacion,
        },
    )


@login_required
@require_POST
def enviar_mensaje(request):
    username = request.POST.get("receptor", "").strip()
    texto = request.POST.get("texto", "").strip()

    receptor = get_object_or_404(User, username=username)

    if receptor == request.user:
        messages.error(request, "No puedes enviarte mensajes a ti mismo.")
        return redirect("chat")

    if texto:
        publicacion = None
        publicacion_id = request.POST.get("publicacion", "")
        if publicacion_id.isdigit():
            publicacion = Publicacion.objects.filter(
                pk=publicacion_id
            ).first()

        Mensaje.objects.create(
            emisor=request.user,
            receptor=receptor,
            publicacion=publicacion,
            texto=texto,
        )

        _notificar(
            receptor,
            f"Nuevo mensaje de {request.user.username}",
            texto[:80],
            reverse("chat", args=[request.user.username]),
        )

    return redirect("chat", username=receptor.username)


def promocion(request):
    return render(request, "principal/promocion.html")


@vendedor_required
def actualizar_horario(request):
    return render(request, "principal/actualizar_horario.html")


def roles(request):
    return render(request, "principal/roles.html")


def nosotros(request):
    return render(request, "principal/nosotros.html")


def contacto(request):
    formulario = ContactoForm(request.POST or None)

    if request.method == "POST" and formulario.is_valid():
        mensaje = formulario.save()

        send_mail(
            subject=f"Contacto UniMarket: {mensaje.asunto}",
            message=(
                f"Nombre: {mensaje.nombre}\n"
                f"Correo: {mensaje.correo}\n\n"
                f"{mensaje.mensaje}"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[
                getattr(settings, "CONTACTO_EMAIL", "admin@itp.edu.mx")
            ],
            fail_silently=True,
        )

        for administrador in User.objects.filter(is_superuser=True):
            _notificar(
                administrador,
                "Nuevo mensaje de contacto",
                mensaje.asunto,
                reverse("admin_panel:mensajes"),
            )

        messages.success(
            request,
            "Tu mensaje se envió correctamente. El administrador lo revisará.",
        )
        return redirect("contacto")

    return render(
        request,
        "principal/contacto.html",
        {"form": formulario},
    )
