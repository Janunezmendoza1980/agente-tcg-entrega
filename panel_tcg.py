"""Pantalla de administración y acceso previo al historial."""
from idioma_jc import tr
import control_tcg as ctl

AVISO = ("Cognito identifica tu cuenta. Guardamos el correo o alias, el historial y los adjuntos "
         "en PostgreSQL. Vertex AI procesa las consultas que necesitan IA. Las imágenes de cartas "
         "pueden cargarse desde un CDN externo. Puedes borrar cada conversación con la papelera. "
         "El registro de cuotas conserva fechas, identificador, juego y consumo sin el texto. "
         "No envíes datos personales ni imágenes de terceros. Para solicitar la baja escribe a asistentereglastcg@gmail.com.")


def aviso():
    return tr(AVISO, 'Cognito identifies your account. PostgreSQL stores email or alias, history and attachments. Vertex AI processes AI questions. Card images may load from a third-party CDN. Delete conversations with the trash icon. Quota logs retain dates, ID, game and usage without message text. Do not send personal data or third-party images. Contact asistentereglastcg@gmail.com to close your account.')


def cambiar_vista(st):
    st.session_state.vista_admin = not st.session_state.get("vista_admin", False)


def entrada(st, uid):
    if not ctl.web():
        return True
    admin = ctl.administrador(uid)
    nombre = st.user.get('email') or st.user.get('cognito:username') or uid[:12]
    cuenta = ctl.registrar(uid,nombre)
    if cuenta['suspendido']:
        st.warning(tr('Tu cuenta está suspendida.', 'Your account is suspended.'))
        if st.button(tr('Cerrar sesión', 'Sign out')):
            st.logout()
        st.stop()
    if not cuenta['consentimiento']:
        st.subheader(tr('Privacidad y uso del asistente', 'Privacy and usage'))
        st.write(aviso())
        st.markdown(tr('[Política de privacidad](/?privacidad=1)', '[Privacy policy](/?privacidad=1&lang=en)'))
        if admin:
            st.caption(tr('Las consultas del administrador pueden registrarse en Langfuse.', 'Administrator questions may be logged in Langfuse.'))
        if st.button(tr('Aceptar y continuar', 'Accept and continue'),type='primary'):
            ctl.registrar(uid,nombre,True)
            st.rerun()
        if st.button(tr('Cerrar sesión', 'Sign out')):
            st.logout()
        st.stop()
    if admin:
        abierto = st.session_state.get("vista_admin", False)
        st.sidebar.button(tr('Volver al chat', 'Back to chat') if abierto else tr('Administración', 'Administration'),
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
        st.sidebar.caption(tr(f"{s['rol'].capitalize()} · Hoy (UTC) · "
                           f"{s['usadas']}/{s['consultas']} consultas · "
                           f"{s['fotos']}/{s['imagenes']} imágenes",
                           f"{'Collaborator' if s['rol']=='colaborador' else 'User'} · Today (UTC) · "
                           f"{s['usadas']}/{s['consultas']} questions · {s['fotos']}/{s['imagenes']} images"))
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
    st.title(tr('Administración', 'Administration'))
    st.caption(tr('Todos los perfiles · Periodos UTC · Estimación de IA con margen de seguridad', 'All roles · UTC periods · Estimated AI costs with safety margin'))
    for col,titulo,k,l in zip(st.columns(2),[tr('Hoy', 'Today'),tr('Este mes', 'This month')],['hoy','mes'],['diario','mensual']):
        col.metric(titulo,f"{g[k]/1000000:.4f} / {limites[l]/1e6:.2f} USD")
    st.caption(tr(f"El total incluye {g['pendiente']/1000000:.4f} USD reservados o sin uso confirmado. "
               "No incluye infraestructura ni servicios externos.",
                  f"Includes {g['pendiente']/1000000:.4f} USD reserved or unconfirmed. Excludes infrastructure and external services."))
    costes,limites_tab,cuentas_tab,actividad = st.tabs([tr('Costes por usuario', 'Costs per user'),tr('Límites', 'Limits'),tr('Cuentas', 'Accounts'),tr('Actividad mensual', 'Monthly activity')])
    with costes:
        periodo = 'mes' if st.radio(tr('Periodo', 'Period'), [tr('Este mes', 'This month'),tr('Hoy', 'Today')], horizontal=True)==tr('Este mes', 'This month') else 'hoy'
        filas = sorted([fila_costes(f,periodo) for f in por_cuenta],
                       key=lambda f:f['Coste USD'], reverse=True)
        st.caption(tr('Media por consulta admitida, incluidas las reservas en el coste. Las reanudaciones y fichas exentas no suman consultas. Sin consultas se muestra un guion.', 'Average per accepted question includes reserved costs. Resumed turns and exempt cards do not count as questions. A dash means no questions.'))
        if filas:
            for row in filas:
                row['Perfil'] = tr(row['Perfil'], {'Administrador':'Administrator','Colaborador':'Collaborator'}.get(row['Perfil'],'User'))
            labels = dict(zip(filas[0], ['Account','Role','Questions','Images','Cost USD','USD/question','Reserved USD','ID']))
            st.dataframe(filas, hide_index=True, width='stretch',
                         column_config={k:st.column_config.NumberColumn(tr(k,v),format='%.6f')
                                        if 'USD' in k else tr(k,v) for k,v in labels.items()})
        st.caption(tr('Total de hoy','Today') + f" · {g['hoy']/1000000:.6f} USD   |   " + tr('Total mensual','Month') + f" · {g['mes']/1000000:.6f} USD")
    with limites_tab:
        with st.form('presupuesto'):
            st.subheader(tr('Presupuesto global de IA', 'Global AI budget'))
            st.caption(tr('Cero bloquea nuevas llamadas. Las llamadas ya autorizadas pueden terminar.', 'Zero blocks new calls. Authorized calls can finish.'))
            dinero = [col.number_input(label,0.0,10000.0,limites[k]/1e6,0.01)
                      for col,label,k in zip(st.columns(2),[tr('USD diarios', 'Daily USD'),tr('USD mensuales', 'Monthly USD')],['diario','mensual'])]
            cambios = {}
            for p in perfiles:
                st.subheader(tr(p['rol'].capitalize(), 'Collaborator' if p['rol']=='colaborador' else 'User'))
                cambios[p['rol']] = [col.number_input(label,0,100000,p[k],key=p['rol']+k)
                    for col,label,k in zip(st.columns(3),[tr('Consultas/día', 'Questions/day'),tr('Imágenes/día', 'Images/day'),tr('Turnos/minuto', 'Turns/minute')],
                                           ['consultas','imagenes','minuto'])]
            st.caption(tr('Solo el administrador tiene audio. Las fichas directas sin IA cuentan para el límite por minuto.', 'Only admins have audio. Direct card lookups count toward the per-minute limit.'))
            if st.form_submit_button(tr('Guardar límites', 'Save limits'),type='primary'):
                ctl.guardar(uid,cambios,*(round(v*1e6) for v in dinero))
                st.rerun()
    with cuentas_tab:
        por_id = {u['id']:u for u in usuarios}
        if por_id:
            def etiqueta(k):
                u = por_id[k]
                return f"{u['nombre']} · {k[:10]}" + (tr(' · colaborador', ' · collaborator') if u['colaborador'] else '') + (tr(' · suspendido', ' · suspended') if u['suspendido'] else '')
            dest = st.selectbox(tr('Buscar cuenta registrada', 'Find registered account'),list(por_id),format_func=etiqueta)
            u = por_id[dest]
            with st.form('cuenta_'+dest):
                colab = st.checkbox(tr('Colaborador', 'Collaborator'),value=u['colaborador'],key='col_'+dest)
                susp = st.checkbox(tr('Suspender acceso', 'Suspend access'),value=u['suspendido'],key='sus_'+dest)
                if st.form_submit_button(tr('Guardar cuenta', 'Save account')):
                    ctl.cambiar(uid,dest,colab,susp)
                    st.rerun()
        else:
            st.info(tr('No hay otras cuentas registradas.', 'No other registered accounts.'))
    with actividad:
        if resumen:
            st.dataframe(resumen,hide_index=True,column_config=tr({},dict(juego='Game',turnos='Turns',cuentas='Accounts',imagenes='Images',segundos='Seconds')))
            st.caption(tr('Segundos medios por turno y tokens comunicados por el proveedor.', 'Average seconds per turn and provider-reported tokens.'))
        else:
            st.info(tr('Aún no hay actividad este mes.', 'No activity yet this month.'))
