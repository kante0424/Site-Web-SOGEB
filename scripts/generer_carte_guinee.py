"""
Génère templates/includes/carte_guinee.html : carte SVG simplifiée de la Guinée,
avec les chefs-lieux de préfecture et des liaisons stylisées du Backbone.

Les pays voisins sont dessinés en fond et les extensions internationales du réseau y sont prolongées
en jaune (or de la charte) jusqu'aux grandes villes frontalières ou capitales.

Les liaisons sont une représentation schématique (villes et axes), pas le tracé réel du réseau :
aucune coordonnée de site technique n'est publiée (cahier des charges, section 6.3).

Contour : Natural Earth 1:10m (domaine public), fichier ne_10m_admin_0_countries.geojson.
Usage : python scripts/generer_carte_guinee.py chemin/vers/ne_10m_admin_0_countries.geojson
"""
import json
import math
import sys
from pathlib import Path

# Chefs-lieux (latitude, longitude). « grande » = nom affiché sur la carte.
VILLES = {
    "Conakry": (9.51, -13.71, True), "Dubréka": (9.79, -13.52, False), "Coyah": (9.70, -13.38, False),
    "Forécariah": (9.43, -13.09, False), "Boffa": (10.18, -14.04, False), "Boké": (10.94, -14.30, True),
    "Fria": (10.37, -13.58, False), "Gaoual": (11.75, -13.20, False), "Koundara": (12.48, -13.30, False),
    "Kindia": (10.06, -12.86, True), "Télimélé": (10.90, -13.04, False), "Mamou": (10.38, -12.09, True),
    "Dalaba": (10.69, -12.25, False), "Pita": (11.06, -12.40, False), "Labé": (11.32, -12.29, True),
    "Lélouma": (11.42, -12.53, False), "Mali": (12.08, -12.30, False), "Tougué": (11.44, -11.66, False),
    "Koubia": (11.58, -11.89, False), "Dabola": (10.75, -11.11, False), "Dinguiraye": (11.30, -10.72, False),
    "Faranah": (10.04, -10.74, True), "Kouroussa": (10.65, -9.88, False), "Kankan": (10.39, -9.31, True),
    "Siguiri": (11.42, -9.17, True), "Mandiana": (10.62, -8.69, False), "Kérouané": (9.27, -9.01, False),
    "Kissidougou": (9.18, -10.10, False), "Guéckédou": (8.56, -10.13, False), "Macenta": (8.54, -9.47, False),
    "Beyla": (8.69, -8.66, False), "Nzérékoré": (7.75, -8.82, True), "Lola": (7.80, -8.53, False),
    "Yomou": (7.57, -9.25, False),
}

# Liaisons schématiques, dans l'ordre d'animation (depuis Conakry vers l'intérieur)
LIENS = [
    ("Conakry", "Dubréka"), ("Conakry", "Coyah"), ("Coyah", "Forécariah"), ("Coyah", "Kindia"),
    ("Dubréka", "Boffa"), ("Dubréka", "Fria"), ("Boffa", "Boké"), ("Kindia", "Mamou"), ("Kindia", "Télimélé"),
    ("Fria", "Télimélé"), ("Boké", "Gaoual"), ("Mamou", "Dalaba"), ("Mamou", "Dabola"), ("Mamou", "Faranah"),
    ("Télimélé", "Pita"), ("Gaoual", "Koundara"), ("Dalaba", "Pita"), ("Pita", "Labé"), ("Dabola", "Dinguiraye"),
    ("Dabola", "Kouroussa"), ("Faranah", "Kissidougou"), ("Labé", "Lélouma"), ("Lélouma", "Gaoual"),
    ("Labé", "Mali"), ("Labé", "Koubia"), ("Koubia", "Tougué"), ("Tougué", "Dinguiraye"),
    ("Kouroussa", "Kankan"), ("Kissidougou", "Guéckédou"), ("Kissidougou", "Kérouané"),
    ("Dinguiraye", "Siguiri"), ("Kankan", "Siguiri"), ("Kankan", "Mandiana"), ("Siguiri", "Mandiana"),
    ("Kankan", "Kérouané"), ("Guéckédou", "Macenta"), ("Kérouané", "Beyla"), ("Macenta", "Nzérékoré"),
    ("Beyla", "Nzérékoré"), ("Nzérékoré", "Lola"), ("Nzérékoré", "Yomou"), ("Macenta", "Yomou"),
]

