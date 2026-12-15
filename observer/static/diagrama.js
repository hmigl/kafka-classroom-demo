// Diagrama espaço-tempo em SVG puro. A matemática de posições fica em layout.js.
const Diagrama = (() => {
  const NS = "http://www.w3.org/2000/svg";
  const MARGEM_ESQ = 130, MARGEM_DIR = 50, ALTURA_LINHA = 120, TOPO = 30, RAIO = 7, PASSO_LAMPORT = 70;

  const eventos = [];
  let svg, caixa, ctl;
  const estado = { segundos: 30, fimFixo: null, lamport: false, agendado: false };

  const el = (nome, attrs = {}, texto) => {
    const n = document.createElementNS(NS, nome);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (texto !== undefined) n.textContent = texto;
    return n;
  };
  const vet = v => "[" + v.join(",") + "]";

  function desenhar() {
    estado.agendado = false;
    const agora = Date.now();
    const j = Layout.janela({ agora, segundos: estado.segundos, fimFixo: estado.fimFixo });
    const largura = Math.max(caixa.clientWidth, 500);
    const areaUtil = largura - MARGEM_ESQ - MARGEM_DIR;
    const nos = Layout.posicionar(eventos, estado.lamport
      ? { modo: "lamport", margem: MARGEM_ESQ, passo: PASSO_LAMPORT }
      : { modo: "fisico", janela: j, largura: areaUtil, margem: MARGEM_ESQ });

    const maxX = nos.reduce((m, n) => Math.max(m, n.x), 0);
    const larguraSvg = estado.lamport ? Math.max(largura, maxX + MARGEM_DIR) : largura;
    const altura = TOPO + Layout.PROCESSOS.length * ALTURA_LINHA + 30;
    svg.setAttribute("width", larguraSvg);
    svg.setAttribute("height", altura);
    svg.replaceChildren();

    const defs = el("defs");
    const marcador = el("marker", { id: "ponta", viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" });
    marcador.appendChild(el("path", { d: "M0,0 L10,5 L0,10 z", fill: "var(--envio)" }));
    defs.appendChild(marcador);
    svg.appendChild(defs);

    const y = linha => TOPO + linha * ALTURA_LINHA + ALTURA_LINHA / 2;

    Layout.PROCESSOS.forEach((nome, i) => {
      svg.appendChild(el("line", { x1: MARGEM_ESQ - 10, x2: larguraSvg - MARGEM_DIR + 20, y1: y(i), y2: y(i), stroke: "currentColor", "stroke-opacity": .3 }));
      svg.appendChild(el("text", { x: 8, y: y(i) + 4, "font-weight": 600, fill: "currentColor" }, nome));
    });

    desenharEixo(j, larguraSvg, altura, nos);

    for (const s of Layout.setas(nos)) {
      svg.appendChild(el("line", {
        x1: s.de.x, y1: y(s.de.linha), x2: s.para.x, y2: y(s.para.linha),
        stroke: "var(--envio)", "stroke-opacity": .55, "stroke-width": 1.5, "marker-end": "url(#ponta)",
      }));
    }

    // Rótulos: 4 níveis verticais por processo; cada um escolhe o primeiro nível livre (sem colidir).
    const NIVEIS = [-14, 26, -30, 42];
    const ultimoFim = Layout.PROCESSOS.map(() => NIVEIS.map(() => -Infinity));
    const porX = [...nos].sort((a, b) => a.x - b.x);
    for (const n of porX) {
      const e = n.evento;
      const texto = `L=${e.lamport_depois} ${vet(e.vetor_depois)}`;
      const meia = texto.length * 3.4;
      const livres = ultimoFim[n.linha];
      let nivel = livres.findIndex(fim => fim < n.x - meia - 4);
      if (nivel < 0) nivel = livres.indexOf(Math.min(...livres));
      livres[nivel] = n.x + meia;
      n.nivel = NIVEIS[nivel];
      n.texto = texto;
    }
    for (const n of nos) {
      const e = n.evento;
      const g = el("g", { "data-evento": e.evento_id });
      g.appendChild(el("title", {}, `${e.evento_id} · ${e.tipo}\n${e.descricao}\nL ${e.lamport_antes}→${e.lamport_depois}\nV ${vet(e.vetor_antes)}→${vet(e.vetor_depois)}`));
      g.appendChild(el("circle", { cx: n.x, cy: y(n.linha), r: RAIO, fill: `var(--${e.tipo})`, stroke: "Canvas", "stroke-width": 1.5 }));
      g.appendChild(el("text", {
        x: n.x, y: y(n.linha) + n.nivel, "text-anchor": "middle", "font-size": 11,
        "font-family": "ui-monospace, monospace", fill: "currentColor",
      }, n.texto));
      svg.appendChild(g);
    }
    atualizarControles(j);
  }

  function desenharEixo(j, larguraSvg, altura, nos) {
    const base = altura - 12;
    if (estado.lamport) {
      const vistos = new Set();
      for (const n of nos) {
        const L = n.evento.lamport_depois;
        if (vistos.has(L)) continue;
        vistos.add(L);
        svg.appendChild(el("text", { x: n.x, y: base, "text-anchor": "middle", "font-size": 10, fill: "currentColor", "fill-opacity": .6 }, `L=${L}`));
      }
      return;
    }
    const area = larguraSvg - MARGEM_ESQ - MARGEM_DIR;
    const passo = estado.segundos <= 30 ? 5 : estado.segundos <= 120 ? 15 : 60;
    const primeiro = Math.ceil(j.ini / (passo * 1000)) * passo * 1000;
    for (let t = primeiro; t <= j.fim; t += passo * 1000) {
      const x = MARGEM_ESQ + ((t - j.ini) / (j.fim - j.ini)) * area;
      svg.appendChild(el("line", { x1: x, x2: x, y1: TOPO, y2: base - 12, stroke: "currentColor", "stroke-opacity": .08 }));
      svg.appendChild(el("text", { x, y: base, "text-anchor": "middle", "font-size": 10, fill: "currentColor", "fill-opacity": .6 },
        new Date(t).toLocaleTimeString("pt-BR")));
    }
  }

  function atualizarControles(j) {
    const pausado = estado.fimFixo !== null;
    ctl.pausa.textContent = pausado ? "seguir ao vivo" : "pausar";
    ctl.rolagem.disabled = !pausado || estado.lamport;
    ctl.janela.disabled = estado.lamport;
    ctl.estado.textContent = estado.lamport ? "ordenado por Lamport (sem janela de tempo)"
      : `${new Date(j.ini).toLocaleTimeString("pt-BR")} – ${new Date(j.fim).toLocaleTimeString("pt-BR")}` + (pausado ? " · pausado" : " · ao vivo");
  }

  function agendar() {
    if (estado.agendado) return;
    estado.agendado = true;
    requestAnimationFrame(desenhar);
  }

  function init(elementos) {
    ({ svg, caixa } = elementos);
    ctl = elementos;
    ctl.pausa.onclick = () => {
      estado.fimFixo = estado.fimFixo === null ? Date.now() : null;
      if (estado.fimFixo !== null) ctl.rolagem.value = 1000;
      agendar();
    };
    ctl.janela.onchange = () => { estado.segundos = Number(ctl.janela.value); agendar(); };
    ctl.ordem.onchange = () => { estado.lamport = ctl.ordem.checked; agendar(); };
    // Rolagem para trás: só com o acompanhamento pausado. 0 = primeiro evento, 1000 = o instante da pausa.
    ctl.rolagem.oninput = () => {
      if (!eventos.length) return;
      const primeiro = Date.parse(eventos[0].ts_fisico);
      const topo = Date.now();
      estado.fimFixo = primeiro + (topo - primeiro) * (Number(ctl.rolagem.value) / 1000);
      agendar();
    };
    window.addEventListener("resize", agendar);
    setInterval(() => { if (estado.fimFixo === null && !estado.lamport) agendar(); }, 500);
    agendar();
  }

  function adicionar(e) {
    eventos.push(e);
    eventos.sort((a, b) => Date.parse(a.ts_fisico) - Date.parse(b.ts_fisico));
    agendar();
  }

  function zerar() {
    eventos.length = 0;
    agendar();
  }

  return { init, adicionar, zerar, _eventos: eventos };
})();
