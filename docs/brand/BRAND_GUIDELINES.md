# TurnosMed — Guía de Marca e Identidad Visual

> Guía compacta de uso del logotipo oficial **Custodia** de **TurnosMed** (Sistema de Gestión de Turnos Multicanal, Sala de Espera e Historia Clínica Electrónica).

---

## 1. El logotipo (*Custodia*)
- **Idea:** Un escudo clínico geométrico —que sintetiza la segregación estricta de funciones (`CA-03`), la inmutabilidad de la Historia Clínica Electrónica (`RN-03`) y la protección de datos sensibles de salud (Leyes 25.326 y 26.529)— se abre en una ventana horaria exacta entre las 12 y las 3 para alojar la cruz médica.
- **Versiones oficiales:**
  - **Horizontal (primaria):** `docs/brand/svg/turnosmed-horizontal-color.svg` (claro) · `turnosmed-horizontal-dark.svg` (oscuro)
  - **Apilada:** `docs/brand/svg/turnosmed-stacked-color.svg` · `turnosmed-stacked-dark.svg`
  - **Símbolo solo:** `turnosmed-symbol-color.svg` · `turnosmed-symbol-dark.svg` (ópticamente afinado contra irradiación blanco-sobre-oscuro)
  - **Corte de tamaño pequeño (`16–28 px`):** `turnosmed-symbol-small.svg` · `turnosmed-symbol-small-dark.svg`
  - **Monocromo:** `turnosmed-symbol-black.svg`, `turnosmed-symbol-white.svg`, `turnosmed-symbol-mono-0f766e.svg`, `turnosmed-symbol-mono-0f172a.svg`
  - **App Icon / Favicon Web & PWA:** `frontend/public/favicon.svg`, `favicon.ico`, `favicon-{16,32,48}.png`, `apple-touch-icon.png`, `icon-{192,512}.png`, `maskable-512.png`, `site.webmanifest`
- **Componente React en producción:** `frontend/src/components/TurnosMedLogo.tsx` (`<TurnosMedLogo />` y `<TurnosMedMark />`, con cambio automático al corte de tamaño pequeño para `size <= 28`).

---

## 2. Área de resguardo (*Clear Space*)
Mantener un margen libre mínimo de **`1 × u`** alrededor de los cuatro lados del logotipo, donde **`u`** equivale al **grosor de un brazo de la cruz médica** (`30` unidades en el lienzo base de `256`). Ningún texto, botón, borde ni insignia debe invadir esta zona.

---

## 3. Tamaños mínimos

| Versión | Pantalla (digital) | Impresión |
| :--- | :--- | :--- |
| **Horizontal** | `112 px` de ancho mínimo | `28 mm` de ancho mínimo |
| **Apilada** | `72 px` de ancho mínimo | `20 mm` de ancho mínimo |
| **Símbolo** | `16 px` *(usar corte pequeño / `favicon.svg`)* | `6 mm` |

---

## 4. Paleta de color oficial

| Token | Nombre | HEX | RGB | CMYK aprox. | Uso principal |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `clinical-navy` | **Clinical Navy** | `#0F172A` | `15, 23, 42` | `85, 70, 45, 75` | Escudo y "Turnos" en modo claro; barra superior y fondo de app-icon |
| `clinical-teal` | **Clinical Teal** | `#0F766E` | `15, 118, 110` | `88, 28, 52, 16` | Cruz médica y "Med" en modo claro; acentos interactivos |
| `teal-300 / 400` | **Teal Nocturno** | `#2DD4BF` | `45, 212, 191` | *(uso digital)* | Cruz médica y "Med" sobre fondo oscuro / modo nocturno |
| `clinical-surface` | **Clinical Surface** | `#F8FAFC` | `248, 250, 252` | `2, 1, 0, 0` | Superficie principal en modo claro |
| — | **Blanco puro** | `#FFFFFF` | `255, 255, 255` | `0, 0, 0, 0` | Escudo y "Turnos" sobre Clinical Navy o modo oscuro |

**Combinaciones aprobadas:**
- Full color claro (`#0F172A` + `#0F766E`) sobre `#FFFFFF` o `#F8FAFC`.
- Full color oscuro (`#FFFFFF` + `#2DD4BF`) sobre `#0F172A` o `#020617`.
- Monocromo negro (`#000000`) sobre fondos claros (impresión térmica/láser y sellos).
- Monocromo blanco (`#FFFFFF`) sobre fondos sólidos oscuros o de marca (`#0F766E` / `#0F172A`).

---

## 5. Tipografía
- **Familia institucional:** `Inter` (`700 Bold` para `"Turnos"`, `600 SemiBold` para `"Med"`, tracking óptico `-0.025em`).
- **Fallback web:** `system-ui, -apple-system, "Segoe UI", Helvetica, Arial, sans-serif`.
- **Licencia:** `Inter` se distribuye bajo **SIL Open Font License 1.1** (uso comercial y de marca permitido).
- **Nota de producción impresa:** Los archivos de símbolo (`turnosmed-symbol-*.svg`) están 100 % construidos como trazados geométricos puros sin `<text>`. Para artes impresas de los lockups con tipografía (`turnosmed-horizontal-*.svg`, `turnosmed-stacked-*.svg`), convertir el texto a curvas (*Create Outlines / Object to Path*) antes de enviar a imprenta.

---

## 6. Usos incorrectos (*Don'ts*)
- No estirar, comprimir ni rotar el escudo o la cruz.
- No alterar la posición ni la proporción entre el escudo y la cruz (la cruz siempre va alineada al ras superior y derecho de la ventana 12-a-3).
- No aplicar sombras difusas, degradados, brillos ni contornos adicionales.
- No recolorar fuera de la paleta oficial ni usar el escudo `#0F172A` sobre fondos oscuros.
- No recrear el logotipo escribiendo `"TM"` en texto plano en lugar de usar `<TurnosMedLogo />` / `<TurnosMedMark />`.

---

## 7. Notas de entrega y registro
- **Archivos maestros:** [`docs/brand/svg/`](./svg/) y [`docs/brand/png/`](./png/).
- **Integración activa en el producto:** `frontend/public/` (favicons/PWA), `frontend/index.html`, `frontend/src/components/TurnosMedLogo.tsx`, `AppShell.tsx`, `AuthPage.tsx`, `PublicBookingPage.tsx` (header y comprobante), `WhatsAppSimulatorPage.tsx` (header y perfil de asistente), `MedicalHceView.tsx`, `backend/app/core/branding.py` (`/favicon.svg`, `/brand/logo.svg`, Swagger UI y ReDoc) y `README.md`.
- **Aviso legal:** Esta entrega no constituye una búsqueda de antecedentes registrales; antes de registrar la marca comercialmente, se recomienda realizar una búsqueda profesional en bases de marcas (INPI / búsqueda inversa).
