export default function ({parentElement,data}) {
  const root=parentElement.querySelector('.refs'), sig=JSON.stringify(data);
  if(root.sig===sig)return;
  root.querySelector('dialog')?.close();
  root.sig=sig; root.replaceChildren();
  const {items,en}=data, t=(es,us)=>en?us:es;
  function add(p,tag,cls,text){
    const e=document.createElement(tag); e.className=cls;
    if(text)e.textContent=text;
    p.append(e); return e;
  }
  function button(p,label,fn,cls=''){
    const b=add(p,'button',cls,label); b.type='button'; b.onclick=fn; return b;
  }

  const d=add(root,'dialog','reader');
  d.setAttribute('aria-label',t('Visor de reglas','Rule viewer'));
  const head=add(d,'header','');
  add(head,'strong','',t('Visor de reglas','Rule viewer'));
  const close=button(head,'×',()=>d.close(),'close');
  close.setAttribute('aria-label',t('Cerrar','Close'));
  const body=add(d,'div','scroll'), foot=add(d,'footer','');
  let i=0, start=null, opener;
  const prev=button(foot,t('‹ Anterior','‹ Previous'),()=>show(i-1));
  const count=add(foot,'span','');
  const next=button(foot,t('Siguiente ›','Next ›'),()=>show(i+1));
  const layout=document.documentElement;
  function release(){
    if(layout.jcReader===d){
      layout.classList.remove('jc-reading');
      delete layout.jcReader;
    }
  }
  d.onclose=()=>{release();opener?.focus({preventScroll:true})};
  // El visor puede desmontarse por un cambio de hilo o de idioma.
  const watcher=new MutationObserver(()=>{
    if(!d.isConnected){release();watcher.disconnect()}
  });
  d.onclick=e=>{const r=d.getBoundingClientRect();if(e.clientX<r.left||e.clientY<r.top)d.close()};
  head.ontouchstart=e=>start=e.touches[0].clientY;
  head.ontouchend=e=>{if(start!==null&&e.changedTouches[0].clientY-start>70)d.close();start=null};
  function show(n){
    i=n; const x=items[i]; body.replaceChildren();
    prev.disabled=i===0;next.disabled=i===items.length-1;
    count.textContent=[i+1,items.length].join(t(' de ',' of '));
    add(body,'div','meta',x.doc+t(' · pág. ',' · p. ')+x.pagina);
    add(body,'h2','',x.ref?'§ '+x.ref:t('Fragmento ','Excerpt ')+(i+1));
    if(x.ruta)add(body,'p','route',x.ruta);
    const tools=add(body,'div','tools');
    const quote=add(body,'blockquote','',x.sub?x.texto:(x.contexto||x.texto));
    quote.lang='en';
    const status=add(body,'small','',t('Texto original','Original text'));
    let translated='', active=false;
    const target=en?'en':'es', source=en?'es':'en';
    if(!en && (x.es || 'Translator' in window)){
      translated=x.es||'';
      const translate=button(tools,x.es?'Español':'Traducir en este dispositivo',async()=>{
        if(active){quote.textContent=x.texto;quote.lang='en';status.textContent=t('Texto original','Original text');
          translate.textContent=x.es?'Español':'Traducir en este dispositivo';active=false;return}
        translate.disabled=true;
        try{
          if(!translated){
            const tr=await Translator.create({sourceLanguage:source,targetLanguage:target});
            try{translated=await tr.translate(x.texto)}finally{tr.destroy()}
          }
          quote.textContent=translated;quote.lang='es'; status.textContent=x.es?'Traducción orientativa · no oficial':'Traducción automática no oficial';
          translate.textContent=t('Ver original','View original');active=true;
        }catch{status.textContent=t('Traducción local no disponible. Se muestra el original.','Translation unavailable. Showing original.')}
        finally{translate.disabled=false}
      });
    }
    if(x.es && !en)tools.lastElementChild.click();
    const related=items.map((y,j)=>({y,j})).filter(({y,j})=>j!==i&&y.original===x.original&&y.revision===x.revision&&y.version===x.version);
    if(x.contexto||related.length){
      const ctx=add(body,'details','');
      add(ctx,'summary','',t('Ver contexto','Show context'));
      if(x.contexto && x.sub){
        const full=add(ctx,'p','context');
        const index=x.contexto.indexOf(x.texto);
        full.append(x.contexto.slice(0,index));
        add(full,'mark','',x.texto);
        full.append(x.contexto.slice(index+x.texto.length));
      }
      for(const {y,j} of related)button(ctx,'↳ '+(y.ref?'§ '+y.ref:'['+(j+1)+']')+' · '+y.texto.slice(0,55)+'…',()=>show(j),'related');
    }
    if(x.pdf){
      const link=add(body,'a','pdf',t('Abrir PDF original · pág. ','Open original PDF · p. ')+x.pagina+' ↗');
      link.href=x.pdf;link.target='_blank';link.rel='noopener noreferrer';
    }
    if(!d.open){
      layout.jcReader=d;
      layout.classList.add('jc-reading');
      watcher.observe(document.body,{childList:true,subtree:true});
      d.addEventListener('close',()=>watcher.disconnect(),{once:true});
      d.showModal();
    }
    body.scrollTop=0;close.focus({preventScroll:true});
  }
  const host=root.getRootNode().host || root;
  const chat=host.closest('[data-testid="stChatMessage"]') || host.parentElement;
  if(chat && data.prefijo){
    if(chat.jcClick)chat.removeEventListener('click',chat.jcClick,true);
    chat.jcClick=e=>{
      const a=e.target.closest('a');
      if(!a || !a.hash.startsWith(data.prefijo))return;
      const ids=a.hash.slice(data.prefijo.length).split(',').map(Number);
      if(!ids.every(n=>Number.isInteger(n)&&items[n]))return;
      e.preventDefault();e.stopPropagation();opener=a;
      if(ids.length===1){show(ids[0]);return}
      body.replaceChildren();
      add(body,'h2','',t('Reglas de esta página','Rules on this page'));
      for(const n of ids){
        const x=items[n];
        button(body,(x.ref?'§ '+x.ref:x.doc)+' · '+x.texto.slice(0,90)+'…',()=>show(n),'related');
      }
      prev.disabled=next.disabled=true;
      count.textContent=a.textContent;
      d.showModal();close.focus({preventScroll:true});
    };
    chat.addEventListener('click',chat.jcClick,true);
  }
}
