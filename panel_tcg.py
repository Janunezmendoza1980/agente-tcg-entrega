"""Pantalla de administración y acceso previo al historial."""
import control_tcg as ctl

AVISO = ("Cognito identifica tu cuenta. Guardamos el correo o alias, el historial y los adjuntos "
         "en PostgreSQL. Vertex AI procesa las consultas que necesitan IA. Las imágenes de cartas "
         "pueden cargarse desde un CDN externo. Puedes borrar cada conversación con la papelera. "
         "El registro de cuotas conserva fechas, identificador, juego y consumo sin el texto. "
         "No envíes datos personales ni imágenes de terceros. Para solicitar la baja escribe a asistentereglastcg@gmail.com.")


def cambiar_vista(st):
    st.session_state.vista_admin = not st.session_state.get("vista_admin", False)


def entrada(st, uid):
    if not ctl.web():
        return True
    admin = ctl.administrador(uid)
    nombre = st.user.get('email') or st.user.get('cognito:username') or uid[:12]
    cuenta = ctl.registrar(uid,nombre)
    if cuenta['suspendido']:
        st.warning("Tu cuenta está suspendida.")
        if st.button("Cerrar sesión"):
            st.logout()
        st.stop()
    if not cuenta['consentimiento']:
        st.subheader('Privacidad y uso del asistente')
        st.write(AVISO)
        st.markdown('[Política de privacidad](/?privacidad=1)')
        if admin:
            st.caption("Las consultas del administrador pueden registrarse en Langfuse.")
        if st.button('Aceptar y continuar',type='primary'):
            ctl.registrar(uid,nombre,True)
            st.rerun()
        if st.button("Cerrar sesión"):
            st.logout()
        st.stop()
    if admin:
        abierto = st.session_state.get("vista_admin", False)
        st.sidebar.button("Volver al chat" if abierto else "Administración",
                          key="panel_admin", type="tertiary", width="stretch",
                          icon=":material/arrow_back:" if abierto else ":material/grid_view:",
                          on_click=cambiar_vista, args=(st,))
        if abierto:
            with st.container(key="panel_jc"):
                panel(st,uid)
            st.stop()
    else:
        with ctl.db() as c:
            s = ctl.saldo(c,uid)
        st.sidebar.caption(f"{s['rol'].capitalize()} · Hoy (UTC) · "
                           f"{s['usadas']}/{s['consultas']} consultas · "
                           f"{s['fotos']}/{s['imagenes']} imágenes")
    return admin


def fila_costes(f, periodo):
    n = f['consultas_'+periodo]
    usd = f[periodo] / 1_000_000
    return {'Cuenta':f['Cuenta'], 'Perfil':f['Perfil'], 'Consultas':n,
            'Imágenes':f['imagenes_'+periodo], 'Coste USD':usd,
            'USD/consulta':usd/n if n else None,
            'Reservado USD':f['pendiente_'+periodo]/1_000_000, 'ID':f['ID']}


