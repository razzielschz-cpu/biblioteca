from django.contrib import admin

from .models import ConfiguracionBiblioteca, Prestamo


@admin.register(Prestamo)
class PrestamoAdmin(admin.ModelAdmin):
    list_display = ('libro', 'usuario', 'fecha_prestamo', 'fecha_limite', 'fecha_devolucion',
                    'estado', 'dias_retraso', 'multa')
    list_filter = ('estado',)
    search_fields = ('libro__titulo', 'usuario__username')
    # Los préstamos se crean/devuelven desde el sistema para respetar las reglas.
    readonly_fields = [f.name for f in Prestamo._meta.fields]

    def has_add_permission(self, request):
        return False


admin.site.register(ConfiguracionBiblioteca)
