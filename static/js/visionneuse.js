// Visionneuse des albums photo : agrandit l'image cliquée, flèches et touches du clavier pour passer à la suivante.
// Sans JavaScript, le lien ouvre simplement la photo en grand.
(function () {
  "use strict";
  var albums = document.querySelectorAll(".galerie");
  if (!albums.length) return;

  var boite = document.createElement("div");
  boite.className = "visionneuse";
  boite.hidden = true;
  boite.setAttribute("role", "dialog");
  boite.setAttribute("aria-modal", "true");
  boite.setAttribute("aria-label", "Photo agrandie");
  boite.innerHTML = '<figure><img alt=""><figcaption></figcaption></figure>' +
    '<button type="button" class="visionneuse__fermer" aria-label="Fermer">×</button>' +
    '<button type="button" class="visionneuse__prec" aria-label="Photo précédente">‹</button>' +
    '<button type="button" class="visionneuse__suiv" aria-label="Photo suivante">›</button>';
  document.body.appendChild(boite);
  var img = boite.querySelector("img");
  var legende = boite.querySelector("figcaption");
  var liens = [], index = 0, origine = null;

  function afficher(i) {
    index = (i + liens.length) % liens.length;
    var lien = liens[index];
    var vignette = lien.querySelector("img");
    img.src = lien.href;
    img.alt = vignette ? vignette.alt : "";
    legende.textContent = img.alt + "  (" + (index + 1) + " / " + liens.length + ")";
  }
  function ouvrir(groupe, i) {
    liens = groupe;
    origine = document.activeElement;
    afficher(i);
    boite.hidden = false;
    document.body.style.overflow = "hidden";
    boite.querySelector(".visionneuse__fermer").focus();
  }
  function fermer() {
    boite.hidden = true;
    document.body.style.overflow = "";
    img.removeAttribute("src");
    if (origine) origine.focus();
  }

  albums.forEach(function (album) {
    var groupe = Array.prototype.slice.call(album.querySelectorAll("a"));
    groupe.forEach(function (lien, i) {
      lien.addEventListener("click", function (e) { e.preventDefault(); ouvrir(groupe, i); });
    });
  });
  boite.querySelector(".visionneuse__fermer").addEventListener("click", fermer);
  boite.querySelector(".visionneuse__prec").addEventListener("click", function () { afficher(index - 1); });
  boite.querySelector(".visionneuse__suiv").addEventListener("click", function () { afficher(index + 1); });
  boite.addEventListener("click", function (e) { if (e.target === boite) fermer(); });
  document.addEventListener("keydown", function (e) {
    if (boite.hidden) return;
    if (e.key === "Escape") fermer();
    else if (e.key === "ArrowLeft") afficher(index - 1);
    else if (e.key === "ArrowRight") afficher(index + 1);
  });
})();
