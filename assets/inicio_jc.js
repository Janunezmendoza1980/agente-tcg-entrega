// Al abandonar un hilo largo, el autodesplazamiento puede ocultar el saludo.
export default function ({parentElement, data}) {
    const ancla = parentElement.querySelector('span');
    if (!ancla || ancla.hilo === data.hilo) return;
    ancla.hilo = data.hilo;
    let panel = ancla.ownerDocument.querySelector('[data-testid="stAppScrollToBottomContainer"]') || ancla;
    while (panel && !/^(auto|scroll)$/.test(getComputedStyle(panel).overflowY)) {
        panel = panel.parentElement || panel.getRootNode().host;
    }
    if (!panel) return;
    const eventos = new AbortController();
    const parar = () => eventos.abort();
    for (const tipo of ['wheel','touchstart','keydown','pointerdown']) {
        panel.addEventListener(tipo, parar, {signal:eventos.signal, passive:true});
    }
    for (const ms of [0, 100, 300]) setTimeout(() => {
        if (ancla.isConnected && !eventos.signal.aborted) panel.scrollTop = 0;
        if (ms === 300) parar();
    }, ms);
}