def panel(st,uid):
    ctl.exigir_admin(uid)
    with ctl.db() as c:
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        limites = c.execute("SELECT diario,mensual FROM limites").fetchone()
        g = ctl.gasto(c)
        perfiles = c.execute("SELECT * FROM perfiles ORDER BY rol DESC").fetchall()
        admins = list(ctl.administradores())
        usuarios = c.execute("""SELECT id,nombre,colaborador,suspendido FROM cuentas
                                WHERE NOT (id=ANY(%s)) ORDER BY lower(nombre),id""",(admins,)).fetchall()
        por_cuenta = c.execute("""WITH actividad AS (
            SELECT cuenta, count(*) FILTER (WHERE consulta) consultas_mes,
                   count(*) FILTER (WHERE consulta AND fecha>=current_date) consultas_hoy,
                   sum(imagenes) imagenes_mes,
                   sum(imagenes) FILTER (WHERE fecha>=current_date) imagenes_hoy
            FROM turnos WHERE fecha>=date_trunc('month',now()) GROUP BY cuenta
            ), consumo AS (
            SELECT t.cuenta, sum(c.micros) FILTER (WHERE c.fecha>=current_date) hoy,
                   sum(c.micros) FILTER (WHERE NOT c.confirmado AND c.fecha>=current_date) pendiente_hoy,
                   sum(c.micros) mes, sum(c.micros) FILTER (WHERE NOT c.confirmado) pendiente
            FROM cargos c JOIN turnos t ON t.id=c.turno
            WHERE c.fecha>=date_trunc('month',now()) GROUP BY t.cuenta)
            SELECT a.nombre AS "Cuenta", left(a.id,10) AS "ID",
                   CASE WHEN a.id=ANY(%s) THEN 'Administrador' WHEN a.colaborador THEN 'Colaborador'
                        ELSE 'Usuario' END AS "Perfil",
                   coalesce(hoy,0)::bigint AS hoy, coalesce(mes,0)::bigint AS mes,
                   coalesce(pendiente,0)::bigint AS pendiente_mes, coalesce(pendiente_hoy,0)::bigint AS pendiente_hoy,
                   coalesce(consultas_mes,0) consultas_mes, coalesce(consultas_hoy,0) consultas_hoy,
                   coalesce(imagenes_mes,0) imagenes_mes, coalesce(imagenes_hoy,0) imagenes_hoy
            FROM cuentas a LEFT JOIN consumo ON consumo.cuenta=a.id
            LEFT JOIN actividad ON actividad.cuenta=a.id
            ORDER BY coalesce(mes,0) DESC, lower(a.nombre),a.id""",(admins,)).fetchall()
        resumen = c.execute("""WITH uso AS (SELECT turno,sum(tokens) tokens,sum(micros) coste
                       FROM cargos GROUP BY turno)
            SELECT coalesce(juego,'Otros') juego, count(*) turnos, count(distinct cuenta) cuentas,
            sum(imagenes) imagenes, sum(tokens) tokens, round(avg(ms)/1000,2) segundos,
            round(sum(coalesce(coste,0))/1000000,5) usd
            FROM turnos LEFT JOIN uso ON turno=id WHERE fecha>=date_trunc('month',now())
            GROUP BY juego ORDER BY turnos DESC""").fetchall()
    st.title('Administración')
    st.caption('Todos los perfiles · Periodos UTC · Estimación de IA con margen de seguridad')
    for col,titulo,k,l in zip(st.columns(2),['Hoy','Este mes'],['hoy','mes'],['diario','mensual']):
        col.metric(titulo,f"{g[k]/1000000:.4f} / {limites[l]/1e6:.2f} USD")
    st.caption(f"El total incluye {g['pendiente']/1000000:.4f} USD reservados o sin uso confirmado. "
               "No incluye infraestructura ni servicios externos.")
    costes,limites_tab,cuentas_tab,actividad = st.tabs(['Costes por usuario','Límites','Cuentas','Actividad mensual'])
    with costes:
        periodo = 'mes' if st.radio('Periodo', ['Este mes','Hoy'], horizontal=True)=='Este mes' else 'hoy'
        filas = sorted([fila_costes(f,periodo) for f in por_cuenta],
                       key=lambda f:f['Coste USD'], reverse=True)
        st.caption('Media por consulta admitida, incluidas las reservas en el coste. '
                   'Las reanudaciones y fichas exentas no suman consultas. Sin consultas se muestra un guion.')
        if filas:
            st.dataframe(filas, hide_index=True, width='stretch',
                         column_config={nombre:st.column_config.NumberColumn(format='%.6f')
                                        for nombre in ('Coste USD','USD/consulta','Reservado USD')})
        st.caption(f"Total de hoy · {g['hoy']/1000000:.6f} USD   |   Total mensual · {g['mes']/1000000:.6f} USD")
    with limites_tab:
        with st.form('presupuesto'):
            st.subheader('Presupuesto global de IA')
            st.caption("Cero bloquea nuevas llamadas. Las llamadas ya autorizadas pueden terminar.")
            dinero = [col.number_input(label,0.0,10000.0,limites[k]/1e6,0.01)
                      for col,label,k in zip(st.columns(2),['USD diarios','USD mensuales'],['diario','mensual'])]
            cambios = {}
            for p in perfiles:
                st.subheader(p['rol'].capitalize())
                cambios[p['rol']] = [col.number_input(label,0,100000,p[k],key=p['rol']+k)
                    for col,label,k in zip(st.columns(3),['Consultas/día','Imágenes/día','Turnos/minuto'],
                                           ['consultas','imagenes','minuto'])]
            st.caption('Solo el administrador tiene audio. Las fichas directas sin IA cuentan para el límite por minuto.')
            if st.form_submit_button("Guardar límites",type='primary'):
                ctl.guardar(uid,cambios,*(round(v*1e6) for v in dinero))
                st.rerun()
    with cuentas_tab:
        por_id = {u['id']:u for u in usuarios}
        if por_id:
            def etiqueta(k):
                u = por_id[k]
                return f"{u['nombre']} · {k[:10]}" + (' · colaborador' if u['colaborador'] else '') + (' · suspendido' if u['suspendido'] else '')
            dest = st.selectbox("Buscar cuenta registrada",list(por_id),format_func=etiqueta)
            u = por_id[dest]
            with st.form('cuenta_'+dest):
                colab = st.checkbox('Colaborador',value=u['colaborador'],key='col_'+dest)
                susp = st.checkbox('Suspender acceso',value=u['suspendido'],key='sus_'+dest)
                if st.form_submit_button('Guardar cuenta'):
                    ctl.cambiar(uid,dest,colab,susp)
                    st.rerun()
        else:
            st.info('No hay otras cuentas registradas.')
    with actividad:
        if resumen:
            st.dataframe(resumen,hide_index=True)
            st.caption('Segundos medios por turno y tokens comunicados por el proveedor.')
        else:
            st.info('Aún no hay actividad este mes.')
