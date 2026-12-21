# Mensajes del usuario del ejemplo

Los usa `scripts/generar_ejemplo.py` para reproducir la conversación con SpecLab. El usuario escribe aquí solo el **primer mensaje de cada fase**; después, un segundo Gemini hace de usuario y contesta a lo que SpecLab pregunta, a partir de la ficha de cada fase (si la pregunta no está en la ficha, decide algo coherente con ella). Así la conversación es coherente aunque las preguntas del asistente cambien de una ejecución a otra. Las respuestas de SpecLab, el PRD y el documento técnico los genera la aplicación real (Gemini y el RAG del corpus).

El ejemplo es propio: una aplicación de compraventa de pisos entre particulares, con un stack (Flask, PostgreSQL, Jinja2 y Docker) distinto al del ejemplo del curso. En la aplicación, «Generar PRD» y «Generar documento técnico» son botones, así que no aparecen como mensajes.

## Primer mensaje de producto

Quiero crear una aplicación web de compraventa de pisos entre particulares, sin inmobiliarias de por medio. Los vendedores publican su anuncio y los compradores los encuentran y contactan directamente con ellos.

## Ficha del producto

- Cada anuncio tiene título, descripción, precio, superficie, número de habitaciones, zona (ciudad y barrio) y entre 1 y 10 fotografías.
- Solo los usuarios registrados pueden publicar anuncios; cualquier visitante puede buscar y ver anuncios sin registrarse.
- La búsqueda es por zona y rango de precio, y opcionalmente por superficie y número de habitaciones; se ordena por precio o por fecha de publicación.
- Contacto: chat interno asociado a cada anuncio, sin mostrar correo ni teléfono de nadie. Solo el comprador y el vendedor ven la conversación. El comprador debe estar registrado para escribir.
- El vendedor edita, pausa, marca como vendido o elimina sus anuncios desde un panel personal. Un anuncio pausado o vendido deja de aparecer en las búsquedas.
- Registro con correo y contraseña, con verificación del correo mediante un enlace antes de publicar o escribir mensajes.
- Todo es gratuito: sin planes de pago ni anuncios destacados por ahora.
- Los compradores pueden marcar anuncios como favoritos y ver una lista, con aviso cuando baje el precio de alguno.
- Avisos y mensajes nuevos: dentro de la web (indicador de novedades) y también por correo electrónico.
- Solo web, en español, pensada para móvil y ordenador. Sin pagos, sin gestión de visitas ni trámites.

## Primer mensaje técnico

Quiero un backend en Python con Flask y una base de datos PostgreSQL.

## Ficha técnica

- Interfaz renderizada desde el propio Flask con plantillas Jinja2, sin un framework de JavaScript separado.
- Las fotografías se guardan en el disco del servidor, en un volumen de Docker, con miniaturas generadas al subirlas; en la base de datos solo se guarda la ruta.
- Autenticación con sesiones de Flask en una cookie segura, contraseñas con hash (bcrypt o argon2) y verificación del correo con un token firmado de caducidad corta.
- Chat: sondeo periódico (*polling*) con JavaScript sencillo, sin WebSockets, para no añadir complejidad.
- Despliegue con Docker Compose (Flask con gunicorn, PostgreSQL y Nginx como proxy inverso) en un VPS.
- Equipo pequeño (1-2 personas) con experiencia en Python; se prefiere lo sencillo y mantenible.
