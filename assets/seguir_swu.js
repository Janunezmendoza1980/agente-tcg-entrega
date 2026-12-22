// Una sola selección. Al redibujar Streamlit puede cambiar la altura del chat.
export default function ({parentElement, data}) {
    const ancla = parentElement.querySelector('.fin-swu');
    if (!ancla || ancla.turno === data.turno) return;
    ancla.turno = data.turno;
    const doc = ancla.ownerDocument;
    // Navegar desde el componente (incluidos los Shadow DOM) hasta el área
    // desplazable de la conversación, sin depender de un selector de Streamlit.
    let panel = ancla;
    let contenido;
    while (panel && !/^(auto|scroll)$/.test(getComputedStyle(panel).overflowY)) {
        contenido = panel;
        panel = panel.parentElement || panel.getRootNode().host;
    }
    const eventos = new AbortController();
    const llevarAlFinal = () => {
        if (!ancla.isConnected || eventos.signal.aborted) return;
        if (panel) panel.scrollTo({top: panel.scrollHeight, behavior: 'instant'});
        else ancla.scrollIntoView({block: 'end', behavior: 'instant'});
    };
    const cambios = new ResizeObserver(llevarAlFinal);
    const terminar = () => {
        cambios.disconnect();
        eventos.abort();
    };
    // Respetar en todo momento el desplazamiento manual del lector.
    for (const nombre of ['wheel', 'touchstart', 'pointerdown', 'keydown']) {
        doc.addEventListener(nombre, terminar, {passive: true, signal: eventos.signal});
    }
    if (contenido) cambios.observe(contenido);
    requestAnimationFrame(llevarAlFinal);
    setTimeout(terminar, 900);
}
