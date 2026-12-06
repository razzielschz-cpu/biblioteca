"""ISBN-10: pesos 10 a 1 (X vale 10), suma múltiplo de 11. ISBN-13: prefijo 978/979, pesos 1 y 3, suma múltiplo de 10."""
import re

from django.core.exceptions import ValidationError


def normalizar_isbn(valor):
    """Quita guiones y espacios y pasa la X a mayúscula: '0-306-40615-2' -> '0306406152'."""
    return re.sub(r'[\s-]', '', valor or '').upper()


def es_isbn10_valido(isbn):
    if not re.fullmatch(r'[0-9]{9}[0-9X]', isbn):
        return False
    suma = sum((10 - posicion) * (10 if caracter == 'X' else int(caracter))
               for posicion, caracter in enumerate(isbn))
    return suma % 11 == 0


def es_isbn13_valido(isbn):
    if not re.fullmatch(r'97[89][0-9]{10}', isbn):
        return False
    suma = sum(int(digito) * (1 if posicion % 2 == 0 else 3)
               for posicion, digito in enumerate(isbn))
    return suma % 10 == 0


def validar_isbn(valor):
    isbn = normalizar_isbn(valor)
    if len(isbn) == 10:
        if not re.fullmatch(r'[0-9]{9}[0-9X]', isbn):
            raise ValidationError('El ISBN-10 solo admite dígitos y una X al final.', code='isbn_formato')
        if not es_isbn10_valido(isbn):
            raise ValidationError('El dígito verificador del ISBN-10 no es correcto.', code='isbn_verificador')
    elif len(isbn) == 13:
        if not re.fullmatch(r'97[89][0-9]{10}', isbn):
            raise ValidationError('El ISBN-13 debe tener solo dígitos y empezar con 978 o 979.', code='isbn_formato')
        if not es_isbn13_valido(isbn):
            raise ValidationError('El dígito verificador del ISBN-13 no es correcto.', code='isbn_verificador')
    else:
        raise ValidationError('El ISBN debe tener 10 o 13 caracteres (sin contar guiones).', code='isbn_longitud')