# Extensions internationales (tracé jaune) : ville guinéenne de départ, puis étapes à l'étranger
# (latitude, longitude, nom affiché ou None). Schéma illustratif : axes et villes, pas le tracé réel.
INTERNATIONAL = [
    ("Koundara", [(13.77, -13.67, "Tambacounda")]),
    ("Gaoual", [(11.86, -15.60, "Bissau")]),
    ("Siguiri", [(12.65, -8.00, "Bamako")]),
    ("Mandiana", [(9.51, -7.56, "Odienné")]),
    ("Lola", [(7.41, -7.55, "Man")]),
    ("Lola", [(7.24, -8.98, None), (6.30, -10.80, "Monrovia")]),
    ("Forécariah", [(8.48, -13.23, "Freetown")]),
]

# Câble sous-marin : de Conakry vers le large (point de contrôle de la courbe, point d'arrivée)
CABLE = ((9.05, -14.70), (8.75, -16.25))

# Pays voisins dessinés en fond, avec la position (latitude, longitude) de leur nom
VOISINS = {
    "SEN": ("Sénégal", 13.45, -12.55), "GMB": (None, 0, 0), "GNB": ("Guinée-Bissau", 12.30, -15.35),
    "MLI": ("Mali", 13.45, -9.40), "CIV": ("Côte d'Ivoire", 7.95, -6.95), "LBR": ("Libéria", 6.75, -9.55),
    "SLE": ("Sierra Leone", 8.75, -12.05),
}

# Cadre affiché (longitudes, latitudes) : la Guinée et l'arrivée des extensions chez les voisins
CADRE = (-16.45, -6.0, 5.85, 14.25)

# Animation « flux de données » : des points lumineux partent de Conakry, suivent le Backbone par le plus court
# chemin jusqu'à la ville frontalière, puis l'extension jaune jusqu'au pays voisin (et le long du câble sous-marin).
VITESSE_FLUX = 105  # unités de carte par seconde
PAQUETS_PAR_ROUTE = 2

LARGEUR = 800
MARGE = 12


def simplifier(points, tolerance):
    """Douglas-Peucker."""
    if len(points) < 3:
        return points
    (x1, y1), (x2, y2) = points[0], points[-1]
    dmax, index = 0, 0
    for i in range(1, len(points) - 1):
        x0, y0 = points[i]
        num = abs((y2 - y1) * x0 - (x2 - x1) * y0 + x2 * y1 - y2 * x1)
        den = math.hypot(y2 - y1, x2 - x1) or 1
        if num / den > dmax:
            dmax, index = num / den, i
    if dmax > tolerance:
        return simplifier(points[: index + 1], tolerance)[:-1] + simplifier(points[index:], tolerance)
    return [points[0], points[-1]]


def anneaux_de(feature):
    geom = feature["geometry"]
    polygones = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    return [p[0] for p in polygones]


