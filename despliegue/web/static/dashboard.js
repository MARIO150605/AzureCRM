document.addEventListener("DOMContentLoaded", () => {
  const listado = document.getElementById("listado-quejas");
  if (listado) {
    listado.addEventListener("click", (e) => {
      const btn = e.target.closest(".btn-ficha");
      if (!btn) return;
      const idFila = btn.getAttribute("aria-controls");
      const fila = idFila ? document.getElementById(idFila) : null;
      if (!fila) return;

      const abriendo = fila.hidden;
      fila.hidden = !abriendo;
      btn.setAttribute("aria-expanded", String(abriendo));
      btn.textContent = abriendo ? "Ocultar ficha" : "Ver ficha";

      if (abriendo) {
        fila.querySelectorAll("img[data-src]").forEach((img) => {
          img.src = img.dataset.src;
          img.removeAttribute("data-src");
        });
      }
    });
  }

  const datosEl = document.getElementById("dashboard-data");
  if (!datosEl || typeof Chart === "undefined") return;

  let stats = {};
  try {
    stats = JSON.parse(datosEl.textContent || "{}");
  } catch (_) {
    return;
  }

  const coloresSent = {
    negativo: "#cf222e",
    positivo: "#2da44e",
    neutro: "#6e7781",
    sin_dato: "#afb8c1"
  };

  function barraSimple(canvasId, mapa, etiqueta, color) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return;
    new Chart(ctx, {
      type: "bar",
      data: {
        labels: Object.keys(mapa || {}),
        datasets: [{
          label: etiqueta,
          data: Object.values(mapa || {}),
          backgroundColor: color || "#0969da"
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } }
      }
    });
  }

  barraSimple("chartTipo", stats.por_tipo, "Quejas", "#0969da");
  barraSimple("chartFormato", stats.por_formato, "Quejas", "#bf8700");

  // Por sentimiento: rojo negativo, verde positivo, gris neutro
  const sentLabels = Object.keys(stats.por_sentimiento || {});
  const sentValores = Object.values(stats.por_sentimiento || {});
  const sentColores = sentLabels.map(
    label => coloresSent[String(label).toLowerCase()] || "#0969da"
  );

  const ctxSent = document.getElementById("chartSentimiento");
  if (ctxSent) {
    new Chart(ctxSent, {
      type: "bar",
      data: {
        labels: sentLabels,
        datasets: [{
          label: "Quejas",
          data: sentValores,
          backgroundColor: sentColores
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } }
      }
    });
  }

  // Por idioma: diagrama de sectores con un color distinto por idioma
  const idiomasLabels = Object.keys(stats.por_idioma || {});
  const idiomasValores = Object.values(stats.por_idioma || {});
  const paletaIdiomas = [
    "#0969da",
    "#2da44e",
    "#cf222e",
    "#8250df",
    "#bf8700",
    "#0e8a16",
    "#d93f0b",
    "#1f883d",
    "#6e7781",
    "#9a6700"
  ];
  const coloresIdiomas = idiomasLabels.map(
    (_, idx) => paletaIdiomas[idx % paletaIdiomas.length]
  );

  const ctxIdioma = document.getElementById("chartIdioma");
  if (ctxIdioma) {
    new Chart(ctxIdioma, {
      type: "pie",
      data: {
        labels: idiomasLabels,
        datasets: [{
          label: "Quejas",
          data: idiomasValores,
          backgroundColor: coloresIdiomas
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "bottom" }
        }
      }
    });
  }

  // Sentimiento por tipo
  const sentPorTipo = stats.sentimiento_por_tipo || [];
  const tipos = [...new Set(sentPorTipo.map(r => r.tipo))];
  const sentimientos = [...new Set(sentPorTipo.map(r => r.sentimiento))];

  const ctxSentTipo = document.getElementById("chartSentTipo");
  if (ctxSentTipo) {
    new Chart(ctxSentTipo, {
      type: "bar",
      data: {
        labels: tipos,
        datasets: sentimientos.map(s => ({
          label: s,
          data: tipos.map(t => {
            const found = sentPorTipo.find(r => r.tipo === t && r.sentimiento === s);
            return found ? found.cantidad : 0;
          }),
          backgroundColor: coloresSent[String(s).toLowerCase()] || "#0969da"
        }))
      },
      options: {
        responsive: true,
        maintainAspectRatio: false
      }
    });
  }

  // Top 5 frases clave más repetidas
  const top5Frases = (stats.top_frases || []).slice(0, 5);
  const ctxFrases = document.getElementById("chartFrases");
  if (ctxFrases) {
    new Chart(ctxFrases, {
      type: "bar",
      data: {
        labels: top5Frases.map(f => f.frase),
        datasets: [{
          label: "Apariciones",
          data: top5Frases.map(f => f.cantidad),
          backgroundColor: "#8250df"
        }]
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } }
      }
    });
  }
});