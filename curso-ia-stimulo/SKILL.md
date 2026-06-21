---
name: curso-ia-stimulo
description: >-
  Base de conocimiento y asistente de autoría del programa de formación interna
  de IA de Stimulo (estudio de diseño). Úsala SIEMPRE que se trabaje en el curso
  "Dominar Claude" de Stimulo: desarrollar o ampliar módulos, apartados o
  subtemas; redactar introducciones, fundamentos, ejemplos prácticos, ejercicios
  o recursos; preparar lecciones, apuntes o material; rellenar o editar
  js/content.js; o mantener coherencia con el temario. Dispara también aunque no
  se nombre "Stimulo" si se habla de los 20 módulos del programa, de los 5
  apartados (intro / fundamentos / ejemplos / ejercicios / recursos), o de formar
  al equipo (marketing, ingeniería mecánica/CAD, diseño 3D, compras y
  administración con Holded) en el uso de Claude e IA.
---

# Curso de IA interno de Stimulo — autoría de contenido

Esta skill te da **todo el contexto y el material** del programa de formación en
IA de Stimulo para que puedas **escribir, ampliar y mantener** el contenido del
curso de forma coherente, práctica y aterrizada al estudio.

El curso vive en una herramienta web interna (panel de Stimulo). El contenido
formativo se guarda en `js/content.js` del proyecto y se renderiza por módulos.
El objetivo de esta skill es ayudarte a **convertir el temario en lecciones
reales** listas para integrar.

## Qué hay aquí (lee según necesites)

Carga el archivo de referencia que corresponda a lo que estés haciendo:

- **`references/temario.md`** — El índice completo: **4 secciones · 20 módulos ·
  5 apartados · 10 subtemas cada uno (1.000 puntos)**. Es el mapa de todo lo que
  hay que desarrollar. Empieza aquí para saber qué toca y con qué encaja.
- **`references/contexto-estilo.md`** — Quién es la audiencia, el tono, las 4
  áreas del estudio, la ruta de niveles y los **datos de referencia de modelos
  Claude (para no inventar)**. Léelo antes de redactar para acertar el registro.
- **`references/formato-contenido.md`** — Cómo está estructurado `content.js`, el
  **markdown-light** que admite el renderizador, cómo escribir cada apartado y la
  especificación de las **prácticas de ~2,5 min**. Léelo cuando vayas a generar
  contenido que se pegará en el repo.

## Flujo de trabajo recomendado

1. **Sitúate en el temario.** Abre `references/temario.md` y localiza el módulo y
   el apartado (o subtema) a desarrollar. Cada módulo tiene un `id` (p. ej.
   `prompt-engineering`) que es la clave para mapearlo a `content.js`.
2. **Ajusta el registro.** Repasa `references/contexto-estilo.md`: audiencia
   profesional **sin base técnica en IA**, tono de formador, español de España,
   ejemplos ambientados en marketing / ingeniería-CAD / diseño 3D / admin con
   Holded.
3. **Desarrolla con profundidad real.** Convierte cada subtema en contenido útil:
   nada de relleno ni lenguaje publicitario. Explica el *porqué*, da ejemplos
   concretos y, donde aplique, **código verificable** (indica versión).
4. **Respeta el formato de salida.** Si el contenido va a `content.js`, sigue
   `references/formato-contenido.md` (markdown-light + estructura de campos). Las
   prácticas deben rondar los **2,5 min**.
5. **Mantén la coherencia.** No repitas lo que ya dice otro apartado; amplía y
   conecta con módulos relacionados (la sección de ingeniería se apoya en
   `agente-python`; la de administración encadena módulos previos).

## Reglas de calidad (resumen)

- **Precisión > volumen.** Verifica nombres de modelos, APIs y comandos. Si no lo
  puedes verificar, márcalo con `(?)`.
- **Aterrizado al estudio.** Cada ejemplo debería poder usarse tal cual en
  Stimulo (cliente ficticio, BOM real, factura real, campaña real…).
- **Acción, no teoría.** Prioriza "haz esto" sobre la disertación. Los ejercicios
  son manos a la obra.
- **Seguridad y criterio humano.** En automatizaciones de compras, CRM, facturas
  y contabilidad: genera borradores, deja siempre el envío/aprobación al humano y
  recuerda que la contabilidad la valida un profesional.

## Cómo se integra

- **Contenido → repo:** el resultado se pega en los campos de `js/content.js`
  (`intro`, `fundamentos`, `ejemplos`, `ejercicios`, `recursos`) del módulo
  correspondiente. Ver `references/formato-contenido.md`.
- **PDFs didácticos:** para convertir un apartado o lección en un PDF con la
  estética del curso, usa la skill complementaria **`temario-ia-pdf`** si está
  disponible. Esta skill (`curso-ia-stimulo`) aporta el *conocimiento*; aquella
  aporta el *formato visual*.
