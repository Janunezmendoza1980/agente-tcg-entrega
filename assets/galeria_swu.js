export default function ({parentElement, data, setTriggerValue}) {
    const grid = parentElement.querySelector('.coleccion');
    const firma = JSON.stringify(data);
    if (grid.firma === firma) return;
    grid.firma = firma;
    grid.replaceChildren();
    const en = data.idioma === 'en';
    grid.classList.toggle('enlaces', !!data.enlaces);
    grid.classList.toggle('individual', data.cartas.length === 1);
    grid.classList.toggle('pareja', data.cartas.length === 2);
    const crear = (padre, tag, clase, texto) => {
        const nodo = document.createElement(tag);
        nodo.className = clase;
        if (texto) nodo.textContent = texto;
        padre.appendChild(nodo);
        return nodo;
    };
    const boton = (padre, clase, texto, accion) => {
        const b = crear(padre, 'button', clase, texto);
        b.type = 'button';
        b.onclick = accion;
        return b;
    };
    // Únicamente rutas del inventario. Se mantienen los prefijos / y // tal como los da el CDN.
    const valida = url => typeof url === 'string' && url.length <= 512 &&
        (/^https:\/\/cdn\.starwarsunlimited\.com\/\/?[A-Za-z0-9_-]+\.png$/.test(url) ||
         /^https:\/\/cdn\.svc\.asmodee\.net\/production-payload-swu\/card_medias\/(?:[a-zA-Z0-9_'-]|%20)+\.png$/.test(url));
    for (const carta of data.cartas) {
        const item = crear(grid, 'article', 'carta');
        const imagenes = carta.imagenes || {};
        const caras = ['anverso', 'reverso'].filter(c => ['es','en'].some(l => valida(imagenes[c]?.[l])));
        let indice = 0;
        const titulo = [carta.nombre, carta.subtitulo].filter(Boolean).join(' — ') + ' · ' + carta.codigo;
        const marco = boton(item, data.enlaces ? 'referencia' : 'marco', data.enlaces ? titulo : '', () => {
            if (data.enlaces) {
                dialogo.showModal();
                mostrar();
                return;
            }
            ampliada.src = mini.currentSrc || mini.src;
            ampliada.alt = mini.alt;
            dialogo.showModal();
        });
        marco.setAttribute('aria-label', (en ? 'Zoom ' : 'Ampliar ') + carta.etiqueta);
        marco.disabled = true;
        const contenido = data.enlaces ? document.createDocumentFragment() : marco;
        const estado = crear(contenido, 'span', 'estado', (en ? 'Loading…' : 'Cargando…'));
        crear(contenido, 'span', 'zoom', (en ? 'Zoom' : 'Ampliar'));
        const pie = crear(data.enlaces ? contenido : item, 'div', 'pie');
        crear(pie, 'span', 'codigo', carta.codigo);
        const idioma = crear(pie, 'span', 'idioma');
        if (!data.enlaces && (data.cartas.length > 1 || data.elegir)) {
            crear(item, 'div', 'nombre', carta.nombre);
            if (carta.subtitulo) crear(item, 'div', 'sub', carta.subtitulo);
            crear(item, 'div', 'datos', [carta.tipo, carta.coste != null ? (en ? 'Cost ' : 'Coste ') + carta.coste : ''].filter(Boolean).join(' · '));
        }
        if (carta.erratas?.length) {
            const detalle = crear(item, 'details', 'aviso');
            crear(detalle, 'summary', '', (en ? 'Show errata' : 'Ver erratas'));
            for (const [zona, texto] of carta.erratas) {
                crear(detalle, 'strong', '', zona);
                crear(detalle, 'div', 'correccion', texto);
            }
        } else if (carta.corregida && !carta.erratas) {
            crear(item, 'div', 'aviso', (en ? 'Errata temporarily unavailable.' : 'Hay erratas. Texto temporalmente no disponible.'));
        }
        const acciones = crear(data.enlaces ? contenido : item, 'div', 'acciones');
        const dialogo = crear(item, 'dialog', 'visor');
        dialogo.setAttribute('aria-label', carta.etiqueta);
        const cabecera = crear(dialogo, 'div', 'cabecera');
        crear(cabecera, 'strong', 'titulo', carta.etiqueta);
        boton(cabecera, 'cerrar', (en ? 'Close' : 'Cerrar'), () => dialogo.close());
        const ampliada = crear(dialogo, 'img', 'grande');
        ampliada.referrerPolicy = 'no-referrer';
        dialogo.onclick = e => { if (e.target === dialogo) dialogo.close(); };
        let mini;
        function mostrar() {
            const cara = caras[indice];
            const idiomas = (en ? ['en','es'] : ['es', 'en']).filter(l => valida(imagenes[cara]?.[l]));
            const anterior = mini;
            mini = crear(contenido, 'img', 'mini');
            anterior?.remove();
            const actual = mini;
            actual.alt = carta.nombre + ' · ' + cara;
            actual.referrerPolicy = 'no-referrer';
            actual.loading = dialogo.open ? 'eager' : 'lazy';
            actual.decoding = 'async';
            marco.disabled = true;
            estado.hidden = false;
            estado.textContent = (en ? 'Loading…' : 'Cargando…');
            idioma.textContent = '';
            const intentar = () => {
                if (actual !== mini) return;
                const lang = idiomas.shift();
                if (!lang) {
                    actual.hidden = true;
                    estado.textContent = (en ? 'Image unavailable' : 'Imagen no disponible');
                    if (dialogo.open) dialogo.close();
                    return;
                }
                actual.onload = () => {
                    if (actual !== mini) return;
                    estado.hidden = true;
                    marco.disabled = false;
                    idioma.textContent = (cara === 'reverso' ? (en ? 'Back · ' : 'Reverso · ') : '') + lang.toUpperCase();
                    if (dialogo.open) {
                        ampliada.src = actual.src;
                        ampliada.alt = actual.alt;
                    }
                };
                actual.onerror = intentar;
                actual.src = imagenes[cara][lang];
            };
            intentar();
        }
        if (caras.length > 1) {
            const voltear = () => { indice = 1 - indice; mostrar(); };
            boton(acciones, 'voltear', (en ? 'Flip' : 'Voltear'), voltear);
            boton(cabecera, 'voltear', (en ? 'Flip' : 'Voltear'), voltear);
        }
        if (data.elegir) {
            boton(acciones, 'elegir', (en ? 'Choose' : 'Elegir'), () => {
                grid.querySelectorAll('.elegir').forEach(b => { b.disabled = true; });
                const aviso = crear(grid, 'div', 'continuando', 'Consultando ' + carta.etiqueta + '…');
                aviso.setAttribute('role', 'status');
                aviso.scrollIntoView({block: 'center', behavior: 'instant'});
                setTriggerValue('eleccion', carta.codigo);
            })
                .setAttribute('aria-label', (en ? 'Choose ' : 'Elegir ') + carta.etiqueta);
        }
        if (data.enlaces) {
            marco.disabled = !caras.length;
            marco.setAttribute('aria-haspopup','dialog');
        } else mostrar();
    }
}
