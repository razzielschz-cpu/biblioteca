"""
Vistas de la API REST.

    /api/libros/          CRUD de libros (lectura: cualquier usuario; escritura: admin)
    /api/prestamos/       consultar y registrar préstamos
    /api/devoluciones/    consultar y registrar devoluciones
    /api/token/           obtener un token de autenticación
"""
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.permisos import es_administrador
from libros import services as libros_services
from prestamos import services as prestamos_services

from .permissions import EsAdministrador, EsAdministradorOSoloLectura
from .serializers import (LibroSerializer, NuevaDevolucionSerializer, NuevoPrestamoSerializer,
                          PrestamoSerializer)


class ReglaDeNegocioError(APIException):
    """Se responde con 400 y el motivo, p. ej. 'No hay ejemplares disponibles'."""
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = 'regla_de_negocio'


class ConflictoError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = 'conflicto'


class LibroViewSet(viewsets.ModelViewSet):
    serializer_class = LibroSerializer
    permission_classes = [EsAdministradorOSoloLectura]

    def get_queryset(self):
        """Filtros: ?q=texto&campo=todos|titulo|autor|isbn"""
        return libros_services.buscar_libros(
            self.request.query_params.get('q', ''),
            self.request.query_params.get('campo', 'todos'),
            incluir_inactivos=es_administrador(self.request.user),
        )

    def destroy(self, request, *args, **kwargs):
        libro = self.get_object()
        try:
            resultado = libros_services.dar_de_baja(libro.pk)
        except libros_services.LibroError as error:
            raise ConflictoError(str(error)) from error
        if resultado == 'eliminado':
            return Response(status=status.HTTP_204_NO_CONTENT)
        return Response({'detail': 'El libro tiene historial: se dio de baja (activo=false).'},
                        status=status.HTTP_200_OK)


class PrestamosBaseViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin,
                           viewsets.GenericViewSet):
    """Lectura común: el admin ve todo, el usuario regular solo lo suyo (DRY)."""
    serializer_class = PrestamoSerializer
    estado_fijo = ''

    def get_permissions(self):
        if self.action == 'create':
            return [IsAuthenticated(), EsAdministrador()]
        return [IsAuthenticated()]

    def get_queryset(self):
        usuario = None if es_administrador(self.request.user) else self.request.user
        estado = self.estado_fijo or self.request.query_params.get('estado', '')
        return prestamos_services.listar_prestamos(usuario=usuario, estado=estado).order_by('-id')

    def _responder(self, prestamo, codigo=status.HTTP_201_CREATED):
        return Response(PrestamoSerializer(prestamo).data, status=codigo)


class PrestamoViewSet(mixins.CreateModelMixin, PrestamosBaseViewSet):
    """GET lista/detalle (?estado=activos|vencidos|devueltos). POST registra (admin)."""

    def create(self, request, *args, **kwargs):
        entrada = NuevoPrestamoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        try:
            prestamo = prestamos_services.registrar_prestamo(
                datos['usuario'], datos['libro'], fecha_limite=datos.get('fecha_limite'),
                registrado_por=request.user,
            )
        except prestamos_services.PrestamoError as error:
            raise ReglaDeNegocioError(str(error)) from error
        return self._responder(prestamo)


class DevolucionViewSet(mixins.CreateModelMixin, PrestamosBaseViewSet):
    """GET lista los préstamos ya devueltos. POST registra una devolución (admin)."""
    estado_fijo = 'devueltos'

    def create(self, request, *args, **kwargs):
        entrada = NuevaDevolucionSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data
        try:
            prestamo = prestamos_services.registrar_devolucion(
                datos['prestamo'], fecha_devolucion=datos.get('fecha_devolucion')
            )
        except prestamos_services.PrestamoError as error:
            raise ReglaDeNegocioError(str(error)) from error
        return self._responder(prestamo)
