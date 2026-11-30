from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import MensajeContacto


class RegistroClienteForm(UserCreationForm):

    first_name = forms.CharField(
        label="Nombre(s)",
        max_length=150,
        required=True,
    )

    last_name = forms.CharField(
        label="Apellidos",
        max_length=150,
        required=True,
    )

    email = forms.EmailField(
        label="Correo institucional",
        required=True,
    )

    carrera = forms.CharField(
        label="Carrera",
        max_length=120,
        required=False,
    )

    quiere_vender = forms.BooleanField(
        label="También quiero vender",
        required=False,
    )

    credencial = forms.ImageField(
        label="Foto de tu credencial (obligatoria si quieres vender)",
        required=False,
        help_text="Sube una foto clara de tu credencial del ITP.",
    )

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "carrera",
            "password1",
            "password2",
            "quiere_vender",
            "credencial",
        ]

    def clean(self):
        cleaned = super().clean()

        if cleaned.get("quiere_vender") and not cleaned.get("credencial"):
            self.add_error(
                "credencial",
                "Para vender necesitas subir una foto de tu credencial.",
            )

        return cleaned

    def clean_email(self):
        email = self.cleaned_data["email"]

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Este correo electrónico ya está registrado."
            )

        return email


class ContactoForm(forms.ModelForm):

    class Meta:
        model = MensajeContacto
        fields = ["nombre", "correo", "asunto", "mensaje"]

        widgets = {
            "mensaje": forms.Textarea(
                attrs={
                    "rows": 6,
                    "placeholder": "Cuéntanos qué necesitas…",
                }
            ),
        }
