# Web pública de huéspedes

Sitio adaptable para consultar disponibilidad y enviar solicitudes de reserva. Las imágenes de `assets/` son locales y se sirven con Nginx. La web consume únicamente los endpoints públicos de `/api/v1/publico`; el hotel confirma las solicitudes desde la consola del personal.

Con Docker Compose, abre `http://localhost:8082`. Para probar desde otro dispositivo de la misma red, abre `http://IP-DEL-SERVIDOR:8082`. El acceso por internet requiere publicar el servicio detrás de un dominio con HTTPS.