def main(chemin):
    data = json.loads(Path(chemin).read_text(encoding="utf-8"))
    pays = next(f for f in data["features"] if f["properties"].get("ADM0_A3") == "GIN")
    anneaux = anneaux_de(pays)

    lons = [x for a in anneaux for x, _ in a]
    lats = [y for a in anneaux for _, y in a]
    lat0 = (min(lats) + max(lats)) / 2
    kx = math.cos(math.radians(lat0))
    echelle = (LARGEUR - 2 * MARGE) / ((max(lons) - min(lons)) * kx)
    hauteur = round((max(lats) - min(lats)) * echelle + 2 * MARGE)

    def proj(lon, lat):
        return (round(MARGE + (lon - min(lons)) * kx * echelle, 1), round(MARGE + (max(lats) - lat) * echelle, 1))

    def tracer(anneaux_pays, tolerance):
        chemins = []
        for anneau in anneaux_pays:
            brut = [proj(x, y) for x, y in anneau]
            milieu = len(brut) // 2  # anneau fermé : simplifier en deux moitiés
            pts = simplifier(brut[: milieu + 1], tolerance)[:-1] + simplifier(brut[milieu:], tolerance)
            if len(pts) < 4:
                continue
            chemins.append("M" + "L".join(f"{x} {y}" for x, y in pts) + "Z")
        return " ".join(chemins)

    chemins = [tracer(anneaux, 1.2)]

    # Cadre visible (en coordonnées de la carte)
    (cx1, cy1), (cx2, cy2) = proj(CADRE[0], CADRE[3]), proj(CADRE[1], CADRE[2])
    vb = f"{cx1} {cy1} {round(cx2 - cx1, 1)} {round(cy2 - cy1, 1)}"

    voisins, voisins_noms = [], []
    for code, (libelle, lat, lon) in VOISINS.items():
        f = next(f for f in data["features"] if f["properties"].get("ADM0_A3") == code)
        # On ne garde que les anneaux qui touchent le cadre, pour alléger le fichier
        utiles = [a for a in anneaux_de(f) if any(CADRE[0] - 1 < x < CADRE[1] + 1 and CADRE[2] - 1 < y < CADRE[3] + 1 for x, y in a)]
        voisins.append(f'    <path d="{tracer(utiles, 2.0)}"/>')
        if libelle:
            x, y = proj(lon, lat)
            voisins_noms.append(f'    <text x="{x}" y="{y}" text-anchor="middle">{libelle}</text>')

    pos = {nom: proj(lon, lat) for nom, (lat, lon, _) in VILLES.items()}
    lignes = []
    for i, (a, b) in enumerate(LIENS):
        (x1, y1), (x2, y2) = pos[a], pos[b]
        lignes.append(f'      <path d="M{x1} {y1}L{x2} {y2}" pathLength="1" style="--i:{i}"/>')
    # Plus court chemin (en longueur) de Conakry à chaque ville du réseau, sur les liaisons schématiques
    voisins_graphe = {v: [] for v in VILLES}
    for a, b in LIENS:
        longueur = math.dist(pos[a], pos[b])
        voisins_graphe[a].append((b, longueur))
        voisins_graphe[b].append((a, longueur))
    distance, precedent, a_voir = {"Conakry": 0.0}, {}, {"Conakry"}
    while a_voir:
        v = min(a_voir, key=distance.get)
        a_voir.remove(v)
        for w, longueur in voisins_graphe[v]:
            if distance[v] + longueur < distance.get(w, math.inf):
                distance[w], precedent[w] = distance[v] + longueur, v
                a_voir.add(w)

    def chemin_depuis_conakry(ville):
        etapes = [ville]
        while etapes[-1] != "Conakry":
            etapes.append(precedent[etapes[-1]])
        return [pos[v] for v in reversed(etapes)]

    routes = []
    for ville, etapes in INTERNATIONAL:
        points_route = chemin_depuis_conakry(ville) + [proj(lon, lat) for lat, lon, _ in etapes]
        routes.append(("M" + "L".join(f"{x} {y}" for x, y in points_route),
                       sum(math.dist(points_route[i], points_route[i + 1]) for i in range(len(points_route) - 1))))
    (x0c, y0c), (qxc, qyc), (fxc, fyc) = pos["Conakry"], proj(CABLE[0][1], CABLE[0][0]), proj(CABLE[1][1], CABLE[1][0])
    routes.append((f"M{x0c} {y0c}Q{qxc} {qyc} {fxc} {fyc}", math.dist((x0c, y0c), (qxc, qyc)) + math.dist((qxc, qyc), (fxc, fyc))))
    flux_routes, flux_paquets = [], []
    for r, (d, longueur) in enumerate(routes):
        duree = round(max(longueur / VITESSE_FLUX, 2.4), 2)
        flux_routes.append(f'      <path id="carte-route-{r}" d="{d}"/>')
        for k in range(PAQUETS_PAR_ROUTE):
            # Départs décalés (valeurs négatives : l'animation tourne déjà au chargement, sans point figé à l'origine)
            debut = -round(duree * k / PAQUETS_PAR_ROUTE + r * 0.37, 2)
            flux_paquets.append(
                f'      <circle r="5"><animateMotion dur="{duree}s" begin="{debut}s" repeatCount="indefinite" '
                f'calcMode="linear"><mpath href="#carte-route-{r}"/></animateMotion></circle>')
    inter, inter_points, inter_noms = [], [], []
    for n, (ville, etapes) in enumerate(INTERNATIONAL):
        x, y = pos[ville]
        coords = [proj(lon, lat) for lat, lon, _ in etapes]
        d = f"M{x} {y}" + "".join(f"L{a} {b}" for a, b in coords)
        inter.append(f'      <path d="{d}" pathLength="1" style="--n:{n}"/>')
        lat, lon, nom = etapes[-1]
        a, b = coords[-1]
        inter_points.append(f'      <circle cx="{a}" cy="{b}" r="6" style="--n:{n}"><title>{nom}</title></circle>')
        dessous = b < y  # nom au-dessus si la liaison monte, en dessous si elle descend
        inter_noms.append(f'      <text x="{a}" y="{round(b - 13 if dessous else b + 26, 1)}" text-anchor="middle">{nom}</text>')
    (x0, y0), (qx, qy), (fx, fy) = pos["Conakry"], proj(CABLE[0][1], CABLE[0][0]), proj(CABLE[1][1], CABLE[1][0])
    cable = f'      <path class="cable" d="M{x0} {y0}Q{qx} {qy} {fx} {fy}" pathLength="1" style="--n:{len(INTERNATIONAL)}"/>'
    cable_nom = f'      <text class="cable" x="{fx + 8}" y="{fy - 14}" text-anchor="start">Câble sous-marin</text>'
    ocean = proj(-15.55, 7.55)

    points, noms = [], []
    for nom, (lat, lon, grande) in VILLES.items():
        x, y = pos[nom]
        classe = ' class="majeure"' if grande else ""
        if nom == "Conakry":
            classe = ' class="hub"'
        points.append(f'      <circle cx="{x}" cy="{y}" r="{9 if nom == "Conakry" else 6.5 if grande else 4.5}"{classe} style="--k:{len(points)}"><title>{nom}</title></circle>')
        if grande:
            dx = -10 if nom in ("Siguiri", "Kankan", "Nzérékoré") else 10
            ancre = "end" if dx < 0 else "start"
            noms.append(f'      <text x="{x + dx}" y="{y + 5}" text-anchor="{ancre}">{nom}</text>')

    svg = f"""{{# Fichier généré par scripts/generer_carte_guinee.py : ne pas modifier à la main. #}}
<svg class="carte-guinee" viewBox="{vb}" role="img" aria-labelledby="carte-titre carte-desc" focusable="false">
  <title id="carte-titre">Carte du Backbone national de Guinée et de ses extensions internationales</title>
  <desc id="carte-desc">Représentation simplifiée du réseau de fibre optique reliant Conakry et les principales villes du pays, prolongé en jaune vers le Sénégal, la Guinée-Bissau, le Mali, la Côte d'Ivoire, le Libéria, la Sierra Leone et le câble sous-marin.</desc>
  <defs><clipPath id="carte-cadre"><rect x="{cx1}" y="{cy1}" width="{round(cx2 - cx1, 1)}" height="{round(cy2 - cy1, 1)}"/></clipPath></defs>
  <g class="carte-guinee__voisins" clip-path="url(#carte-cadre)">
{chr(10).join(voisins)}
  </g>
  <g class="carte-guinee__voisins-noms" aria-hidden="true">
{chr(10).join(voisins_noms)}
    <text class="ocean" x="{ocean[0]}" y="{ocean[1]}" text-anchor="middle">Océan Atlantique</text>
  </g>
  <path class="carte-guinee__pays" d="{' '.join(chemins)}"/>
  <g class="carte-guinee__international">
{cable}
{chr(10).join(inter)}
  </g>
  <g class="carte-guinee__international-points" aria-hidden="true">
{chr(10).join(inter_points)}
  </g>
  <g class="carte-guinee__international-noms" aria-hidden="true">
{cable_nom}
{chr(10).join(inter_noms)}
  </g>
  <g class="carte-guinee__liens">
{chr(10).join(lignes)}
  </g>
  <g class="carte-guinee__flux" aria-hidden="true">
    <defs>
{chr(10).join(flux_routes)}
    </defs>
{chr(10).join(flux_paquets)}
  </g>
  <g class="carte-guinee__villes">
{chr(10).join(points)}
  </g>
  <g class="carte-guinee__noms" aria-hidden="true">
{chr(10).join(noms)}
  </g>
</svg>
"""
    sortie = Path(__file__).resolve().parent.parent / "templates" / "includes" / "carte_guinee.html"
    sortie.write_text(svg, encoding="utf-8")
    print(f"Carte écrite : {sortie} ({len(svg) // 1024} Ko, {len(VILLES)} villes, {len(LIENS)} liaisons)")


if __name__ == "__main__":
    main(sys.argv[1])
