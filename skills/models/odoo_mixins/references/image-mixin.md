# image.mixin

En 15–19 los campos del mixin consultado son image_1920, image_1024, image_512,
image_256 e image_128. No image/image_medium/image_small ni tamaños fijos en MB.
El coste depende de imágenes reales, resize, almacenamiento y volumen; medir.
No sustituir con búsqueda ir.attachment por fila. Binary attachment=True y política
de acceso deben revisarse explícitamente. No heredar product.product como modelo
nuevo para añadir imagen: ya dispone de capacidades que conviene reutilizar.
