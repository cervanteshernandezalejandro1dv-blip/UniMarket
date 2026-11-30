from django import forms

from .models import ImagenPublicacion, Publicacion


class PublicacionForm(forms.ModelForm):

    imagen = forms.ImageField(
        required=False,
        label="Foto de portada",
    )

    class Meta:
        model = Publicacion
        fields = [
            "titulo",
            "tipo",
            "categoria",
            "condicion",
            "descripcion",
            "emoji",
            "precio_vendedor",
            "comision_porcentaje",
            "stock",
            "punto_entrega",
            "vendedor",
            "activa",
        ]

        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 4}),
        }

    def save(self, commit=True):
        publicacion = super().save(commit=commit)

        if commit:
            imagen = self.cleaned_data.get("imagen")
            if imagen:
                ImagenPublicacion.objects.create(
                    publicacion=publicacion,
                    imagen=imagen,
                )

        return publicacion
