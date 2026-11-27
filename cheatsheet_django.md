# Cheatsheet — Patrones repetibles del proyecto Posgrado (Django + DRF)

Guía de referencia rápida. Cada vez que armes un módulo nuevo, seguí estos 6 pasos en orden.

---

## 0. Crear la app

Si el módulo no vive dentro de una app ya existente:

```powershell
python manage.py startapp nombre_app
Move-Item nombre_app apps\nombre_app
```

En `apps/nombre_app/apps.py`:

```python
name = 'apps.nombre_app'
```

Registrar la app en `INSTALLED_APPS` (`config/settings.py`).

---

## 1. `inspectdb` — descubrir la estructura real de la tabla

```powershell
python manage.py inspectdb nombre_tabla --database=default > apps\nombre_app\salida.py
```

> ⚠️ Si el archivo generado tira `SyntaxError: source code string cannot contain null bytes` al usarlo, es un problema de codificación. PowerShell puede guardar el resultado de `>` en UTF-16.
>
> **Solución:** copiar el contenido a un archivo nuevo creado desde el editor (UTF-8 por defecto), en lugar de editar directamente el archivo generado.

---

## 2. Modelo — limpiar lo que generó `inspectdb`

```python
from django.db import models

from apps.core.models import AuditoriaModel


class NombreModelo(AuditoriaModel):
    campo_normal = models.CharField(
        max_length=100,
        db_comment='...',
    )

    campo_opcional = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        db_comment='...',
    )

    # Si la columna real no sigue snake_case
    # (ej. camelCase heredado de Nest):
    campo_limpio = models.CharField(
        db_column='nombreRealFeo',
        max_length=10,
        blank=True,
        null=True,
    )

    # Relación con otra tabla:
    otro_modelo = models.ForeignKey(
        'nombre_app.OtroModelo',
        on_delete=models.PROTECT,
        # Pensar el comportamiento:
        # PROTECT / CASCADE / SET_NULL
        db_column='id_otro_modelo',
        db_comment='...',
    )

    class Meta:
        managed = False
        db_table = 'nombre_tabla_real'

    def __str__(self):
        return f"{self.campo_normal}"
```

### Checklist al limpiar el `inspectdb`

* [ ] Sacar los 6 campos `field_estado`, `field_transaccion`, etc. → ya vienen de `AuditoriaModel`.
* [ ] Sacar el `id` → ya viene de `AuditoriaModel`.
* [ ] Renombrar la clase a algo limpio (`PsgPersona` → `Persona`).
* [ ] Usar nombres de campo en `snake_case` + `db_column` si la columna real no lo es.
* [ ] Definir `on_delete` a propósito. No dejar `DO_NOTHING` por defecto sin pensarlo.
* [ ] Agregar `max_length` obligatorio en todo `CharField`.

---

## 3. Serializer

```python
from rest_framework import serializers

from .models import NombreModelo


class NombreModeloSerializer(serializers.ModelSerializer):
    class Meta:
        model = NombreModelo
        fields = '__all__'
        read_only_fields = [
            'id',
            'fecha_creacion',
            'fecha_modificacion',
        ]
```

---

## 4. View

```python
from rest_framework.viewsets import ModelViewSet

from apps.core.mixins import RespuestaEstandarMixin
from apps.core.pagination import PaginacionEstandar

from .models import NombreModelo
from .serializers import NombreModeloSerializer


class NombreModeloViewSet(RespuestaEstandarMixin, ModelViewSet):
    queryset = NombreModelo.objects.all()
    serializer_class = NombreModeloSerializer
    pagination_class = PaginacionEstandar
```

> ⚠️ **El orden de herencia importa.**
>
> `RespuestaEstandarMixin` debe ir **antes** que `ModelViewSet`.
>
> Python resuelve métodos repetidos (`list`, `create`, etc.) de izquierda a derecha. Si se invierte el orden, el mixin no se ejecutará como se espera.

---

## 5. URLs de la app

```python
from rest_framework.routers import DefaultRouter

from .views import NombreModeloViewSet


router = DefaultRouter()
router.register(
    'nombre-ruta',
    NombreModeloViewSet,
    basename='nombre-modelo',
)

urlpatterns = router.urls
```

Conectar en `config/urls.py`:

```python
path('api/', include('apps.nombre_app.urls')),
```

---

## 6. Verificar

Ejecutar:

```powershell
python manage.py check
```

Probar en el navegador:

```text
http://127.0.0.1:8000/api/nombre-ruta/
```

---

## Errores ya vistos (y cómo se resolvieron)

| Error                                             | Causa                                                                              | Solución                                                                                                  |
| ------------------------------------------------- | ---------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| `SyntaxError: null bytes`                         | Archivo guardado en UTF-16 por `>` de PowerShell                                   | Recrear el archivo en UTF-8                                                                               |
| `fields.E300` / `E307`                            | La `ForeignKey` apunta a un modelo que todavía no existe                           | Crear el modelo faltante                                                                                  |
| `fields.E304` / `E305` (reverse accessor clashes) | `related_name` repetido en un modelo abstracto heredado por varios modelos         | Usar `related_name='%(app_label)s_%(class)s_sufijo'`, con sufijo distinto por cada campo del mismo modelo |
| `check` no valida una FK a un modelo inexistente  | El modelo abstracto nunca se valida solo; solo cuando un modelo concreto lo hereda | Es normal, no es un bug                                                                                   |

---

## Mapa de apps (arquitectura acordada)

| App                       | Contenido                                                                    |
| ------------------------- | ---------------------------------------------------------------------------- |
| `core`                    | `AuditoriaModel`, `RespuestaEstandarMixin`, `PaginacionEstandar`             |
| `usuarios`                | `Usuario`, `Personal`                                                        |
| `autenticacion`           | JWT, sesiones, refresh tokens                                                |
| `autorizacion`            | Roles, permisos, módulos                                                     |
| `academico`               | `Persona`, `Programa`, `GradoAcademico`, `Titulado`                          |
| `ceremonia`               | `Sala`, `Butaca`, `AsignacionButaca`, `Asistencia`, `Colacion`, `Comunicado` |
| `mensajeria`              | Envío de emails/plantillas                                                   |
| `notificaciones` (futuro) | WebSockets con Django Channels                                               |
