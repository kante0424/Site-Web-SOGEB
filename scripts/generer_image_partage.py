"""
Génère static/img/partage-sogeb.jpg (1200 x 630) : image affichée quand un lien du site est partagé
(WhatsApp, Facebook, LinkedIn…) et que la page n'a pas de photo propre.
Fond vert de la charte, logo officiel, sigle et activité. Polices du site (Barlow Condensed, Montserrat).
Usage : python scripts/generer_image_partage.py "chemin/vers/logo fond transparent.png"
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parent.parent
VERT_FONCE, VERT, OR = (6, 71, 42), (13, 149, 65), (246, 189, 55)


def main(chemin_logo):
    image = Image.new("RGB", (1200, 630), VERT_FONCE)
    dessin = ImageDraw.Draw(image)
    # Bandeau aux couleurs du drapeau, comme en haut du site
    for i, couleur in enumerate([(206, 17, 38), OR, VERT]):
        dessin.rectangle([i * 400, 0, (i + 1) * 400, 10], fill=couleur)
    logo = Image.open(chemin_logo).convert("RGBA")
    logo.thumbnail((300, 300), Image.LANCZOS)
    image.paste(logo, (110, (630 - logo.height) // 2 + 5), logo)
    titres = ImageFont.truetype(str(RACINE / "static/fonts/barlow-condensed-latin-800-normal.woff2"), 150)
    texte = ImageFont.truetype(str(RACINE / "static/fonts/montserrat-latin-600-normal.woff2"), 30)
    petit = ImageFont.truetype(str(RACINE / "static/fonts/montserrat-latin-700-normal.woff2"), 24)
    x = 470
    dessin.text((x, 150), "SOGEB", font=titres, fill="white")
    dessin.text((x, 330), "Backbone national à fibre optique", font=texte, fill=(207, 230, 216))
    dessin.text((x, 375), "et data center Tier III", font=texte, fill=(207, 230, 216))
    dessin.rectangle([x, 450, x + 60, 455], fill=OR)
    dessin.text((x, 475), "RÉPUBLIQUE DE GUINÉE · WWW.SOGEB.NET.GN", font=petit, fill=OR)
    sortie = RACINE / "static/img/partage-sogeb.jpg"
    image.save(sortie, quality=86, optimize=True, progressive=True)
    print(sortie, sortie.stat().st_size // 1024, "Ko")


if __name__ == "__main__":
    main(sys.argv[1])
