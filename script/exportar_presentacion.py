"""Exporta la presentación final a PDF y comprueba que cada diapositiva se ve bien.

Desde la raíz del repositorio:
    python script/exportar_presentacion.py [--capturas <carpeta>] [--sin-pdf]

Abre `docs/Presentación/presentacion.html` en Chromium sin ventana y:

- guarda una captura PNG de cada diapositiva en `output/presentacion/` (o en la
  carpeta de `--capturas`) para revisarlas a ojo;
- escribe `docs/Presentación/presentacion.pdf`, una diapositiva por página de
  1920 × 1080 px y con las fuentes incrustadas;
- avisa si una fuente o una imagen no carga, si un texto se sale de su caja o del
  lienzo, o si una diapositiva pasa de 45 palabras (no cuentan el pie ni lo que
  lleva `data-sin-contar`, que son datos de ejemplo de las ilustraciones).

Termina con código 1 si encuentra algún problema. Necesita Playwright, que no está
entre las dependencias del proyecto porque solo sirve para esto:
    pip install playwright
    playwright install chromium
"""

import argparse
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DECK_DIR = PROJECT_ROOT / "docs" / "Presentación"
HTML_PATH = DECK_DIR / "presentacion.html"
PDF_PATH = DECK_DIR / "presentacion.pdf"
DEFAULT_CAPTURES_DIR = PROJECT_ROOT / "output" / "presentacion"

WIDTH, HEIGHT = 1920, 1080
MAX_WORDS = 45
FONTS = (
    '800 40px "Plus Jakarta Sans"',
    '700 40px "Plus Jakarta Sans"',
    '400 20px "Inter"',
    '600 20px "Inter"',
    '500 20px "JetBrains Mono"',
)

# Se ejecuta en la página con la diapositiva visible y devuelve sus problemas.
CHECK_SLIDE_JS = """
(maxWords) => {
  const slide = document.querySelector(".slide.activa");
  const problems = [];
  const box = slide.getBoundingClientRect();
  const describe = (el) => {
    const text = (el.innerText || el.textContent || "").trim().replace(/\\s+/g, " ");
    const cls = el.className.baseVal ?? el.className;
    return `<${el.tagName.toLowerCase()} class="${cls}">`
      + (text ? ` «${text.slice(0, 50)}»` : "");
  };
  const hasOwnText = (el) => Array.from(el.childNodes).some(
    (n) => n.nodeType === Node.TEXT_NODE && n.textContent.trim() !== ""
  );
  const footer = slide.querySelector(".pie");
  const footerTop = footer ? footer.getBoundingClientRect().top : box.bottom;

  for (const el of slide.querySelectorAll("*")) {
    if (el.closest("svg") && el.tagName.toLowerCase() !== "svg") continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    const style = getComputedStyle(el);
    if (el.scrollWidth > el.clientWidth + 2 && style.overflowX !== "visible"
        || el.scrollHeight > el.clientHeight + 2 && style.overflowY !== "visible") {
      problems.push(`contenido recortado: ${describe(el)}`);
    }
    if (!hasOwnText(el)) continue;
    if (r.left < box.left - 1 || r.right > box.right + 1
        || r.top < box.top - 1 || r.bottom > box.bottom + 1) {
      problems.push(`texto fuera del lienzo: ${describe(el)}`);
    }
    if (!el.closest(".pie") && r.bottom > footerTop - 6) {
      problems.push(`texto encima del pie: ${describe(el)}`);
    }
    let parent = el.parentElement;
    while (parent && parent !== slide) {
      const pStyle = getComputedStyle(parent);
      if (pStyle.overflow !== "visible" || parent.classList.contains("tarjeta")) {
        const p = parent.getBoundingClientRect();
        if (r.right > p.right + 1 || r.bottom > p.bottom + 1
            || r.left < p.left - 1 || r.top < p.top - 1) {
          problems.push(`texto fuera de su caja: ${describe(el)}`);
        }
        break;
      }
      parent = parent.parentElement;
    }
  }

  for (const img of slide.querySelectorAll("img")) {
    if (!img.complete || img.naturalWidth === 0) {
      problems.push(`imagen sin cargar: ${img.getAttribute("src")}`);
    }
  }

  // Cada nodo de texto por separado, para no pegar palabras de elementos vecinos.
  const texts = [];
  const walker = document.createTreeWalker(slide, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (node.parentElement.closest(".pie, [data-sin-contar], svg, [hidden]")) continue;
    texts.push(node.textContent);
  }
  const words = texts.join(" ").split(/\\s+/)
    .filter((w) => /[\\p{L}\\p{N}]/u.test(w));
  if (words.length > maxWords) {
    problems.push(`${words.length} palabras (máximo ${maxWords})`);
  }
  return { title: slide.dataset.titulo || "", words: words.length, problems };
}
"""


def check_fonts(page: Page) -> list[str]:
    """Devuelve las fuentes que el navegador no ha podido cargar."""
    page.evaluate("document.fonts.ready.then(() => true)")
    return [
        font for font in FONTS if not page.evaluate(f"document.fonts.check('{font}')")
    ]


def export(captures_dir: Path, write_pdf: bool) -> int:
    """Captura y revisa cada diapositiva, escribe el PDF y devuelve los problemas."""
    captures_dir.mkdir(parents=True, exist_ok=True)
    problems = 0
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.goto(HTML_PATH.as_uri())
        page.add_style_tag(content=".slide.activa { animation: none !important; }")

        missing_fonts = check_fonts(page)
        for font in missing_fonts:
            print(f"FUENTE SIN CARGAR: {font}")
        problems += len(missing_fonts)

        total = page.evaluate("window.presentacion.total")
        for index in range(total):
            page.evaluate(f"window.presentacion.mostrar({index})")
            page.wait_for_timeout(60)
            result = page.evaluate(CHECK_SLIDE_JS, MAX_WORDS)
            page.screenshot(path=captures_dir / f"diapositiva-{index + 1:02d}.png")
            status = "ok" if not result["problems"] else "REVISAR"
            words = f"{result['words']:3d} palabras"
            print(f"{index + 1:2d}. {result['title']:<36} {words}  {status}")
            for problem in dict.fromkeys(result["problems"]):
                print(f"      - {problem}")
            problems += len(result["problems"])

        if write_pdf:
            page.emulate_media(media="print")
            page.pdf(
                path=PDF_PATH,
                width=f"{WIDTH}px",
                height=f"{HEIGHT}px",
                print_background=True,
                prefer_css_page_size=True,
            )
            print(f"PDF: {PDF_PATH.relative_to(PROJECT_ROOT)} ({total} páginas)")
        browser.close()
    print(f"Capturas: {captures_dir}")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--capturas", type=Path, default=DEFAULT_CAPTURES_DIR)
    parser.add_argument("--sin-pdf", action="store_true", help="no escribe el PDF")
    args = parser.parse_args()
    problems = export(args.capturas, write_pdf=not args.sin_pdf)
    if problems:
        print(f"{problems} problemas: revisa las diapositivas marcadas.")
        sys.exit(1)
    print("Sin problemas.")


if __name__ == "__main__":
    main()
