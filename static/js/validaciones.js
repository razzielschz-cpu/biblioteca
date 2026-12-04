/*
 * Validaciones en el navegador (frontend).
 * Sirven para avisar rápido al usuario, pero NO reemplazan las del servidor:
 * Django vuelve a validar todo antes de guardar.
 *
 * Se activan con atributos en los campos:
 *   data-validar="isbn"        -> ISBN-10 / ISBN-13 con dígito verificador
 *   data-validar="contrasena"  -> contraseña segura (8+, mayúscula, minúscula, número)
 *   data-igual-a="id_campo"    -> debe ser igual a otro campo (confirmar contraseña)
 *   data-confirmar="mensaje"   -> (en <form>) pide confirmación antes de enviar
 */
(function () {
  'use strict';

  // --- ISBN (misma lógica que libros/validators.py) ---
  function isbn10Valido(c) {
    if (!/^[0-9]{9}[0-9X]$/.test(c)) return false;
    var suma = 0;
    for (var i = 0; i < 10; i++) {
      suma += (10 - i) * (c[i] === 'X' ? 10 : parseInt(c[i], 10));
    }
    return suma % 11 === 0;
  }

  function isbn13Valido(c) {
    if (!/^97[89][0-9]{10}$/.test(c)) return false;
    var suma = 0;
    for (var i = 0; i < 13; i++) {
      suma += parseInt(c[i], 10) * (i % 2 === 0 ? 1 : 3);
    }
    return suma % 10 === 0;
  }

  var reglas = {
    isbn: function (valor) {
      var c = valor.replace(/[\s-]/g, '').toUpperCase();
      if (c.length === 10) return isbn10Valido(c) ? '' : 'ISBN-10 inválido: revisa el dígito verificador.';
      if (c.length === 13) return isbn13Valido(c) ? '' : 'ISBN-13 inválido: debe empezar con 978/979 y tener dígito verificador correcto.';
      return 'El ISBN debe tener 10 o 13 caracteres (sin guiones).';
    },
    contrasena: function (valor) {
      if (valor.length < 8) return 'Debe tener al menos 8 caracteres.';
      if (!/[A-Z]/.test(valor)) return 'Debe tener al menos una letra mayúscula.';
      if (!/[a-z]/.test(valor)) return 'Debe tener al menos una letra minúscula.';
      if (!/[0-9]/.test(valor)) return 'Debe tener al menos un número.';
      return '';
    }
  };

  // Permite que otros módulos agreguen reglas (por ejemplo, ISBN).
  window.BibliotecaValidaciones = reglas;

  function mostrarError(campo, mensaje) {
    campo.setCustomValidity(mensaje);
    campo.classList.toggle('invalido', mensaje !== '');
    var contenedor = campo.closest('.campo');
    var aviso = contenedor ? contenedor.querySelector('.error-js') : null;
    if (aviso) {
      aviso.textContent = mensaje;
      aviso.hidden = mensaje === '';
    }
  }

  function validarCampo(campo) {
    var valor = campo.value.trim();
    var mensaje = '';
    var regla = campo.dataset.validar;
    if (valor !== '' && regla && reglas[regla]) {
      mensaje = reglas[regla](valor);
    }
    if (!mensaje && campo.dataset.igualA) {
      var otro = document.getElementById(campo.dataset.igualA);
      if (otro && valor !== '' && valor !== otro.value.trim()) {
        mensaje = 'Las contraseñas no coinciden.';
      }
    }
    mostrarError(campo, mensaje);
  }

  document.addEventListener('DOMContentLoaded', function () {
    var campos = document.querySelectorAll('[data-validar], [data-igual-a]');
    campos.forEach(function (campo) {
      campo.addEventListener('input', function () { validarCampo(campo); });
      campo.addEventListener('blur', function () { validarCampo(campo); });
    });

    document.querySelectorAll('form[data-confirmar]').forEach(function (formulario) {
      formulario.addEventListener('submit', function (evento) {
        if (!window.confirm(formulario.dataset.confirmar)) evento.preventDefault();
      });
    });
  });
})();
